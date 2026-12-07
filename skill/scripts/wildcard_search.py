"""Search Guyanonymous Wildcards 2027 lists by name or content.

Uses ripgrep for content search (fast over 1 GB corpus) and a lightweight
JSON name index for list-name lookup and alias resolution.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set

DEFAULT_ROOT = "L:/Promptmaster_flex/reference_wildcards"
INDEX_PATH = "L:/hermes/home/cache/scratch/wildcard_index.json"


@dataclass
class ListEntry:
    name: str                    # basename without .txt
    path: str                    # relative to root, with .txt
    module: str                  # top-level folder (helpers, people, etc.)
    full_key: str                # module/subpath/name (for alias resolution)


def build_index(root: str = DEFAULT_ROOT, out_path: str = INDEX_PATH) -> Dict:
    """Scan the corpus and write a name index JSON."""
    root = os.path.abspath(root)
    entries: List[ListEntry] = []
    modules = set()

    t0 = time.time()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for fn in filenames:
            if not fn.endswith(".txt"):
                continue
            abs_path = os.path.join(dirpath, fn)
            rel = os.path.relpath(abs_path, root).replace("\\", "/")
            name = fn[:-4]
            # Determine module (first path component)
            parts = rel.split("/")
            module = parts[0] if parts else "root"
            modules.add(module)
            entries.append(ListEntry(
                name=name,
                path=rel,
                module=module,
                full_key=rel[:-4],  # without .txt
            ))

    # Alias resolution: first in sorted full_key order wins (reference behaviour)
    alias: Dict[str, str] = {}
    for e in sorted(entries, key=lambda x: x.full_key):
        alias.setdefault(e.name, e.full_key)

    data = {
        "version": 1,
        "root": root,
        "built_at": time.time(),
        "count": len(entries),
        "modules": sorted(modules),
        "entries": [
            {"name": e.name, "path": e.path, "module": e.module, "full_key": e.full_key}
            for e in entries
        ],
        "alias": alias,
    }

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, separators=(",", ":"))
    print(f"Indexed {len(entries)} lists in {time.time()-t0:.1f}s -> {out_path}")
    return data


def load_index(path: str = INDEX_PATH) -> Dict:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def search_by_name(index: Dict, query: str, limit: int = 50) -> List[Dict]:
    """Substring match on list names (case-insensitive)."""
    q = query.lower()
    results = []
    for e in index["entries"]:
        if q in e["name"].lower():
            results.append(e)
            if len(results) >= limit:
                break
    return results


def search_by_module(index: Dict, module: str, limit: int = 50) -> List[Dict]:
    """All lists in a module (e.g., 'helpers', 'people/heads')."""
    results = []
    for e in index["entries"]:
        if e["module"] == module or e["full_key"].startswith(module + "/"):
            results.append(e)
            if len(results) >= limit:
                break
    return results


def resolve_alias(index: Dict, name: str) -> Optional[str]:
    """Resolve a bare name to its canonical full_key via alias table."""
    return index["alias"].get(name)


def search_by_content(
    root: str,
    pattern: str,
    *,
    limit: int = 50,
    case_insensitive: bool = True,
    fixed_strings: bool = False,
    modules: Optional[Sequence[str]] = None,
) -> List[Dict]:
    """Search list contents with ripgrep. Returns list of {path, line, line_num}."""
    cmd = ["rg", "--no-heading", "--line-number", "--with-filename"]
    if case_insensitive:
        cmd.append("-i")
    if fixed_strings:
        cmd.append("-F")
    # rg expects: rg [OPTIONS] PATTERN [PATH...]
    cmd.append(pattern)
    if modules:
        for m in modules:
            mp = os.path.join(root, m).replace("\\", "/")
            if os.path.isdir(mp):
                cmd.append(mp)
    else:
        cmd.append(root.replace("\\", "/"))

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        return [{"error": "rg timeout"}]
    except FileNotFoundError:
        return [{"error": "rg not found"}]

    results = []
    for line in proc.stdout.splitlines():
        if not line:
            continue
        # rg output: path:line_num:content (path may contain colons on Windows)
        # Split from right to handle drive letters and colons in content
        parts = line.rsplit(":", 2)
        if len(parts) != 3:
            continue
        path, lnum, content = parts
        # Normalize path separators
        path = path.replace("\\", "/")
        # Make path relative to root
        try:
            rel = os.path.relpath(path, root).replace("\\", "/")
        except ValueError:
            rel = path.replace("\\", "/")
        results.append({
            "path": rel,
            "line_num": int(lnum),
            "content": content,
            "name": rel[:-4] if rel.endswith(".txt") else rel,
        })
        if len(results) >= limit:
            break
    return results


def suggest_for_subject(
    index: Dict,
    subject: str,
    *,
    prefer_modules: Sequence[str] = (
        "animals", "people", "objects", "everyday_places", "genres",
        "vehicles", "clothing", "toys", "lairs", "jobs", "faiths",
    ),
    limit: int = 20,
) -> List[Dict]:
    """Heuristic: find lists relevant to a subject word.

    Strategy:
    1. Exact name match in preferred modules
    2. Substring match in preferred modules
    3. Content search for the subject word in preferred modules
    """
    subject_lc = subject.lower()
    seen: Set[str] = set()
    results: List[Dict] = []

    # 1. Exact name in preferred modules
    for e in index["entries"]:
        if e["name"].lower() == subject_lc and e["module"] in prefer_modules:
            key = e["full_key"]
            if key not in seen:
                seen.add(key)
                results.append({"match_type": "exact", **e})
                if len(results) >= limit:
                    return results

    # 2. Substring name match in preferred modules
    for e in index["entries"]:
        if subject_lc in e["name"].lower() and e["module"] in prefer_modules:
            key = e["full_key"]
            if key not in seen:
                seen.add(key)
                results.append({"match_type": "substring", **e})
                if len(results) >= limit:
                    return results

    # 3. Content search (requires rg, may be slower)
    try:
        content_hits = search_by_content(
            index["root"], subject, limit=limit, modules=prefer_modules
        )
        for hit in content_hits:
            key = hit["name"]
            if key not in seen:
                seen.add(key)
                results.append({"match_type": "content", **hit})
                if len(results) >= limit:
                    break
    except Exception:
        pass

    return results[:limit]


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv: Optional[List[str]] = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Search Guyanonymous Wildcards 2027")
    sub = ap.add_subparsers(dest="cmd", required=True)

    ap_build = sub.add_parser("build", help="Build the name index")
    ap_build.add_argument("--root", default=DEFAULT_ROOT)
    ap_build.add_argument("--out", default=INDEX_PATH)

    ap_name = sub.add_parser("name", help="Search by list name (substring)")
    ap_name.add_argument("query")
    ap_name.add_argument("--limit", type=int, default=50)
    ap_name.add_argument("--index", default=INDEX_PATH)

    ap_module = sub.add_parser("module", help="List all lists in a module")
    ap_module.add_argument("module")
    ap_module.add_argument("--limit", type=int, default=100)
    ap_module.add_argument("--index", default=INDEX_PATH)

    ap_content = sub.add_parser("content", help="Search list contents with rg")
    ap_content.add_argument("pattern")
    ap_content.add_argument("--limit", type=int, default=50)
    ap_content.add_argument("-i", "--ignore-case", action="store_true", default=True)
    ap_content.add_argument("-F", "--fixed", action="store_true")
    ap_content.add_argument("--modules", nargs="*", help="Restrict to modules")
    ap_content.add_argument("--root", default=DEFAULT_ROOT)
    ap_content.add_argument("--index", default=INDEX_PATH)

    ap_suggest = sub.add_parser("suggest", help="Heuristic suggestions for a subject")
    ap_suggest.add_argument("subject")
    ap_suggest.add_argument("--limit", type=int, default=20)
    ap_suggest.add_argument("--index", default=INDEX_PATH)

    ap_resolve = sub.add_parser("resolve", help="Resolve bare name to full_key")
    ap_resolve.add_argument("name")
    ap_resolve.add_argument("--index", default=INDEX_PATH)

    args = ap.parse_args(argv)

    if args.cmd == "build":
        build_index(args.root, args.out)
        return 0

    if not os.path.exists(args.index):
        print(f"Index not found: {args.index}. Run 'build' first.", file=sys.stderr)
        return 2

    index = load_index(args.index)

    if args.cmd == "name":
        results = search_by_name(index, args.query, args.limit)
        for r in results:
            print(f"{r['module']}/{r['name']}  ({r['path']})")
        return 0

    if args.cmd == "module":
        results = search_by_module(index, args.module, args.limit)
        for r in results:
            print(f"{r['module']}/{r['name']}  ({r['path']})")
        return 0

    if args.cmd == "content":
        results = search_by_content(
            args.root, args.pattern,
            limit=args.limit, case_insensitive=args.ignore_case,
            fixed_strings=args.fixed, modules=args.modules
        )
        for r in results:
            if "error" in r:
                print(f"Error: {r['error']}", file=sys.stderr)
            else:
                print(f"{r['path']}:{r['line_num']}: {r['content'][:120]}")
        return 0

    if args.cmd == "suggest":
        results = suggest_for_subject(index, args.subject, limit=args.limit)
        for r in results:
            mt = r.get("match_type", "?")
            print(f"[{mt}] {r.get('module','?')}/{r['name']}  ({r.get('path', r.get('full_key','?'))})")
        return 0

    if args.cmd == "resolve":
        key = resolve_alias(index, args.name)
        if key:
            print(key)
        else:
            print(f"No match for '{args.name}'", file=sys.stderr)
            return 1
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
