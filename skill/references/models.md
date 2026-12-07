# Model Prompting Profiles

Authoritative per-model prompting rules for the wildcard-prompt-forge skill.
Sources: ComfyUI workflow template markdown notes, vendor documentation, and
community best-practice guides.

## Profile Schema

Each profile defines how to structure a prompt for a specific model family.
The skill composes: **subject clause** (from wildcards) + **look clause**
(style/camera/lighting from wildcards) ordered per the model's grammar.

```json
{
  "model_id": "moss-image",
  "family": "moss",
  "prompt_type": "caption",
  "structure": [
    "subject",
    "appearance",
    "clothing",
    "props",
    "composition",
    "environment",
    "lighting",
    "aesthetic"
  ],
  "max_tokens": 4000,
  "languages": ["en"],
  "negative_prompt": false,
  "special": {
    "quoted_text": true,
    "json_layout": true,
    "weight_syntax": "(word:-1) remove, (word:1.5) emphasize",
    "weight_note": "ComfyUI native (word:weight) ignored; use MossImagePromptWeight node"
  }
}
```

## Primary Targets (Full Profiles)

### MOSS-Image (moss-image, moss-sft, kromoss, serenity)

**Prompt type:** Full scene caption — describe the *finished image*, not the request.
**Format:** Natural language, tag sequences, or JSON layout all accepted.
**Length:** Up to 4K tokens (generator accepts 2,000 chars; model context 4K).
**Languages:** English works best; other languages supported but weaker.
**Quoted text:** Exact visible text in double quotes.
**Negative prompt:** Not relied upon (model ignores mostly).
**Weight syntax:** `(word:-1)` to remove, `(word:1.5)` to emphasize — requires
`MossImagePromptWeight` node (ComfyUI native `(word:weight)` does nothing;
Qwen3.5 LLM encoder ignores it).
**Structure order (recommended):**
1. Main subject + action/pose
2. Appearance details (face, body, distinguishing features)
3. Clothing & accessories
4. Props & held objects
5. Composition, framing, perspective
6. Environment & background
7. Lighting, color palette, mood
8. Overall aesthetic, medium, style

**CLIP type:** `moss_image` (uses Qwen3.5-9B text encoder)
**VAE:** `MOSSImageHFVAELoader(model_path)` — string path, not file picker.
**Templates:** `image_moss_image_t2i`, `image_moss_image_base_t2i`,
`image_moss_image_t2i_bboxes`, `image_moss_image_base_t2i_bboxes`,
`image_moss_image_edit`, `image_moss_image_color_depth_control`.

---

### Krea 2 (krea2, krea2-turbo, krea-dev)

**Prompt type:** Natural language prose — one or two cohesive paragraphs.
**Format:** Flowing English sentences; not comma-separated tags.
**Length:** Up to 2K resolution; long detailed prompts yield best results but
minimal prompts work fine.
**Quoted text:** Text to render in double quotes.
**Negative prompt:** Supported but not required.
**System prompt:** `Krea2SystemPrompt` node adds chat-template scaffolding;
provide only the instruction text. `Krea2SocialPrompt` for style references.
**Structure order (official, from Krea docs):**
1. Main Subject + Pose/Action
2. Appearance, Clothing & Details
3. Props & Materials
4. Composition, Framing & Perspective
5. Environment & Background
6. Lighting, Color Palette & Mood
7. Overall Aesthetic & Medium

**CLIP type:** `krea2` (dedicated CLIP)
**VAE:** `krea2_vae_experimental` or `SaintFame_Krea2_V1`
**Templates:** `image_krea2_turbo_t2i`, `image_krea2_turbo_t2i_int8`,
`image_krea2_turbo_int8_image_style_reference`, `flux1_krea_dev`,
`api_krea2_t2i`, `api_krea2_style_reference`, `api_krea3_t2i`, `api_krea3_image_edit`.

---

### MiniMax H3 Image (minimax-h3, h3-image)

**Prompt type:** Plain flowing English sentences — 120–350 words typical,
400–900 for complex multi-reference scenes.
**Format:** No special syntax; natural prose.
**Length:** API accepts up to 32,000 characters.
**Quoted text:** Keep required text in original language inside double quotes.
**Negative prompt:** **None** — model does not use negative prompts.
**References:** Up to 10 reference images named `<Picture 1>` … `<Picture 10>`;
Picture 1 is the one an edit changes.
**Settings (API/workflow):**
- Aspect ratio: set per generation
- **Draft 4 MP → Final 16 MP** (two-stage)
- **Enhance prompt: OFF** (model prefers exact prompt)
**Structure:** Single cohesive paragraph covering subject, appearance, setting,
lighting, mood, style in natural flow.

