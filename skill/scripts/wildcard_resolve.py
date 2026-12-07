"""Expand Guyanonymous Wildcards 2027 templates into a finished prompt.

A faithful Python port of the resolver in Guyanonymous' Prompt Studio v3.5
(the implementation the wildcards repo calls "tested, works"). Semantics
mirrored from that source:

  __name__            pick one random line from list `name` (recursive)
  __path/to/name__    explicit path; bare names resolve in any subfolder
  __file$name__       bind the wildcard to variable `name`
  ${name=...}         define variable `name` (lowercased), body expanded once
  ${name}             use variable `name`
  $$                  a literal '$'
  N:: text            weighted line (when --weights)
  # comment           ignored (when --comments)
  {a|b}               inline choice (when --inline)
  {2-3$$a$$b$$}       pick several (when --inline)

Resolution rules:
  * missing list  -> "[Missing: __name__]"   (recorded as an issue)
  * empty list    -> "[Empty: __name__]"     (recorded as an issue)
  * depth cap 30, cycle -> "[Circular: __name__]"  (recorded as an issue)
  * variables are scanned up front, so a variable may be used before defined
  * duplicate basenames across modules: first in sorted path order wins
  * picks are seeded: same seed + same template -> same prompt

Usage:
    python wildcard_resolve.py "a duck on __farm_duck__" [--seed 42]
    python wildcard_resolve.py --file prompt.txt --model moss-image
    python wildcard_resolve.py --stdin
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Set, Tuple

MAX_DEPTH = 30

# __file__ or __path/to/file__ ; optional $bind suffix
TAG_RE = re.compile(r"__([A-Za-z0-9_\-./\\]+?)(?:\$([A-Za-z_][A-Za-z0-9_]*))?__")
VAR_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*(?:=([\s\S]*))?$")


# --------------------------------------------------------------------------
# Seeded randomness (xmur3 + mulberry32, same scheme as the reference)
# --------------------------------------------------------------------------

def xmur3(text: str) -> int:
    h = 1779033703 ^ len(text)
    for ch in text:
        h = (h ^ ord(ch)) * 3432918353
        h = ((h << 13) | (h >> 19)) & 0xFFFFFFFF
    h = (h ^ (h >> 16)) * 2246822707
    h = (h ^ (h >> 13)) * 3266489909
    return (h ^ (h >> 16)) & 0xFFFFFFFF


def mulberry32(a: int):
    def nxt() -> float:
        nonlocal a
        a = (a + 0x6D2B79F5) & 0xFFFFFFFF
        t = (a ^ (a >> 15)) * (1 | a)
        t = (t + ((t ^ (t >> 7)) * (61 | t))) & 0xFFFFFFFF
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296
    return nxt


def pick_index(seed: str, key: str, n: int) -> int:
    if n <= 0:
        return 0
    rnd = mulberry32(xmur3(f"{seed}|{key}"))
    return min(n - 1, int(rnd() * n))


def pick_weighted(seed: str, key: str, cum: Sequence[float]) -> int:
    rnd = mulberry32(xmur3(f"{seed}|{key}"))()
    total = cum[-1]
    for i, c in enumerate(cum):
        if rnd < c:
            return i
    return len(cum) - 1


# --------------------------------------------------------------------------
# Corpus
# --------------------------------------------------------------------------

def normalize_name(name: str) -> str:
    """Match the reference's normName(): backslash->slash, drop .txt, strip ./"""
    return (
        name.strip()
        .replace("\\", "/")
        .replace(".txt", "")
        .lstrip("./")
        .strip("/")
    )


