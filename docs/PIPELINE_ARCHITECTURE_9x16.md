# Street Star 9:16 Story Pipeline Contract

This document defines the target artifact contract for deterministic short-form voxel story renders.

## Output profile
- Portrait 9:16 master: 1080x1920, native 30 fps (60 fps only when explicitly selected and validated).
- Story duration: normally 60-120 seconds; the current System A experiment keeps its separately documented 64-70 second gate until revised.
- Stylized low-poly/voxel 3D, readable facial expressions, crisp silhouettes, motivated camera movement, warm/cool lighting contrast, restrained bloom/glow and story-motivated particles.
- Edit rhythm: generally 2-4 seconds per beat, alternating wide, medium, close-up and moving camera shots.
- Captions: large high-contrast word/phrase timing with outline, placed inside a tested mobile-safe lower area.

## Artifact boundaries
- `story.json`: script, scene/beat timestamps, camera directions, lighting, caption text and timing.
- `audio/`: narration, music and sound effects, with a manifest describing source, duration and mix levels.
- `renders/`: independently rendered scene clips and per-scene metadata.
- `output/final_video.mp4`: final assembled master with burned-in captions and mixed audio.

Legacy paths may remain during migration, but the final validation report must identify the exact source and destination paths. Do not silently treat a preview render as a production master.

## Required stage gates
After each stage, a deterministic validation script must verify required files, non-zero sizes, decodable media, expected dimensions/FPS, expected duration, and audio/video timeline alignment. The final gate must additionally inspect sampled frames for visible captions, inspect the contact sheet and keyframes, decode the complete MP4, and verify audio presence and synchronization. Missing evidence or failed checks block release.

## Safety
All validation renders must use DRY_RUN=1 and ENABLE_PUBLISH=0. No publishing, deployment, merge, paid API, or production infrastructure action is authorized by this document.
