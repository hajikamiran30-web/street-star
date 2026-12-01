---
name: voxel-storyboard
description: Convert an approved short story into a production-ready shot list for consistent cinematic voxel scenes.
---

# Voxel Storyboard

## Inputs
Validated `story.json`, visual style bible, target aspect ratio, and scene budget.

## Method
- Split the story into 6–10 shots based on meaningful visual beats, not arbitrary equal text chunks.
- Specify shot duration, location, time of day, subject, action, emotion, camera framing, camera movement, lighting, palette, and continuity anchors.
- Reuse stable character IDs and exact appearance descriptions across shots.
- Include foreground, midground, and background layers for depth.
- Reserve caption-safe space and avoid placing key faces behind text.
- Define transitions and match cuts where useful.

## Output
Write `storyboard.json` with `scene_id`, `duration_seconds`, `narration_segment`, `character_ids[]`, `environment_id`, `action`, `camera`, `lighting`, `palette`, `continuity_notes`, and `caption_safe_area`.

## Checks
Durations sum to target within tolerance; every narration segment maps to one scene; all IDs resolve; no contradictory character descriptions.
