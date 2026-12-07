#!/usr/bin/env python
"""Verify wildcard-prompt-forge skill integrity."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(SCRIPT_DIR)
SKILL_DIR = os.path.join(ROOT, "skill")
SCRIPTS = os.path.join(SKILL_DIR, "scripts")
RESOLVE = os.path.join(SCRIPTS, "wildcard_resolve.py")
SEARCH = os.path.join(SCRIPTS, "wildcard_search.py")
WILDCARDS = os.path.join(ROOT, "reference_wildcards")
INDEX = "L:/hermes/home/cache/scratch/wildcard_index.json"
PY = sys.executable


def run(cmd: list, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=120, **kw)


def test_resolver_basic() -> tuple[bool, str]:
    """Basic resolver functionality."""
    r = run([PY, RESOLVE, "A duck: __spc_duck__", "--root", WILDCARDS, "--seed", "42", "--json"])
    if r.returncode != 0:
        return False, f"exit {r.returncode}: {r.stderr}"
    try:
        data = json.loads(r.stdout)
    except json.JSONDecodeError:
        return False, f"invalid JSON: {r.stdout[:200]}"
    if "mallard duck" not in data.get("prompt", ""):
        return False, f"expected mallard duck in prompt: {data.get('prompt')}"
    if data.get("issues", {}).get("missing"):
        return False, f"unexpected missing: {data['issues']['missing']}"
    return True, "OK"


def test_resolver_variables() -> tuple[bool, str]:
    """Variable definition and use."""
    r = run([PY, RESOLVE, "${content=A red fox sits on a stone wall.}__art_styles_all_lines__",
             "--root", WILDCARDS, "--seed", "7", "--json"])
    if r.returncode != 0:
        return False, f"exit {r.returncode}: {r.stderr}"
    data = json.loads(r.stdout)
    if "A red fox sits on a stone wall" not in data.get("prompt", ""):
        return False, f"content not injected: {data.get('prompt')[:200]}"
    if data.get("issues", {}).get("undefined_vars"):
        return False, f"undefined vars: {data['issues']['undefined_vars']}"
    return True, "OK"


def test_resolver_nested() -> tuple[bool, str]:
    """Nested wildcard expansion."""
    r = run([PY, RESOLVE, "__cb_prompt__", "--root", WILDCARDS, "--seed", "3", "--json"])
    if r.returncode != 0:
        return False, f"exit {r.returncode}: {r.stderr}"
    data = json.loads(r.stdout)
    if not data.get("prompt") or len(data["prompt"]) < 50:
        return False, f"prompt too short: {data.get('prompt')}"
    if data.get("issues", {}).get("missing"):
        return False, f"missing: {data['issues']['missing']}"
    return True, "OK"


def test_resolver_missing() -> tuple[bool, str]:
    """Missing list handling."""
    r = run([PY, RESOLVE, "__does_not_exist_xyz__", "--root", WILDCARDS, "--seed", "1", "--json"])
    if r.returncode != 0:
        return False, f"exit {r.returncode}: {r.stderr}"
    data = json.loads(r.stdout)
    if "Missing" not in data.get("prompt", ""):
        return False, f"expected Missing marker: {data.get('prompt')}"
    if "does_not_exist_xyz" not in data.get("issues", {}).get("missing", []):
        return False, f"missing not recorded: {data.get('issues')}"
    return True, "OK"


def test_resolver_dollar_escape() -> tuple[bool, str]:
    """$$ escape."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8") as f:
        f.write("Price is $$5\n")
        tmp = f.name
    try:
        r = run([PY, RESOLVE, "--file", tmp, "--root", WILDCARDS, "--seed", "1", "--json"])
        if r.returncode != 0:
            return False, f"exit {r.returncode}: {r.stderr}"
        data = json.loads(r.stdout)
        if "$5" not in data.get("prompt", ""):
            return False, f"expected $5: {data.get('prompt')}"
        return True, "OK"
    finally:
        os.unlink(tmp)


def test_resolver_bind() -> tuple[bool, str]:
    """__file$var__ bind."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8") as f:
        f.write("__spc_duck$myduck__The duck: ${myduck}\n")
        tmp = f.name
    try:
        r = run([PY, RESOLVE, "--file", tmp, "--root", WILDCARDS, "--seed", "99", "--json"])
        if r.returncode != 0:
            return False, f"exit {r.returncode}: {r.stderr}"
        data = json.loads(r.stdout)
        prompt = data.get("prompt", "")
        if "mallard duck" not in prompt:
            return False, f"bind not expanded: {prompt}"
        if prompt.count("mallard duck") < 2:
            return False, f"bind not reused: {prompt}"
        return True, "OK"
    finally:
        os.unlink(tmp)


def test_resolver_inline() -> tuple[bool, str]:
    """Inline choices {a|b}."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8") as f:
        f.write("Color: {red|green|blue}\n")
        tmp = f.name
    try:
        r = run([PY, RESOLVE, "--file", tmp, "--root", WILDCARDS, "--seed", "42", "--inline", "--json"])
        if r.returncode != 0:
            return False, f"exit {r.returncode}: {r.stderr}"
        data = json.loads(r.stdout)
        prompt = data.get("prompt", "")
        if not any(c in prompt for c in ("red", "green", "blue")):
            return False, f"inline choice not picked: {prompt}"
        return True, "OK"
    finally:
        os.unlink(tmp)