class Corpus:
    """Lazy, cached view of the wildcards folder."""

    def __init__(self, root: str):
        self.root = os.path.abspath(root)
        self._index: Optional[Dict[str, str]] = None      # "module/path/name" -> abs path
        self._alias: Dict[str, str] = {}                   # basename -> key
        self._lines: Dict[str, List[str]] = {}             # abs path -> parsed lines
        self._weights: Dict[str, List[float]] = {}
        self._ast: Dict[Tuple[str, int], List] = {}

    # -- discovery ---------------------------------------------------------

    def _scan(self) -> None:
        if self._index is not None:
            return
        index: Dict[str, str] = {}
        for dirpath, dirnames, filenames in os.walk(self.root):
            dirnames[:] = [d for d in dirnames if d != ".git"]
            for fn in filenames:
                if not fn.endswith(".txt"):
                    continue
                abs_path = os.path.join(dirpath, fn)
                rel = os.path.relpath(abs_path, self.root).replace("\\", "/")
                index[rel[:-4]] = abs_path          # key without .txt
        self._index = index
        # Alias: first in sorted path order (reference behaviour)
        alias: Dict[str, str] = {}
        for key in sorted(index):
            base = key.split("/")[-1]
            alias.setdefault(base, key)
        self._alias = alias

    def resolve(self, name: str) -> Optional[str]:
        """Resolve a wildcard name to an absolute path, or None."""
        self._scan()
        assert self._index is not None
        norm = normalize_name(name)
        if norm in self._index:
            return self._index[norm]
        # bare name only: fall back to the alias table
        if "/" not in norm:
            key = self._alias.get(norm.split("/")[-1])
            if key:
                return self._index[key]
        return None

    def list_names(self) -> List[str]:
        self._scan()
        assert self._index is not None
        return sorted(self._index)

    # -- content -----------------------------------------------------------

    def load(self, abs_path: str, comments: bool = True,
             weights: bool = False) -> Tuple[List[str], List[float]]:
        cached = self._lines.get(abs_path)
        if cached is not None and not weights:
            return cached, self._weights[abs_path]
        try:
            with open(abs_path, "r", encoding="utf-8", errors="replace") as fh:
                raw = fh.read()
        except OSError:
            raw = ""
        lines: List[str] = []
        wts: List[float] = []
        for line in raw.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
            line = line.strip()
            if not line:
                continue
            if comments and line.startswith("#"):
                continue
            wt = 1.0
            if weights:
                m = re.match(r"^(\d+(?:\.\d+)?)\s*::\s*(.*)$", line)
                if m:
                    wt = float(m.group(1))
                    line = m.group(2).strip()
                    if not line:
                        continue
            lines.append(line)
            wts.append(wt)
        self._lines[abs_path] = lines
        self._weights[abs_path] = wts
        return lines, wts

    def ast(self, abs_path: str, idx: int, inline: bool) -> List:
        key = (abs_path, idx)
        if key not in self._ast:
            self._ast[key] = parse(self._lines[abs_path][idx], inline)
        return self._ast[key]


# --------------------------------------------------------------------------
# Parsing
# --------------------------------------------------------------------------

@dataclass
class Node:
    kind: str                        # 'text' | 'def' | 'use' | 'wc' | 'choice'
    value: str = ""
    name: str = ""
    body: List = field(default_factory=list)
    bind: Optional[str] = None
    raw: str = ""
    options: List[List] = field(default_factory=list)
    option_weights: List[float] = field(default_factory=list)
    multi: Optional[Dict] = None


