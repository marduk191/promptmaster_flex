# Wildcards Corpus Reference — Guyanonymous Wildcards 2027 v2.0

This document maps the 198,080 wildcard lists (7.16M lines, ~1 GB) so the
skill can select relevant vocabulary for a given subject and model.

## Corpus Layout

```
reference_wildcards/
  adult/              1973 _prompt lists
  animals/            182  _prompt lists
  clothing/           626  _prompt lists
  everyday_places/    1851 _prompt lists
  faiths/             1592 _prompt lists
  genres/             2263 _prompt lists
  helpers/            452  _prompt lists  ← CORE (always needed)
  jobs/               2853 _prompt lists
  lairs/              203  _prompt lists
  medical/            5    _prompt lists
  medical_graphic/    117  _prompt lists
  objects/            1526 _prompt lists
  odd_places/         0    _prompt lists
  people/             260  _prompt lists  ← CORE
  toys/               1368 _prompt lists
  vehicles/           2401 _prompt lists
  vice/               0    _prompt lists
  weapons/            2    _prompt lists
```

**Core three modules** (required together): `people/`, `clothing/`, `helpers/`.
Every add-on module calls into these.

## Helpers Module (4,211 lists in 6 folders)

The helpers module is the "grammar engine" — it provides style, camera,
lighting, composition, and text building blocks.

### `helpers/look/styles/` (1,522 lists)
- **161 content-bearing styles** — each has a `_lines` variant that injects
  `${content}` at a specific position.
- **34 builder slots** — e.g., `__art_styles_all__`, `__art_subject_animal__`
- Key entry points:
  - `__art_styles_all__` = `${content=__content__}__art_styles_all_lines__`
  - `__art_styles_all_lines__` — 2,752 style lines, each with one `${content}`
  - `__content__` = `__any_create_random_mix_10_45_45_person_w_clothes__
    __pose_prompt_no_support__ __setting_prompt__`
  - Subject-specific: `__art_subject_animal__`, `__art_subject_myth__`,
    `__art_subject_object__`

### `helpers/look/camera_light_style/` (1,000+ lists)
- `__prompt_camera_light__` — 3 sentence templates combining shot/angle/lens/
  focus + light source/angle/color/shadow/volume
- `__fx_prompt__` — 11 effect prompts (fire, water, lightning, etc.)
- `__wx_prompt__` — weather prompts
- `__camv_prompt__` — camera + view prompts
- Individual pickers: `__cam_shot__`, `__cam_angle__`, `__cam_lens__`,
  `__cam_focus__`, `__lite_source__`, `__lite_angle__`, `__lite_color__`,
  `__lite_shadow__`, `__lite_volum__`

### `helpers/scene/actions_poses_conditions/` (1,645 lists)
- `__act_prompt__` — action prompts
- `__pose_prompt__` / `__pose_prompt_no_support__` — pose prompts
- `__map_prompt__` — map/location prompts

### `helpers/scene/weather_and_setting/` (1,000+ lists)
- `__sky_prompt__` — sky/atmosphere prompts
- `__setting_prompt__` — setting/environment prompts

### `helpers/shared_pickers/` (3 lists)
- Shared random pickers used across modules.

### `helpers/text/` (1,041 lists)
- Name pools, title generators, text fragments.

## Good First Entry Points (from README_helpers.txt)

| Wildcard | Purpose |
|----------|---------|
| `__fx_prompt__` | Effects (fire, water, magic, etc.) |
| `__wx_prompt__` | Weather & atmosphere |
| `__act_prompt__` | Actions & activities |
| `__map_prompt__` | Maps & locations |
| `__sky_prompt__` | Sky & celestial |
| `__camv_prompt__` | Camera + view composition |
| `__pose_prompt__` | Character poses |
| `__art_styles_all__` | Full style + content injection |

## Subject Modules — Selection Guide

