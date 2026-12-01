---
name: video-qa
description: Independently verify story, visual consistency, animation, captions, sound, and technical integrity before publishing.
---

# Video QA

## Inputs
Story, storyboard, assets, final MP4, render metadata, and configured acceptance thresholds.

## Required checks
- Story: hook, causal progression, reveal, originality checks.
- Visual: aspect ratio, character/environment continuity, exposure, safe areas, missing/broken assets.
- Motion: inspect frame samples or video; confirm intended camera/character movement rather than relying on metadata alone.
- Captions: parse SRT/ASS, check monotonic timestamps, bounds, overflow, and transcript coverage.
- Audio: stream presence, peak/clipping estimate, silence gaps, narration intelligibility.
- Technical: ffprobe validation, duration, dimensions, codecs, file size, decode test.

## Output
`qa/report.json` with pass/fail per check, evidence, warnings, and manual-review gaps.

## Decision
Publishing is blocked on any critical failure. Static imagery cannot pass a requirement for animated 3D. A machine-only check must not claim to verify visual quality it did not inspect.