def parse(src: str, inline: bool = False) -> List[Node]:
    """Port of the reference parse(). Single shared cursor, no index guessing."""
    nodes: List[Node] = []
    buf: List[str] = []
    i = 0
    depth = 0
    in_choice = False

    def flush() -> None:
        if buf:
            nodes.append(Node("text", value="".join(buf)))
            buf.clear()

    def find_close(start: int) -> int:
        d = 0
        for j in range(start, len(src)):
            if src[j] == "{":
                d += 1
            elif src[j] == "}":
                d -= 1
                if d == 0:
                    return j
        return -1

    def strip_weight(opt: List[Node]) -> float:
        if not inline or not opt or opt[0].kind != "text":
            return 1.0
        m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*::\s?", opt[0].value)
        if not m:
            return 1.0
        opt[0].value = opt[0].value[len(m.group(0)):]
        if not opt[0].value:
            opt.pop(0)
        return float(m.group(1))

    while i < len(src):
        ch = src[i]

        if ch == "_" and i + 1 < len(src) and src[i + 1] == "_":
            m = TAG_RE.match(src, i)
            if m:
                flush()
                nodes.append(Node(
                    "wc",
                    name=normalize_name(m.group(1)),
                    raw=m.group(0),
                    bind=m.group(2).lower() if m.group(2) else None,
                ))
                i = m.end()
                continue

        if ch == "$":
            if i + 1 < len(src) and src[i + 1] == "$":
                buf.append("$")
                i += 2
                continue
            if i + 1 < len(src) and src[i + 1] == "{":
                close = find_close(i + 1)
                if close > 0:
                    m = VAR_RE.match(src[i + 2:close])
                    if m:
                        at_line_start = i == 0 or src[i - 1] == "\n"
                        flush()
                        nm = m.group(1).lower()
                        if m.group(2) is not None:
                            nodes.append(Node("def", name=nm,
                                              body=parse(m.group(2), inline)))
                            i = close + 1
                            if at_line_start:
                                if i < len(src) and src[i] == "\r":
                                    i += 1
                                if i < len(src) and src[i] == "\n":
                                    i += 1
                        else:
                            nodes.append(Node("use", name=nm))
                            i = close + 1
                        continue

        if inline and ch == "{" and find_close(i) > 0:
            flush()
            i += 1
            multi = None
            hm = re.match(r"^(\d+)(?:-(\d+))?\$(?:([^$|{}]*)\$)?", src[i:i + 120])
            if hm:
                x = int(hm.group(1))
                y = int(hm.group(2)) if hm.group(2) is not None else x
                multi = {"min": min(x, y), "max": max(x, y),
                         "sep": hm.group(3) if hm.group(3) is not None else ", "}
                i += len(hm.group(0))
            options: List[List] = []
            oweights: List[float] = []
            while True:
                # parse one option up to `|` or `}` at depth 0
                opt_nodes: List[Node] = []
                opt_buf: List[str] = []
                odepth = 0

                def opt_flush() -> None:
                    if opt_buf:
                        opt_nodes.append(Node("text", value="".join(opt_buf)))
                        opt_buf.clear()

                while i < len(src):
                    c = src[i]
                    if c == "_" and i + 1 < len(src) and src[i + 1] == "_":
                        m = TAG_RE.match(src, i)
                        if m:
                            opt_flush()
                            opt_nodes.append(Node(
                                "wc",
                                name=normalize_name(m.group(1)),
                                raw=m.group(0),
                                bind=m.group(2).lower() if m.group(2) else None,
                            ))
                            i = m.end()
                            continue
                    if c == "$":
                        if i + 1 < len(src) and src[i + 1] == "$":
                            opt_buf.append("$")
                            i += 2
                            continue
                        if i + 1 < len(src) and src[i + 1] == "{":
                            close = find_close(i + 1)
                            if close > 0:
                                m = VAR_RE.match(src[i + 2:close])
                                if m:
                                    opt_flush()
                                    nm = m.group(1).lower()
                                    if m.group(2) is not None:
                                        opt_nodes.append(Node(
                                            "def", name=nm,
                                            body=parse(m.group(2), inline)))
                                    else:
                                        opt_nodes.append(Node("use", name=nm))
                                    i = close + 1
                                    continue
                    if inline and c == "{" and find_close(i) > 0:
                        opt_flush()
                        i += 1
                        sub_multi = None
                        hm2 = re.match(r"^(\d+)(?:-(\d+))?\$(?:([^$|{}]*)\$)?",
                                       src[i:i + 120])
                        if hm2:
                            sx = int(hm2.group(1))
                            sy = int(hm2.group(2)) if hm2.group(2) is not None else sx
                            sub_multi = {"min": min(sx, sy), "max": max(sx, sy),
                                         "sep": hm2.group(3) if hm2.group(3) is not None
                                         else ", "}
                            i += len(hm2.group(0))
                        sub_opts: List[List] = []
                        sub_w: List[float] = []
                        while True:
                            sub_nodes: List[Node] = []
                            sub_buf: List[str] = []
                            sdepth = 0

                            def sub_flush() -> None:
                                if sub_buf:
                                    sub_nodes.append(Node("text",
                                                          value="".join(sub_buf)))
                                    sub_buf.clear()

                            while i < len(src):
                                cc = src[i]
                                if cc == "_" and i + 1 < len(src) and src[i + 1] == "_":
                                    mm = TAG_RE.match(src, i)
                                    if mm:
                                        sub_flush()
                                        sub_nodes.append(Node(
                                            "wc",
                                            name=normalize_name(mm.group(1)),
                                            raw=mm.group(0),
                                            bind=mm.group(2).lower()
                                            if mm.group(2) else None,
                                        ))
                                        i = mm.end()
                                        continue
                                if cc == "$":
                                    if i + 1 < len(src) and src[i + 1] == "$":
                                        sub_buf.append("$")
                                        i += 2
                                        continue
                                    if i + 1 < len(src) and src[i + 1] == "{":
                                        cclose = find_close(i + 1)
                                        if cclose > 0:
                                            vm = VAR_RE.match(src[i + 2:cclose])
                                            if vm:
                                                sub_flush()
                                                vnm = vm.group(1).lower()
                                                if vm.group(2) is not None:
                                                    sub_nodes.append(Node(
                                                        "def", name=vnm,
                                                        body=parse(vm.group(2), inline)))
                                                else:
                                                    sub_nodes.append(Node("use", name=vnm))
                                                i = cclose + 1
                                                continue
                                if cc in "([{":
                                    sdepth += 1
                                elif cc in ")]}":
                                    if cc == "}" and sdepth == 0:
                                        break
                                    sdepth -= 1
                                elif cc == "|" and sdepth == 0:
                                    break
                                sub_buf.append(cc)
                                i += 1
                            sub_flush()
                            sub_w.append(strip_weight(sub_nodes))
                            sub_opts.append(sub_nodes)
                            if i < len(src) and src[i] == "|":
                                i += 1
                                continue
                            break
                        if i < len(src) and src[i] == "}":
                            i += 1
                        opt_nodes.append(Node("choice", options=sub_opts,
                                              option_weights=sub_w,
                                              multi=sub_multi))
                        continue
                    if c in "([":
                        odepth += 1
                    elif c in ")]" and odepth > 0:
                        odepth -= 1
                    elif c == "}" and odepth == 0:
                        break
                    elif c == "|" and odepth == 0:
                        break
                    opt_buf.append(c)
                    i += 1
                opt_flush()
                oweights.append(strip_weight(opt_nodes))
                options.append(opt_nodes)
                if i < len(src) and src[i] == "|":
                    i += 1
                    continue
                break
            if i < len(src) and src[i] == "}":
                i += 1
            nodes.append(Node("choice", options=options,
                              option_weights=oweights, multi=multi))
            continue

        if in_choice:
            if ch in "([":
                depth += 1
            elif ch in ")]" and depth > 0:
                depth -= 1
            elif ch == "}" or (ch == "|" and depth == 0):
                break

        buf.append(ch)
        i += 1

    flush()
    return nodes


