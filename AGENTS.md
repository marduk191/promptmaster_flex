# AGENTS.md — Promptmaster Flex

A prompting skill for modern diffusion models, built on Guyanonymous' Wildcards 2027.

## What this project is

A Hermes skill (`wildcard-prompt-forge`) that turns a plain request like
"make an image of a duck with moss-image" into a **finished, model-appropriate
prompt** by searching the 198,080-list wildcard corpus and expanding the
matches into a single caption.

**This skill generates prompts. It does not generate images.**

## Layout

| Path | Purpose |
|---|---|
| `skill/` | The skill source. Installed to `L:/hermes/home/skills/wildcard-prompt-forge/`. |
| `reference_wildcards/` | Local clone of the wildcards repo (read-only reference + runtime data source). |
| `evals/` | Eval prompts, expectations, and graded outputs. |
| `scripts/` | Dev-only helpers (build/install/verify). Not part of the installed skill. |

## The wildcard corpus

`reference_wildcards/` is a clone of
<https://github.com/Guyanonymous-x/guyanonymous_wildcards_2027.git> (v2.0,
198,101 `.txt` lists, ~1.0 GB of text, 7.16M lines).

Do not edit it. Update with `git -C reference_wildcards pull`.

### Layout

```
reference_wildcards/
  adult/ animals/ clothing/ everyday_places/ faiths/ genres/ helpers/
  jobs/ lairs/ medical/ medical_graphic/ objects/ odd_places/ people/
  toys/ vehicles/ vice/ weapons/
  README.md, README_<module>.txt, catalog_<module>_v2.0.pdf
```

### Core three (always needed together)

`people/`, `clothing/`, `helpers/` — every add-on calls them.

### Syntax (authoritative source: Guyanonymous' Prompt Studio v3.5)

| Syntax | Meaning |
|---|---|
| `__name__` | Pick one random line from list `name`. Recursive: picked lines may contain more `__name__` calls. |
| `__path/to/name__` | Explicit path. Bare names resolve in any subfolder; a partial path is a miss. |
| `${name=...}` | Define variable `name` (lowercased). Body is expanded once, then reused. |
| `${name}` | Use variable `name`. |
| `__file$name__` | Bind the wildcard to variable `name` (equivalent to `${name=__file__}`). |
| `$$` | Literal `$`. |
| `N:: text` | Weighted line (only when weights are enabled). |
| `# comment` | Ignored when comments are enabled. |
| `{a\|b}` | Inline choice — only when inline mode is on. |
| `{2-3$$a$$b$$}` | Pick several — only when inline mode is on. |

Resolution rules (from the reference implementation):
- Missing list -> `[Missing: __name__]`, recorded as an issue.
- Empty list -> `[Empty: __name__]`.
- Recursion depth cap 30; a cycle -> `[Circular: __name__]`.
- Variables are scanned up front, so a variable may be used before it is defined.
- Duplicate basenames across modules: the first in **sorted path order** wins.

## Model coverage

The skill covers every modern text-to-image family ComfyUI ships templates for.
Per-model rules live in `skill/references/models.md`.

Primary targets (full profiles): **MOSS-Image**, **Krea 2**, **MiniMax H3 Image**.
Also covered: Z-Image, FLUX.1/2/3, Qwen-Image, Chroma, Anima, HiDream, Ideogram,
ERNIE, FireRed, Boogu, Lens, LongCat, MageFlow, Ming, Qwen-Image-2.1, and generic
SD/SDXL/Illustrious/Pony tag-style models.

## Rules

- Verify claims by running the script. "Works" requires output.
- Resolve wildcards with the real resolver (`skill/scripts/wildcard_resolve.py`).
  Do not hand-simulate expansion.
- Never ship a prompt with a raw `__name__` or `${var}` left in it.
- Keep `SKILL.md` under 500 lines. Push detail into `references/`.
- Skill `.md` files must be **LF** (CRLF renders as an empty body in the desktop viewer).
- Do not modify `reference_wildcards/` contents.

## Verification

```bash
python scripts/verify.py          # resolver + index + skill integrity
python evals/run_eval.py          # end-to-end prompt generation
```
