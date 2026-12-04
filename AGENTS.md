# Agent instructions

## Project goal
Build original vertical mystery/fantasy story videos for "In This Town..." using a repeatable, free-first production pipeline. The target visual language is cinematic voxel/block-world 3D: expressive block characters, readable environments, saturated warm color, dramatic lighting, deliberate camera motion, and bold yellow captions with a heavy black outline.

## Required workflow
1. Read the relevant skill in `skills/voxel-video-studio/` before changing the pipeline.
2. Follow the stage order in `agents/manifest.json`; each stage must produce a named artifact for the next stage.
3. Keep story, scene plan, assets, voice, subtitles, render, QA report, and publishing as separate concerns.
4. Prefer free/local tools. Do not add paid API dependencies or require an OpenAI API key. Any optional paid provider must be disabled by default and documented.
5. Never claim a video is truly 3D/animated unless the render contains 3D geometry and visible motion. Static generated frames are not equivalent.
6. Never claim a video is viral or guarantee views.
7. Publishing is a separate final stage. Do not publish during tests. A successful Buffer response means queued, not published.

## Engineering rules
- Preserve existing user data and unrelated code.
- Never commit secrets, tokens, generated media, or local environment files.
- Keep dry-run and local preview paths available.
- Add deterministic tests for story/scene contracts, timing, captions, and render command construction.
- Verify with repository-defined checks and report commands/results honestly.

## Imported claude-obsidian knowledge skills

- The repository vendors the 15 portable skill prompts from claude-obsidian v3.0.1 under `skills/` and three read-only agent definitions under `agents/obsidian-*.md`.
- Use only the skills that fit the current task (for example, `think` for structured reasoning, `autoresearch` for bounded source research, and `wiki-lint`/the verifier for review).
- This is a prompt-and-agent import only. Do not claim the upstream Obsidian CLI, vault runtime, or missing reference corpus is installed. Do not run upstream CLI commands unless the required runtime is separately present.
- These knowledge skills do not replace the project's voxel-video production stages and do not generate or render video.

## Video craft and design guidance

- Before changing shot motion or scene transitions, consult `skills/hyperframes-motion-doctrine/SKILL.md` and `skills/hyperframes-cut-the-curve/SKILL.md`; use `captions-overlay` for caption placement and `seam-craft` for compositing safety.
- Use `skills/impeccable/SKILL.md` plus its selected `reference/` pages for typography, animation, critique, and polish. Keep captions as overlays; do not reserve a dead bottom band.
- Use the imported `claudex-loop` and `codex-review` prompts as review checklists only. Do not claim a second-provider inspection unless another authenticated CLI actually ran.
- These packages are imported as prompt guidance. The Blender/FFmpeg pipeline is still the executable renderer; HyperFrames, Impeccable's full command engine, and Claudex's cross-provider CLI runtime are not installed.

## TikTok story and feedback loop

- Match the uploaded Roblox/voxel references at native 30fps; do not use frame interpolation as a substitute for real motion.
- Every automated story must follow `skills/story_gen/SKILL.md`: 105–155 spoken words, exactly 24 distinct visual beats across a target of approximately 67 seconds, a clear rule/hook, midpoint reversal, dilemma, and emotional payoff. Final duration is measured from the rendered narration; QA accepts 64–70 seconds.
- Every storyboard must follow `skills/visual_prompts/SKILL.md`: vertical 9:16 prompts, repeated character identity traits, shot variety, one clear action, and negative prompts.
- Use `skills/optimizer/SKILL.md` only after at least five comparable videos have analytics. Never invent missing TikTok metrics; change one or two creative variables at a time and keep a control.
- The executable pipeline uses Piper `en_US-john-medium` and Faster-Whisper `small.en` locally. No paid voice or image API is required.

- For fresh automated scripts, use the local Ollama `qwen2.5:1.5b` model through `generate_story()`; validate the exact 24-scene/67-second/105–155-word contract and avoid recent GitHub Release titles. The three curated stories are only a logged fallback if local generation fails.

## Executable AI review team

- `agent_team.py` runs four text specialists and the image-capable rendered-contact-sheet inspector concurrently through the configured local Ollama models after rendering.
- The technical reviewer independently runs ffprobe and a full FFmpeg decode, then checks master dimensions, fps, duration, audio, captions, and contact-sheet presence.
- Each reviewer writes an isolated JSON report under `output/<run>/agent_reviews/`; the coordinator writes `release_gate.json`.
- Production publishing is blocked unless every required review completes without critical findings and `OLLAMA_VISION_MODEL` is configured. The text-only reviewers cannot approve actual rendered pixels; only the image-capable reviewer can do that. Do not bypass this gate merely to make the schedule run.
- All five AI review tasks are submitted concurrently; Ollama may queue inference based on available memory. Do not claim a reviewer ran unless its report exists. Do not lower frame rate or bypass the visual release gate.


## Video craft skill adapters (MIT source references)

Use these local skill adapters before changing the visual pipeline:
- skills/short-form-video/SKILL.md: hook, 2–4 second pattern interrupts, story retention, vertical safe zones.
- skills/caption-animation/SKILL.md: genuine Whisper word timestamps, bold readable word captions, phone-safe placement.
- skills/animation-principles/SKILL.md: weight, arcs, anticipation, follow-through, secondary motion and easing.
- skills/color-motion/SKILL.md: consistent color management, contrast and cinematic grade.
- skills/shot-composition/SKILL.md: portrait framing, subject scale, safe areas and shot variety.
- skills/motion-art-direction/SKILL.md: coherent visual language and continuity.
- skills/beat-sync-editing/SKILL.md: edit rhythm and sound accents.
- skills/blender-quality-render/SKILL.md: high-quality source/master profile policy.
- skills/rendered-video-verification/SKILL.md: frame/contact-sheet/MP4 verification loop.

The uploaded motion-skills archive contains verification helpers, not all 56 upstream skill folders. The uploaded ui-skills archive is a catalog/site; its Videos collection references external video skills but does not vendor those skill files. Do not claim those external runtimes are installed.