# --------------------------------------------------------------------------
# Evaluation
# --------------------------------------------------------------------------

@dataclass
class Issues:
    missing: Set[str] = field(default_factory=set)
    empty: Set[str] = field(default_factory=set)
    cyclic: Set[str] = field(default_factory=set)
    undefined_vars: Set[str] = field(default_factory=set)
    conflicts: Set[str] = field(default_factory=set)

    def as_dict(self) -> Dict[str, List[str]]:
        return {
            "missing": sorted(self.missing),
            "empty": sorted(self.empty),
            "cyclic": sorted(self.cyclic),
            "undefined_vars": sorted(self.undefined_vars),
            "conflicts": sorted(self.conflicts),
        }

    @property
    def ok(self) -> bool:
        return not (self.missing or self.empty or self.cyclic
                    or self.undefined_vars or self.conflicts)


class Resolver:
    def __init__(self, corpus: Corpus, seed: str = "0", comments: bool = True,
                 weights: bool = False, inline: bool = False):
        self.corpus = corpus
        self.seed = seed
        self.comments = comments
        self.weights = weights
        self.inline = inline
        self.issues = Issues()
        self.used_lists: Set[str] = set()

    # -- variable definitions ---------------------------------------------

    def scan_defs(self, nodes: Sequence[Node], defs: Dict[str, Tuple[List, str]],
                  conflicts: Set[str]) -> None:
        for n in nodes:
            if n.kind == "def":
                if n.name not in defs:
                    defs[n.name] = (n.body, "def")
                elif defs[n.name][1] != "def":
                    conflicts.add(n.name)
                self.scan_defs(n.body, defs, conflicts)
            elif n.kind == "wc" and n.bind:
                if n.name not in defs:
                    defs[n.name] = ([Node("wc", name=n.name, raw=n.raw)], n.name)
                self.scan_defs(defs[n.name][0], defs, conflicts)
            elif n.kind == "choice":
                for opt in n.options:
                    self.scan_defs(opt, defs, conflicts)

    # -- evaluation --------------------------------------------------------

    def resolve(self, template: str) -> Tuple[str, Issues]:
        top = parse(template, self.inline)
        defs: Dict[str, Tuple[List, str]] = {}
        self.scan_defs(top, defs, self.issues.conflicts)
        ctx = _Ctx(seed=self.seed, defs=defs, issues=self.issues)
        out = self._eval_nodes(top, "root", ctx, 0, [])
        return "".join(out), self.issues

    def _eval_var(self, name: str, ctx: "_Ctx", depth: int,
                  stack: List[str]) -> Optional[List[str]]:
        if name in ctx.vars:
            return ctx.vars[name]
        if name not in ctx.defs:
            return None
        if name in ctx.vstack:
            ctx.issues.cyclic.add("$" + name)
            return [f"[Circular: ${name}]"]
        ctx.vstack.append(name)
        body = ctx.defs[name][0]
        kids = self._eval_nodes(body, "$" + name, ctx, depth + 1, stack)
        ctx.vstack.pop()
        ctx.vars[name] = kids
        return kids

    def _eval_nodes(self, nodes: Sequence[Node], path: str, ctx: "_Ctx",
                    depth: int, stack: List[str]) -> List[str]:
        out: List[str] = []
        counts: Dict[str, int] = {}

        for n in nodes:
            if n.kind == "text":
                out.append(n.value)
                continue

            if n.kind == "def":
                if n.name not in ctx.defs:
                    ctx.defs[n.name] = (n.body, "def")
                v = self._eval_var(n.name, ctx, depth, stack)
                if v is None:
                    ctx.issues.undefined_vars.add(n.name)
                    out.append(f"[Undefined: ${n.name}]")
                else:
                    out.extend(v)
                continue

            if n.kind == "use" or (n.kind == "wc" and n.bind):
                name: str = n.name if n.kind == "use" else (n.bind or "")
                if n.kind == "wc" and name not in ctx.defs:
                    ctx.defs[name] = ([Node("wc", name=n.name, raw=n.raw)], n.name)
                v = self._eval_var(name, ctx, depth, stack)
                if v is None:
                    ctx.issues.undefined_vars.add(name)
                    out.append(f"[Undefined: ${name}]")
                else:
                    out.extend(v)
                continue

            if n.kind == "wc":
                c = counts.get(n.name, 0) + 1
                counts[n.name] = c
                key = f"{path}/{n.name}#{c}"
                abs_path = self.corpus.resolve(n.name)
                if abs_path is None:
                    ctx.issues.missing.add(n.name)
                    out.append(f"[Missing: __{n.name}__]")
                    continue
                if depth >= MAX_DEPTH or abs_path in stack:
                    ctx.issues.cyclic.add(n.name)
                    out.append(f"[Circular: __{n.name}__]")
                    continue
                lines, wts = self.corpus.load(abs_path, self.comments, self.weights)
                active = [i for i, w in enumerate(wts) if w > 0]
                if not active:
                    ctx.issues.empty.add(n.name)
                    out.append(f"[Empty: __{n.name}__]")
                    continue
                self.used_lists.add(n.name)
                if any(w != 1.0 for w in wts):
                    cum: List[float] = []
                    t = 0.0
                    for i in active:
                        t += wts[i]
                        cum.append(t)
                    idx = active[pick_weighted(ctx.seed, key, cum)]
                else:
                    idx = active[pick_index(ctx.seed, key, len(active))]
                ast = self.corpus.ast(abs_path, idx, self.inline)
                out.extend(self._eval_nodes(ast, f"{key}[{idx}]", ctx,
                                            depth + 1, stack + [abs_path]))
                continue

            if n.kind == "choice":
                c = counts.get("{}", 0) + 1
                counts["{}"] = c
                key = f"{path}/{{}}#{c}"
                pool = [i for i, w in enumerate(n.option_weights) if w > 0]
                if not pool:
                    pool = list(range(len(n.options)))
                if n.multi:
                    rnd = mulberry32(xmur3(f"{ctx.seed}|{key}|multi"))
                    k = min(n.multi["min"]
                            + int(rnd() * (n.multi["max"] - n.multi["min"] + 1)),
                            len(pool))
                    avail = list(pool)
                    chosen: List[int] = []
                    while len(chosen) < k and avail:
                        total = sum(n.option_weights[i] if n.option_weights[i] > 0
                                    else 1 for i in avail)
                        r = rnd() * total
                        j = 0
                        for j in range(len(avail) - 1):
                            w = n.option_weights[avail[j]]
                            w = w if w > 0 else 1
                            if r < w:
                                break
                            r -= w
                        chosen.append(avail.pop(j))
                    chosen.sort()
                    for t, ci in enumerate(chosen):
                        if t:
                            out.append(n.multi["sep"])
                        out.extend(self._eval_nodes(n.options[ci],
                                                    f"{key}[{ci}]", ctx,
                                                    depth + 1, stack))
                    continue
                if any(n.option_weights[i] != 1.0 for i in pool):
                    cum = []
                    t = 0.0
                    for i in pool:
                        w = n.option_weights[i]
                        t += w if w > 0 else 1
                        cum.append(t)
                    idx = pool[pick_weighted(ctx.seed, key, cum)]
                else:
                    idx = pool[pick_index(ctx.seed, key, len(pool))]
                out.extend(self._eval_nodes(n.options[idx], f"{key}[{idx}]",
                                            ctx, depth + 1, stack))

        return out


