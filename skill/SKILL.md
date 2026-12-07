---
name: wildcard-prompt-forge
version: "1.0.0"
description: "Generate model-appropriate prompts from Guyanonymous Wildcards 2027 for modern diffusion models (MOSS-Image, Krea 2, MiniMax H3, Z-Image, FLUX, Qwen, SDXL, etc.)"
author: marduk191
category: prompting
tags: [diffusion, prompting, wildcards, moss-image, krea2, minimax, comfyui]
requires: [python3, rg]
---

# Wildcard Prompt Forge

A Hermes skill that turns a casual request like
> **make an image of a duck with moss-image**

into a finished, model-appropriate prompt by searching the 198,080-list
Guyanonymous Wildcards 2027 corpus and expanding the matches.

**This skill generates prompts. It does not generate images.**

## Quick Start

```bash
# In Hermes chat:
make an image of a duck with moss-image
make an image of cyberpunk cityscape with krea2
make an image of fantasy dragon with minimax
```

## What It Does

1. **Parses your request** — extracts the subject ("duck") and model
   ("moss-image").
2. **Searches the wildcard corpus** — finds relevant lists (animals, styles,
   camera, lighting, etc.) using ripgrep + name index.
3. **Expands wildcards** — runs the reference resolver (Prompt Studio v3.5
   semantics) to recursively resolve `__name__`, `${var=...}`, `__file$var__`,
   weighted lines, inline choices, etc.
4. **Structures for the model** — reorders the expanded clauses to match the
   target model's prompting grammar (caption vs. prose vs. tags).
5. **Returns the finished prompt** — ready to paste into ComfyUI or API.

## Supported Models

| Model Family | Profile ID | Prompt Style |
|--------------|------------|--------------|
| MOSS-Image | `moss-image` | Full scene caption, natural language or tags |
| MOSS-SFT / Kromoss / Serenity | `moss-sft` | Same as MOSS-Image |
| Krea 2 / Krea 2 Turbo | `krea2` | Natural language prose (1–2 paragraphs) |
| Krea Dev | `krea-dev` | Same as Krea 2 |
| MiniMax H3 Image | `minimax` | Flowing English, 120–900 words, no negative |
| Z-Image / Z-Image Turbo | `z-image` | Natural language, important words first |
| FLUX.1 / 2 / 3 | `flux` | Natural language caption |
| Qwen-Image / 2.1 | `qwen` | Bilingual natural language |
| SD / SDXL / Illustrious / Pony | `sdxl` | Comma-separated tags by importance |

Alias mapping: `krea2-turbo` → `krea2`, `h3-image` → `minimax`, etc.

## Usage Examples

### Basic
```
make an image of a duck with moss-image
```
→ MOSS-Image caption: "A mallard duck with a glossy green head, a white
neck ring, a brown chest and a yellow bill, standing in a sunlit pond with
reeds, soft morning light, photorealistic, 85mm lens, f/2.8"

### With Style Guidance
```
make an image of a cyberpunk samurai with krea2
```
→ Krea 2 prose: "A cyberpunk samurai stands in a rain-slick neon alley,
wearing matte-black armor with glowing blue circuit traces, katana drawn.
The composition centers the figure low in frame, looking up at towering
holographic advertisements. Moody cyan-magenta rim light, volumetric fog,
cinematic 35mm film grain, neo-Tokyo aesthetic."

### Complex Subject
```
make an image of fantasy dragon in ancient ruins with minimax
```
→ MiniMax H3 prose: "An ancient dragon coils around the shattered columns
of a forgotten temple, scales shimmering with iridescent teal and gold.
Sunlight pierces the canopy above, catching dust motes around massive
wings folded against its flanks. The ruins are overgrown with vines and
moss, stone worn smooth by centuries. Majestic, solemn, fantasy oil
painting style, epic scale."

## How to Invoke

In Hermes chat, use natural language:
- `make an image of <subject> with <model>`
- `create a prompt for <subject> using <model>`
- `prompt: <subject> | model: <model>`

The skill auto-detects the pattern and returns the prompt.

## Configuration

Environment variables (optional):
- `WILDCARDS_ROOT` — path to the wildcards repo (default:
  `L:/Promptmaster_flex/reference_wildcards`)
- `WILDCARDS_INDEX` — path to the name index JSON (default:
  `L:/hermes/home/cache/scratch/wildcard_index.json`)

The index is built automatically on first use (`wildcard_search.py build`).

## Under the Hood

### Resolver (`wildcard_resolve.py`)
Faithful Python port of Guyanonymous' Prompt Studio v3.5 resolver.
Handles:
- Recursive `__name__` expansion (depth cap 30, cycle detection)
- Variable definitions `${var=...}` and uses `${var}`
- Bind syntax `__file$var__`
- Weighted lines `N:: text`
- Inline choices `{a|b}` and multi-pick `{2-3$$a$$b$$}`
- Comments `# ...`
- Deterministic seeded picks (xmur3 + mulberry32)
- Missing/empty/circular markers

### Search (`wildcard_search.py`)
- **Name index**: JSON alias table (198k entries, ~3 MB, builds in 3 s)
- **Content search**: ripgrep over 1 GB corpus (~3 s for "duck")
- **Heuristic suggest**: exact → substring → content match in preferred modules

### Model Profiles (`references/models.md`)
Per-model grammar rules sourced from ComfyUI template markdown notes and
vendor docs. The skill reorders expanded clauses to match each model's
expected structure.

### Wildcards Map (`references/wildcards.md`)
Module/folder guide for selecting relevant vocabulary given a subject.

## Verification

```bash
# Resolver + index + skill integrity
python scripts/verify.py

# End-to-end prompt generation tests
python evals/run_eval.py
```

## Files

```
skill/
  scripts/
    wildcard_resolve.py    # Core resolver (Prompt Studio v3.5 port)
    wildcard_search.py     # rg + name index search
  references/
    models.md              # Per-model prompting profiles
    wildcards.md           # Corpus map & selection guide
  SKILL.md                 # This file
```

## Limitations

- Does not generate images — only prompts.
- Requires local wildcards clone (`reference_wildcards/`) and `rg`.
- Variable system only supports `${content}` (corpus constraint).
- Duplicate basenames across modules resolved by sorted path order.
- No embedding-based semantic search — lexical only.

## License

Skill code: MIT. Wildcards corpus: Guyanonymous' Wildcards 2027 (see
`reference_wildcards/README.md` for terms).