**CLIP type:** `minimax` (dedicated text encoder)
**VAE:** `minimax_h3_image_vae_fp16`
**Templates:** `image_minimax_h3_image_t2i`, `image_minimax_h3_image_edit`,
`image_minimax_h3_t2i`, `image_p_h3_t2i`, `api_minimax_h3_image_t2i`.

---

## Secondary Targets (Core Grammar Only)

### Z-Image (z-image, z-image-turbo)

**Prompt type:** Natural language with **most important words first**.
**Format:** Prose preferred; tag-like works but less optimal.
**Structure:** Lead with subject + key action, then details in descending
importance.
**Negative prompt:** Supported.

### FLUX.1 / FLUX.2 / FLUX.3

**Prompt type:** Natural language caption; detailed prose works well.
**Format:** Flowing sentences; comma tags accepted but less precise.
**Negative prompt:** Supported (via CFG).
**Structure:** Subject → appearance → clothing → setting → lighting → style.

### Qwen-Image / Qwen-Image-2.1

**Prompt type:** Bilingual (Chinese/English) natural language.
**Format:** Chinese prompts often yield better results for Chinese concepts.
**Negative prompt:** Supported.

### Chroma / Anima / HiDream / Ideogram / ERNIE / FireRed / Boogu / Lens / LongCat / MageFlow / Ming

**Prompt type:** Natural language caption (general diffusion grammar).
**Format:** Prose preferred; tag-style works for SDXL-compatible checkpoints.
**Negative prompt:** Supported.

### Generic SD / SDXL / Illustrious / Pony (tag-style)

**Prompt type:** Comma-separated tag list, **ordered by importance**.
**Format:** `subject, appearance, clothing, setting, lighting, style, quality tags`
**Negative prompt:** Standard quality/artifact negatives.
**Weight syntax:** Native `(word:1.5)` works.

---

## Model ID Mapping (for skill input)

| User Input | Profile ID | CLIP Type | Template Prefix |
|------------|------------|-----------|-----------------|
| moss-image | moss-image | moss_image | image_moss_image |
| moss-sft | moss-sft | moss_image | image_moss_image_base |
| kromoss | kromoss | moss_image | image_moss_image_base |
| serenity | serenity | moss_image | image_moss_image_base |
| krea2 | krea2 | krea2 | image_krea2_turbo |
| krea2-turbo | krea2-turbo | krea2 | image_krea2_turbo |
| krea-dev | krea-dev | krea2 | flux1_krea_dev |
| minimax | minimax-h3 | minimax | image_minimax_h3_image |
| h3-image | minimax-h3 | minimax | image_minimax_h3_image |
| z-image | z-image | (flux) | image_z_image_turbo |
| flux | flux | (flux) | image_flux |
| qwen | qwen-image | qwen_image | image_qwen |
| sdxl | sdxl | (stable_diffusion) | image_sdxl |

---

## Composition Rules for the Skill

1. **Subject clause** comes from wildcard expansion (people, animals, objects,
   places). Use `_prompt` whole-prompt lists when available, otherwise compose
   from `__any_create_random_mix_10_45_45_person_w_clothes__`,
   `__pose_prompt_no_support__`, `__setting_prompt__`, etc.

2. **Look clause** comes from helpers: `__fx_prompt__`, `__wx_prompt__`,
   `__act_prompt__`, `__map_prompt__`, `__sky_prompt__`, `__camv_prompt__`,
   `__pose_prompt__`, `__art_styles_all_lines__` (with `${content=...}`).

3. **Order per model profile** — the skill reorders the expanded clauses to
   match the model's expected structure.

4. **No raw wildcards** — final prompt must have zero `__name__` or `${var}`.

5. **Model-specific post-processing**:
   - MOSS: ensure quoted text for visible text; add weight markers if needed.
   - Krea: join clauses into 1–2 paragraphs with flow.
   - MiniMax: single paragraph, no negative prompt reminder.
   - Tag models: flatten to comma list, deduplicate, order by importance.