@dataclass
class _Ctx:
    seed: str
    defs: Dict[str, Tuple[List, str]]
    issues: Issues
    vars: Dict[str, List[str]] = field(default_factory=dict)
    vstack: List[str] = field(default_factory=list)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def default_corpus_root() -> str:
    env = os.environ.get("WILDCARDS_ROOT")
    if env and os.path.isdir(env):
        return env
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(here, "reference_wildcards"),
        os.path.join(here, "..", "reference_wildcards"),
        os.path.join(here, "..", "..", "reference_wildcards"),
        "L:/Promptmaster_flex/reference_wildcards",
    ]
    for c in candidates:
        c = os.path.abspath(c)
        if os.path.isdir(c):
            return c
    return candidates[-1]


def tidy(text: str) -> str:
    """Collapse the whitespace that wildcard joining leaves behind."""
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\s+([,.;:!?])", r"\1", text)
    text = re.sub(r"([,;:])\s*([,.;:])", r"\1", text)
    text = re.sub(r"\s*\n\s*", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Expand Guyanonymous Wildcards 2027 templates.")
    ap.add_argument("template", nargs="?", help="prompt template to expand")
    ap.add_argument("--file", help="read the template from a file")
    ap.add_argument("--stdin", action="store_true", help="read the template from stdin")
    ap.add_argument("--root", default=None, help="wildcards repo root")
    ap.add_argument("--seed", default="0", help="seed for deterministic picks")
    ap.add_argument("--comments", action="store_true", default=True,
                    help="ignore '#' lines (default)")
    ap.add_argument("--no-comments", dest="comments", action="store_false")
    ap.add_argument("--weights", action="store_true", help="enable 'N:: text' weights")
    ap.add_argument("--inline", action="store_true",
                    help="enable '{a|b}' inline choices")
    ap.add_argument("--json", action="store_true", help="emit JSON")
    ap.add_argument("--raw", action="store_true", help="do not tidy whitespace")
    ap.add_argument("--list-used", action="store_true",
                    help="print the lists that were expanded")
    args = ap.parse_args(argv)

    if args.file:
        with open(args.file, "r", encoding="utf-8") as fh:
            template = fh.read()
    elif args.stdin:
        template = sys.stdin.read()
    elif args.template:
        template = args.template
    else:
        ap.error("need a template, --file, or --stdin")

    root = args.root or default_corpus_root()
    if not os.path.isdir(root):
        print(f"error: wildcards root not found: {root}", file=sys.stderr)
        return 2

    corpus = Corpus(root)
    resolver = Resolver(corpus, seed=args.seed, comments=args.comments,
                        weights=args.weights, inline=args.inline)
    text, issues = resolver.resolve(template)
    if not args.raw:
        text = tidy(text)

    if args.json:
        payload = {
            "prompt": text,
            "seed": args.seed,
            "root": root,
            "issues": issues.as_dict(),
            "lists_used": sorted(resolver.used_lists),
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(text)
        if args.list_used:
            print("\n--- lists used ---")
            for name in sorted(resolver.used_lists):
                print(" ", name)
        if not issues.ok:
            print("\n--- issues ---")
            for kind, vals in issues.as_dict().items():
                for v in vals:
                    print(f"  {kind}: {v}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
