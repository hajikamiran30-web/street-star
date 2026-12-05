---
name: system-b-cinematic-director
description: Direct action-led, varied cinematic camera coverage for the Street Star System B challenger.
license: MIT
---

# System B — Cinematic Director

## Purpose
System B is the challenger to the existing System A camera grammar. It keeps the same story, voxel assets, narration, frame rate, render profile, captions, and QA gates so the comparison isolates creative direction rather than changing every variable.

## Direction rules
- Select framing from the actual story beat: intimate close-up for whispers/reflections, wide reveal for new spaces, low angle for power, tracking for pursuit/action, and isolation framing for loss or disappearance.
- Every shot must have a motivated subject and camera move. Avoid repeating a generic dolly for every beat.
- Use deterministic scene-index variation so repeated A/B renders remain reproducible.
- Preserve portrait-safe framing and keep faces clear of caption overlays.
- Keep camera movement smooth and restrained; do not add motion solely to create activity.
- Use foreground/midground/background separation when the scene supports it.
- Never substitute static images for animated 3D.

## Comparison discipline
- Run A and B on the exact same story JSON, storyboard, seed, voice track, captions, output profile, and machine.
- Do not change the story, assets, lighting, or render quality profile between paired runs.
- Compare actual encoded videos, not prompts or screenshots alone.
- Record render time, dropped/invalid frames, technical QA, reviewer findings, and manual visual ratings.
- A System B result is not a win unless it passes every critical technical and visual gate.