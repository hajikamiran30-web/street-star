---
name: caption-timing
description: Create word- or phrase-synchronized mobile-first subtitles for vertical short videos.
---

# Caption Timing

## Inputs
Final narration audio, exact transcript, scene timing, and caption style.

## Style
Bold yellow text, heavy black outline, high contrast, centered in a lower-middle safe region. Use a maximum of 1–2 short lines and avoid TikTok interface overlays.

## Method
- Prefer forced alignment when a free local aligner is installed; otherwise use measured phrase-level timings.
- Break captions at natural speech pauses and semantic phrases.
- Keep each caption long enough to read; avoid flashing full paragraphs.
- Ensure subtitle timestamps are monotonic, non-overlapping, and within media duration.

## Output
UTF-8 SRT or ASS subtitle file and a timing validation report.

## Checks
Every spoken phrase is represented; no subtitle appears before speech or after the clip; text fits safe margins.
