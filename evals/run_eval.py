#!/usr/bin/env python
"""End-to-end eval for wildcard-prompt-forge skill."""

from __future__ import annotations

import json
import os
import subprocess
import sys

SKILL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skill")
SCRIPTS = os.path.join(SKILL_DIR, "scripts")
RESOLVE = os.path.join(SCRIPTS, "wildcard_resolve.py")
SEARCH = os.path.join(SCRIPTS, "wildcard_search.py")
WILDCARDS = os.path.join(os.path.dirname(SKILL_DIR), "reference_wildcards")
INDEX = "L:/hermes/home/cache/scratch/wildcard_index.json"
PY = sys.executable


def run(cmd: list, input_text: str = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=120, input=input_text)


def resolve(template: str, seed: str = "0", **flags) -> dict:
    cmd = [PY, RESOLVE, "--stdin", "--root", WILDCARDS, "--seed", seed, "--json"]
    for k, v in flags.items():
        if v is True:
            cmd.append(f"--{k.replace('_', '-')}")
        elif v is not False:
            cmd.append(f"--{k.replace('_', '-')}")
            cmd.append(str(v))
    r = run(cmd, input_text=template)
    if r.returncode != 0:
        return {"error": f"exit {r.returncode}: {r.stderr}"}
    return json.loads(r.stdout)


def suggest(subject: str, limit: int = 5) -> list:
    r = run([PY, SEARCH, "suggest", subject, "--limit", str(limit), "--index", INDEX])
    if r.returncode != 0:
        return []
    results = []
    for line in r.stdout.strip().split("\n"):
        if not line:
            continue
        parts = line.split(" ", 2)
        if len(parts) >= 2:
            results.append({"match_type": parts[0][1:-1], "full": parts[1]})
    return results


def expand_wildcard(name: str, seed: str = "0") -> str:
    """Expand a single wildcard and return its text."""
    result = resolve(f"__{name}__", seed=seed)
    return result.get("prompt", "")


def compose_prompt(subject: str, model: str, seed: str = "42") -> dict:
    """Mimic the skill's pipeline: search -> pick best -> compose -> resolve."""
    # 1. Search for subject wildcards
    suggestions = suggest(subject, limit=5)
    if not suggestions:
        return {"error": f"no suggestions for {subject}"}

    # 2. Pick best match (prefer exact/substring in animals/people/objects)
    best = suggestions[0]
    # best["full"] is like "animals/farm_duck" - extract basename for resolver alias
    wildcard_basename = best["full"].split("/")[-1]

    # 3. Expand the subject wildcard to get content
    subject_content = expand_wildcard(wildcard_basename, seed=seed)
    if not subject_content or subject_content.startswith("["):
        subject_content = subject  # fallback

    # 4. Compose model-appropriate template
    if model in ("moss-image", "moss-sft", "kromoss", "serenity"):
        # MOSS: full caption with style injection
        template = f"${{content={subject_content}.}}__art_styles_all_lines__"
    elif model in ("krea2", "krea-dev"):
        # Krea: prose with fx + camera/light
        template = f"${{content={subject_content}.}}__fx_prompt__ __prompt_camera_light__"
    elif model in ("minimax", "h3-image"):
        # MiniMax: single paragraph, style injection
        template = f"${{content={subject_content}.}}__art_styles_all_lines__"
    elif model in ("z-image",):
        template = f"${{content={subject_content}.}}__fx_prompt__"
    elif model in ("flux",):
        template = f"${{content={subject_content}.}}__art_styles_all_lines__"
    elif model in ("sdxl",):
        template = f"${{content={subject_content}.}}__art_styles_all_lines__"
    else:
        template = f"${{content={subject_content}.}}__art_styles_all_lines__"

    # 5. Resolve
    return resolve(template, seed=seed, inline=True)


def grade_prompt(result: dict, expected_keywords: list, min_len: int) -> tuple[bool, list]:
    issues = []
    prompt = result.get("prompt", "")
    if "error" in result:
        return False, [f"resolver error: {result['error']}"]
    if not prompt:
        return False, ["empty prompt"]
    if len(prompt) < min_len:
        issues.append(f"too short ({len(prompt)} < {min_len})")
    prompt_lower = prompt.lower()
    for kw in expected_keywords:
        if kw.lower() not in prompt_lower:
            issues.append(f"missing keyword: {kw}")
    if result.get("issues", {}).get("missing"):
        issues.append(f"resolver missing: {result['issues']['missing']}")
    if result.get("issues", {}).get("undefined_vars"):
        issues.append(f"undefined vars: {result['issues']['undefined_vars']}")
    if result.get("issues", {}).get("cyclic"):
        issues.append(f"cyclic: {result['issues']['cyclic']}")
    return len(issues) == 0, issues


# Eval cases: (description, subject, model, expected_keywords, min_len)
EVALS = [
    # MOSS-Image - using subjects with good wildcard matches
    ("duck moss-image", "duck", "moss-image",
     ["water bird", "flat beak", "webbed feet"], 80),  # farm_duck
    ("fox moss-image", "fox", "moss-image",
     ["fox"], 60),
    ("red fox moss-image", "red fox", "moss-image",
     ["red fox", "russet", "white-tipped tail"], 80),  # spc_red_fox

    # Krea 2
    ("duck krea2", "duck", "krea2",
     ["water bird", "flat beak", "webbed feet"], 80),
    ("red fox krea2", "red fox", "krea2",
     ["red fox", "russet", "white-tipped tail"], 80),
    ("cat krea2", "cat", "krea2",
     ["tiger", "paws", "claws"], 80),  # South China Tiger

    # MiniMax H3
    ("duck minimax", "duck", "minimax",
     ["water bird", "flat beak", "webbed feet"], 80),
    ("red fox minimax", "red fox", "minimax",
     ["red fox", "russet", "white-tipped tail"], 80),
    ("cat minimax", "cat", "minimax",
     ["tiger", "paws", "claws"], 80),

    # Z-Image
    ("duck z-image", "duck", "z-image",
     ["water bird", "flat beak"], 60),

    # FLUX
    ("duck flux", "duck", "flux",
     ["water bird", "flat beak"], 60),

    # SDXL
    ("duck sdxl", "duck", "sdxl",
     ["water bird", "flat beak", "webbed feet"], 60),
]


def main() -> int:
    print(f"Running {len(EVALS)} eval cases...\n")

    passed = 0
    failed = 0

    for desc, subject, model, keywords, min_len in EVALS:
        print(f"  Testing: {desc}...")
        result = compose_prompt(subject, model)
        ok, issues = grade_prompt(result, keywords, min_len)

        status = "PASS" if ok else "FAIL"
        print(f"  [{status}] {desc} ({model})")
        if not ok:
            for issue in issues:
                print(f"    - {issue}")
            print(f"    Prompt: {result.get('prompt', '')[:200]}")
            failed += 1
        else:
            passed += 1
        print()

    print(f"\n{passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
