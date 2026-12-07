# Promptmaster Flex

Development repo for the **promptmaster-flex** Hermes skill — a prompt-generation
tool for diffusion models that searches the Guyanonymous Wildcards 2027 corpus
and composes model-appropriate prompts.

## What this is

This is the **development** repository. It holds the skill source, evals,
dev scripts, and planning docs. The installed skill lives separately at:

```
L:/hermes/home/skills/promptmaster-flex/
```

To update the installed skill after changes here, copy `skill/` contents over:

```bash
# from this repo root
cp -r skill/* L:/hermes/home/skills/promptmaster-flex/
```

## Repository layout

| Path | Purpose |
|---|---|
| `skill/` | Skill source (SKILL.md, scripts, references). |
| `evals/` | Eval prompts and test runner. |
| `scripts/` | Dev-only helpers (build/install/verify). |
| `reference_wildcards/` | Local clone of the wildcard corpus (gitignored). |

## The wildcard corpus

`reference_wildcards/` is a clone of
[Guyanonymous-x/guyanonymous_wildcards_2027](https://github.com/Guyanonymous-x/guyanonymous_wildcards_2027)
(~1 GB, 198k lists). It is **not** committed. Clone it separately:

```bash
git clone https://github.com/Guyanonymous-x/guyanonymous_wildcards_2027.git reference_wildcards
```

## Quick start

```bash
cd skill
python wildcard_prompt_forge.py "a man standing in a forest" --model moss-image
```

## Trigger

The skill activates on: **"generate a prompt of \<subject\> with \<model\>"**

## License

MIT
