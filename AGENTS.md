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
