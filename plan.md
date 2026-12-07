# Plan — wildcard-prompt-forge

## Goal

A Hermes skill that turns "make an image of X with MODEL" into a finished
prompt, using the Guyanonymous Wildcards 2027 corpus as its vocabulary source.

## Constraints (from the user)

1. Must work as a **skill**, not an MCP server.
2. Must **generate prompts**, not images.
3. Must cover all modern models, with **MOSS-Image, Krea 2, MiniMax Image** as
   first-class targets.
4. The wildcards repo is kept **locally for reference** and used at runtime.
5. One-shot usage: "make an image of a duck with moss-image" -> prompt.

## Design decisions

### D1. Runtime resolution in Python, not in ComfyUI

The corpus must be expanded into a finished caption *before* it reaches the
user, because the user asked for a prompt. Two options:

- (a) Let ComfyUI expand `__name__` at generation time. Rejected: the user
  wants a prompt in chat, and the basic `stable-diffusion-webui-wildcards`
  extension only fills the first level (the repo README says so explicitly).
- (b) Expand locally with a faithful port of the reference resolver. Chosen.

The resolver is a port of Guyanonymous' Prompt Studio v3.5 (`parse()` /
`evalNodes()`), the implementation the repo author calls "tested, works".
Ported semantics: variable scanning, `${var=...}` defs, `__file$var__` binds,
depth cap 30, cycle detection, missing/empty markers, seeded determinism,
alias resolution by sorted path order.

### D2. Search: ripgrep over the corpus, not a 1 GB FTS index

Measured on this machine:
- Full-corpus FTS5 build: **~1 hour**, ~1.2 GB for 2,000 lists (extrapolated
  ~120 GB). Rejected outright.
- `rg -il duck` over the whole 1 GB corpus: **3.4 s**. Accepted.

So: `rg` for content search, a small JSON name index for list-name lookup and
alias resolution. The name index is ~198k entries, a few MB, built in seconds.

### D3. The corpus is the vocabulary; the model profile is the grammar

Wildcard lists give *subject detail* (people, animals, objects, places) and
*look* (styles, camera, light, composition). Model profiles give *grammar*:
MOSS-Image wants a full scene caption; Krea 2 wants flowing prose; Z-Image
wants the most important words first; tag models want comma lists.

Composition = wildcard subject clause + model-ordered look clause.

### D4. Output format

The skill returns the prompt and the model profile it was written for. It does
not call an image generator. If the user then asks to render it, that is a
separate step.

## Work items

| # | Item | Status |
|---|---|---|
| 1 | Clone wildcards repo locally | done |
| 2 | Study corpus structure + syntax | done |
| 3 | Extract authoritative resolver semantics from Prompt Studio | done |
| 4 | Collect official per-model guidance (ComfyUI template notes + vendor guides) | done |
| 5 | Write `wildcard_resolve.py` (faithful resolver) | done |
| 6 | Write `wildcard_search.py` (rg + name index) | done |
| 7 | Write `SKILL.md` | done |
| 8 | Write `references/models.md` (per-model profiles) | done |
| 9 | Write `references/wildcards.md` (corpus map + selection guide) | done |
| 10 | Install to `L:/hermes/home/skills/wildcard-prompt-forge/` | done |
| 11 | Verify: resolver, search, end-to-end prompts, LF endings | done |
| 12 | Evals | done |

## Risks

- **R1** Corpus drift — the repo gains new lists. Mitigated: the skill re-scans
  and rebuilds its index on demand; no hardcoded list inventory.
- **R2** A model gets a new version with different prompt rules. Mitigated:
  `references/models.md` is data, not code; update it.
- **R3** The resolver diverging from Prompt Studio. Mitigated: the port is
  behaviour-tested against the reference implementation's documented outputs
  in `evals/`.
