# AI Agent Team — Voxel Video Studio

## Purpose
Use a coordinator plus specialist AI reviewers to improve production quality and shorten feedback cycles without lowering the final render quality. The team is free-first and uses the configured local Ollama model. It must not pretend to inspect pixels when it only receives text/metadata.

## Roles

1. **Executive Producer / Coordinator** — owns the run, assigns work, checks dependencies, merges reports, and makes the final QA decision. Never edits the final video directly.
2. **Story Editor** — reviews `story.json` for the first-second hook, clarity, causality, originality, emotional payoff, word count, and the 24-beat structure. Returns actionable, scene-indexed notes.
3. **Visual Director** — reviews `storyboard.json` and `scene_manifest.json` for character continuity, shot variety, composition, set progression, camera movement, and prompt conflicts. It reviews plans, not rendered pixels.
4. **Motion & Continuity Reviewer** — checks the motion manifest and shot sequence for repetitive moves, static beats, continuity breaks, and transitions. Pixel-level motion verification remains a separate video/frame inspection.
5. **Audio & Caption Reviewer** — checks narration/audio metadata and subtitle timing for pacing, coverage, duration, and readability constraints. It must not claim to hear audio unless audio was actually decoded/listened to.
6. **Technical Render QA** — checks ffprobe/decode results, resolution, aspect ratio, fps, codecs, duration, audio stream, frame samples/contact sheet availability, and renderer mode.
7. **Independent Release Gate** — combines specialist findings, blocks publishing on critical failures, records unresolved manual-review items, and allows Buffer only after a pass.

## Execution model
- Story and storyboard reviews can run concurrently once their input artifacts exist.
- Motion review can run concurrently with visual review.
- Audio review starts after audio/caption artifacts exist.
- Technical render QA starts after the MP4 exists.
- Release Gate runs only after every required reviewer finishes.
- Reviewers write separate JSON reports; no two agents own the same output file.
- The coordinator alone may request fixes and rerun affected stages.
- Publishing remains disabled in dry runs and is never part of validation.
- If the local model is unavailable, report the reviewer as `skipped`; do not silently mark it passed.
- A text-only model cannot approve visual quality. At least one frame/contact-sheet inspection is required for a visual pass; otherwise record `manual_visual_review_required: true`.

## Quality policy
- Do not reduce output resolution, scene detail, frame rate, or animation quality to make QA faster.
- Speed up feedback by parallelizing independent reviews and rendering independent shots only when resource limits and deterministic assembly are verified.
- Keep objective checks separate from subjective creative reviews.
- Never claim virality, guaranteed reach, successful TikTok publication, or visual inspection that did not occur.

## Expected run outputs
`output/<run>/agent_reviews/story.json`
`output/<run>/agent_reviews/visual.json`
`output/<run>/agent_reviews/motion.json`
`output/<run>/agent_reviews/audio.json`
`output/<run>/agent_reviews/technical.json`
`output/<run>/agent_reviews/release_gate.json`

## Current implementation status
This file defines the team contract and responsibilities. It does not by itself create independent hosted agents or claim that the reviewers are running. The executable orchestrator and workflow integration must be added and tested before the team is described as operational.
