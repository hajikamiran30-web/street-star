---
name: shorts-editor
description: Assemble animated scene clips, narration, captions, sound design, and transitions into a polished vertical short.
---

# Shorts Editor

## Inputs
Rendered shot clips, audio mix, captions, edit decision list, and export profile.

## Method
- Assemble shots in story order; preserve approved durations and continuity.
- Use FFmpeg for concat, audio mix, subtitle burn-in, and final encoding.
- Use restrained transitions; cut on action or narration beats.
- Export 9:16 H.264/AAC MP4 with faststart metadata.
- Generate a thumbnail and a contact sheet for QA.

## Output
Final MP4, thumbnail, contact sheet, render log, and machine-readable media metadata.

## Checks
ffprobe confirms codec, dimensions, frame rate, duration, audio stream, and non-zero file size.
