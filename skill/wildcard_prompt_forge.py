#!/usr/bin/env python
"""Hermes skill entry point for wildcard-prompt-forge.

This module provides the `generate_prompt` function that Hermes can call
to generate model-appropriate prompts from the Guyanonymous Wildcards 2027 corpus.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import subprocess

# Add skill scripts to path
SKILL_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_DIR = os.path.join(SKILL_DIR, "scripts")
sys.path.insert(0, SCRIPTS_DIR)

from wildcard_resolve import Corpus, Resolver
from wildcard_search import suggest_for_subject, load_index, search_by_content

# Default paths
DEFAULT_WILDCARDS_ROOT = os.environ.get(
    "WILDCARDS_ROOT",
    "L:/Promptmaster_flex/reference_wildcards"
)
DEFAULT_INDEX_PATH = os.environ.get(
    "WILDCARDS_INDEX",
    "L:/hermes/home/cache/scratch/wildcard_index.json"
)

# Global instances (lazy initialized)
_corpus: Corpus | None = None
_resolver: Resolver | None = None
_index: dict | None = None


def get_corpus(root: str = DEFAULT_WILDCARDS_ROOT) -> Corpus:
    global _corpus
    if _corpus is None or _corpus.root != os.path.abspath(root):
        _corpus = Corpus(root)
    return _corpus


def get_resolver(seed: str = "0", **flags) -> Resolver:
    global _resolver
    corpus = get_corpus()
    _resolver = Resolver(corpus, seed=seed, **flags)
    return _resolver


def get_index(path: str = DEFAULT_INDEX_PATH) -> dict:
    global _index
    if _index is None:
        _index = load_index(path)
    return _index


def resolve_template(template: str, seed: str = "0", **flags) -> dict:
    """Resolve a wildcard template and return result dict."""
    resolver = get_resolver(seed, **flags)
    text, issues = resolver.resolve(template)
    from wildcard_resolve import tidy
    text = tidy(text)
    return {
        "prompt": text,
        "seed": seed,
        "issues": issues.as_dict(),
        "lists_used": sorted(resolver.used_lists),
    }


def suggest_subject(subject: str, limit: int = 10) -> list:
    """Get wildcard suggestions for a subject."""
    index = get_index()
    return suggest_for_subject(index, subject, limit=limit)


def search_content(pattern: str, limit: int = 10, modules: list = None) -> list:
    """Search wildcard content with ripgrep."""
    corpus = get_corpus()
    return search_by_content(corpus.root, pattern, limit=limit, modules=modules)


def generate_prompt(
    subject: str,
    model: str = "moss-image",
    seed: str = "42",
    style_strength: str = "full",
) -> dict:
    """
    Generate a model-appropriate prompt for a subject.

    Args:
        subject: The subject description (e.g., "duck", "cyberpunk samurai")
        model: Target model (moss-image, krea2, minimax, z-image, flux, sdxl, etc.)
        seed: Random seed for deterministic generation
        style_strength: "full" (style + camera/light), "minimal" (subject only)

    Returns:
        Dict with prompt, seed, issues, lists_used, model
    """
    # 1. Search for subject wildcards
    suggestions = suggest_subject(subject, limit=5)
    if not suggestions:
        return {
            "error": f"no wildcard suggestions for subject: {subject}",
            "model": model,
            "seed": seed,
        }

    # 2. Pick best match (basename for resolver alias)
    best = suggestions[0]
    # Handle both substring matches (full_key) and content matches (path)
    key = best.get("full_key") or best.get("path") or best.get("name", "")
    wildcard_basename = key.split("/")[-1].replace(".txt", "")

    # 3. Expand subject wildcard to get content
    resolver = get_resolver(seed)
    subject_result = resolver.resolve(f"__{wildcard_basename}__")
    subject_content = subject_result[0]
    if not subject_content or subject_content.startswith("["):
        subject_content = subject  # fallback

    # 4. Compose model-appropriate template
    if model in ("moss-image", "moss-sft", "kromoss", "serenity"):
        # MOSS: full caption with style injection
        if style_strength == "full":
            template = f"${{content={subject_content}.}}__art_styles_all_lines__"
        else:
            template = f"{subject_content}."
    elif model in ("krea2", "krea-dev"):
        # Krea: prose with fx + camera/light
        if style_strength == "full":
            template = f"${{content={subject_content}.}}__fx_prompt__ __prompt_camera_light__"
        else:
            template = f"{subject_content}."
    elif model in ("minimax", "h3-image"):
        # MiniMax: single paragraph, style injection
        if style_strength == "full":
            template = f"${{content={subject_content}.}}__art_styles_all_lines__"
        else:
            template = f"{subject_content}."
    elif model in ("z-image",):
        template = f"${{content={subject_content}.}}__fx_prompt__"
    elif model in ("flux",):
        template = f"${{content={subject_content}.}}__art_styles_all_lines__"
    elif model in ("sdxl",):
        template = f"${{content={subject_content}.}}__art_styles_all_lines__"
    else:
        # Default: MOSS-style
        template = f"${{content={subject_content}.}}__art_styles_all_lines__"

    # 5. Resolve
    result = resolve_template(template, seed=seed, inline=True)
    result["model"] = model
    result["subject"] = subject
    result["wildcard_used"] = wildcard_basename
    return result


# CLI for direct testing
if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="wildcard-prompt-forge skill CLI")
    ap.add_argument("subject", help="Subject description")
    ap.add_argument("--model", default="moss-image", help="Target model")
    ap.add_argument("--seed", default="42", help="Random seed")
    ap.add_argument("--style", default="full", choices=["full", "minimal"])
    ap.add_argument("--json", action="store_true", help="Output JSON")
    args = ap.parse_args()

    result = generate_prompt(args.subject, args.model, args.seed, args.style)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        if "error" in result:
            print(f"Error: {result['error']}", file=sys.stderr)
            sys.exit(1)
        print(result["prompt"])