| Subject | Primary Module | Key Subfolders |
|---------|----------------|----------------|
| People, characters | `people/` | heads, bodies, faces, expressions, groups |
| Clothing, outfits | `clothing/` | tops, bottoms, outerwear, footwear, accessories, costumes |
| Animals | `animals/animals/` | mammals, birds, reptiles, fantasy, specific species |
| Places, environments | `everyday_places/` | indoor, outdoor, nature, urban, rooms |
| | `odd_places/` | surreal, impossible, abstract spaces |
| | `lairs/` | creature homes, dungeons, bases |
| Objects, props | `objects/` | devices, furniture, food, weapons, vehicles, curios |
| Vehicles | `vehicles/` | land, air, water, sci-fi, fantasy |
| Genres, styles | `genres/` | fantasy, sci-fi, horror, cyberpunk, anime, historical |
| Jobs, roles | `jobs/` | professions, uniforms, workplaces |
| Faith, ritual | `faiths/` | religious, spiritual, ceremonial |
| Adult content | `adult/` | (separate module) |
| Medical | `medical/`, `medical_graphic/` | clinical, anatomical |
| Toys, collectibles | `toys/` | figures, dolls, games |
| Weapons | `weapons/` | melee, ranged, sci-fi, fantasy |

## Wildcard Syntax (Recap)

| Syntax | Meaning |
|--------|---------|
| `__name__` | Pick one random line from list `name` (recursive) |
| `__path/to/name__` | Explicit path; bare names resolve in any subfolder |
| `${name=...}` | Define variable `name` (lowercased), body expanded once |
| `${name}` | Use variable `name` |
| `__file$name__` | Bind wildcard to variable `name` |
| `$$` | Literal `$` |
| `N:: text` | Weighted line (when weights enabled) |
| `# comment` | Ignored (when comments enabled) |
| `{a\|b}` | Inline choice (when inline enabled) |
| `{2-3$$a$$b$$}` | Pick several (when inline enabled) |

## Resolution Rules (from Prompt Studio v3.5)

- Missing list → `[Missing: __name__]`
- Empty list → `[Empty: __name__]`
- Recursion depth cap 30; cycle → `[Circular: __name__]`
- Variables scanned up front; may be used before defined.
- Duplicate basenames: first in **sorted path order** wins.

## Duplicate Basenames

**719 basenames** collide across modules (e.g., `alc_glass_short.txt`,
`alc_served.txt` in multiple modules). The skill must:
- Prefer fully qualified `module/path/name` when possible.
- For bare names, document which module wins (sorted path order).
- Allow user to disambiguate with module prefix.

## Variable System

Only `${content}` is used in the corpus (8,105 occurrences, 164 definitions).
- `${content=default}` — default used if not overridden.
- Style `_lines` files: `${content}` appears at **start (572)** or **middle
  (1,476)** of line, never at end or as sole content.
- The skill should accept a `content` parameter and inject it via
  `${content=...}` before expanding style wildcards.

## _prompt Whole-Prompt Lists

These are complete prompt templates ending in `_prompt`. Counts per module:

| Module | _prompt Lists |
|--------|---------------|
| jobs | 2,853 |
| vehicles | 2,401 |
| genres | 2,263 |
| adult | 1,973 |
| everyday_places | 1,851 |
| faiths | 1,592 |
| objects | 1,526 |
| toys | 1,368 |
| clothing | 626 |
| helpers | 452 |
| people | 260 |
| lairs | 203 |
| animals | 182 |
| medical_graphic | 117 |
| medical | 5 |
| weapons | 2 |

**Strategy:** For a subject like "duck", check `_prompt` lists first
(`animals/animals/*_prompt*`, `genres/anthro_animals/*_prompt*`).
If none, compose from atomic lists.

## Multi-Person Convention

From README: "Image models tend to mix up several people in one picture.
So these prompts name everyone first ('The photo contains two people, Nancy
and Alan.'), describe each person after their name, and then use the names
for place, pose and action."

The skill should follow this when expanding people wildcards for multi-person
scenes.

## Corpus Statistics

- **198,101** `.txt` files
- **7,160,242** lines
- **1,000,560,996** bytes (~1.00 GB)
- **36.1** avg lines/file
- **198,080** lists (per README)

## Search & Selection Strategy (for the skill)

1. **Exact name match** in preferred subject modules.
2. **Substring match** in preferred modules.
3. **Content search** (rg) for subject word in preferred modules.
4. **Fallback:** generic `_prompt` lists in relevant modules.
5. **Composition:** If no direct match, build from atomic pickers:
   - Person: `__any_create_random_mix_10_45_45_person_w_clothes__`
   - Pose: `__pose_prompt_no_support__`
   - Setting: `__setting_prompt__`
   - Style: `__art_styles_all__` with `${content=...}`
   - Camera/light: `__prompt_camera_light__` or `__fx_prompt__`

## Updating the Corpus

```bash
cd reference_wildcards && git pull
python ../skill/scripts/wildcard_search.py build
```

The skill re-scans on demand; no hardcoded list inventory.