def test_search_index_exists() -> tuple[bool, str]:
    """Name index exists and is valid."""
    if not os.path.exists(INDEX):
        return False, f"index not found: {INDEX}"
    with open(INDEX, "r", encoding="utf-8") as f:
        data = json.load(f)
    if data.get("count", 0) < 190000:
        return False, f"index count too low: {data.get('count')}"
    if "spc_duck" not in data.get("alias", {}):
        return False, "alias missing spc_duck"
    return True, f"index OK: {data['count']} lists"


def test_search_name() -> tuple[bool, str]:
    """Name search."""
    r = run([PY, SEARCH, "name", "duck", "--limit", "5", "--index", INDEX])
    if r.returncode != 0:
        return False, f"exit {r.returncode}: {r.stderr}"
    if "spc_duck" not in r.stdout:
        return False, f"spc_duck not in results: {r.stdout}"
    return True, "OK"


def test_search_module() -> tuple[bool, str]:
    """Module listing."""
    r = run([PY, SEARCH, "module", "helpers/look/styles", "--limit", "5", "--index", INDEX])
    if r.returncode != 0:
        return False, f"exit {r.returncode}: {r.stderr}"
    if "art_styles_all" not in r.stdout:
        return False, f"art_styles_all not in results: {r.stdout}"
    return True, "OK"


def test_search_content() -> tuple[bool, str]:
    """Content search with rg."""
    r = run([PY, SEARCH, "content", "mallard", "--limit", "3", "--modules", "animals"])
    if r.returncode != 0:
        return False, f"exit {r.returncode}: {r.stderr}"
    if "spc_duck" not in r.stdout:
        return False, f"spc_duck not in content results: {r.stdout}"
    return True, "OK"


def test_search_suggest() -> tuple[bool, str]:
    """Heuristic suggest."""
    r = run([PY, SEARCH, "suggest", "duck", "--limit", "5", "--index", INDEX])
    if r.returncode != 0:
        return False, f"exit {r.returncode}: {r.stderr}"
    if "spc_duck" not in r.stdout:
        return False, f"spc_duck not in suggest: {r.stdout}"
    return True, "OK"


def test_search_resolve() -> tuple[bool, str]:
    """Alias resolution."""
    r = run([PY, SEARCH, "resolve", "spc_duck", "--index", INDEX])
    if r.returncode != 0:
        return False, f"exit {r.returncode}: {r.stderr}"
    if "animals/animals/spc_duck" not in r.stdout.strip():
        return False, f"wrong resolve: {r.stdout}"
    return True, "OK"


def test_skill_files() -> tuple[bool, str]:
    """Required skill files exist."""
    required = [
        "SKILL.md",
        "scripts/wildcard_resolve.py",
        "scripts/wildcard_search.py",
        "references/models.md",
        "references/wildcards.md",
    ]
    for rel in required:
        path = os.path.join(SKILL_DIR, rel)
        if not os.path.exists(path):
            return False, f"missing: {rel}"
    # Check LF line endings
    for rel in required:
        path = os.path.join(SKILL_DIR, rel)
        with open(path, "rb") as f:
            if b"\r\n" in f.read():
                return False, f"CRLF line endings in {rel}"
    return True, "OK"


def test_wildcards_repo() -> tuple[bool, str]:
    """Wildcards repo exists and has expected structure."""
    if not os.path.isdir(WILDCARDS):
        return False, f"wildcards repo not found: {WILDCARDS}"
    modules = ["people", "clothing", "helpers", "animals", "objects"]
    for m in modules:
        if not os.path.isdir(os.path.join(WILDCARDS, m)):
            return False, f"missing core module: {m}"
    # Count .txt files
    count = 0
    for _, _, files in os.walk(WILDCARDS):
        count += sum(1 for f in files if f.endswith(".txt"))
    if count < 190000:
        return False, f"too few .txt files: {count}"
    return True, f"repo OK: {count} .txt files"


def main() -> int:
    tests = [
        ("Wildcards repo", test_wildcards_repo),
        ("Skill files", test_skill_files),
        ("Search index", test_search_index_exists),
        ("Search name", test_search_name),
        ("Search module", test_search_module),
        ("Search content", test_search_content),
        ("Search suggest", test_search_suggest),
        ("Search resolve", test_search_resolve),
        ("Resolver basic", test_resolver_basic),
        ("Resolver variables", test_resolver_variables),
        ("Resolver nested", test_resolver_nested),
        ("Resolver missing", test_resolver_missing),
        ("Resolver $$ escape", test_resolver_dollar_escape),
        ("Resolver bind", test_resolver_bind),
        ("Resolver inline", test_resolver_inline),
    ]

    passed = 0
    failed = 0
    for name, fn in tests:
        try:
            ok, msg = fn()
        except Exception as e:
            ok, msg = False, f"exception: {e}"
        status = "PASS" if ok else "FAIL"
        print(f"  [{status}] {name}: {msg}")
        if ok:
            passed += 1
        else:
            failed += 1

    print(f"\n{passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
