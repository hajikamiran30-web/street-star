# Street Star — two-system TikTok quality experiment

Date opened: 2026-12-04

## Locked delivery contract
- Approximately 67 seconds, exactly 24 distinct visual scenes, 9:16 portrait.
- Native 30fps Blender animation to match the uploaded Roblox/voxel references; production source 900x1600 at 48 Eevee samples; final H.264 1080x1920, CRF16 / slow.
- 105–155 spoken words; actual encoded duration must be 64–70 seconds.
- Exactly one frame-aligned sample per scene in a 24-frame 4×6 contact sheet, plus hook/middle/ending keyframes, ffprobe and full MP4 decode are mandatory.
- Short narration beats receive a moving visual hold; the character and camera continue animating rather than freezing a still frame.

## Systems
- **A — baseline:** existing Blender voxel renderer and six-pattern camera setup on feature/fluid-character-animation / PR #6.
- **B — challenger:** action-led camera framing selected from the narration on this experiment branch. System B changes camera grammar only; geometry, animation, story, audio, captions, seed, fps, render profile and export settings remain shared.

## Fair-test protocol
1. Freeze one story JSON and storyboard before comparison.
2. Use identical narration audio, word timestamps, music/effects, captions, random seed, Blender version, machine, source resolution, Eevee samples, fps, and FFmpeg export settings.
3. Render in dry-run mode; publishing and Buffer queueing remain disabled.
4. Verify each MP4 with ffprobe and a full decode; inspect actual rendered frames and contact sheets.
5. Have reviewers score anonymously where practical, without telling them which system produced each file.

## Scorecard (1–5)
- Visual quality and composition: 25%
- Character animation and motion clarity: 20%
- Storytelling and emotional readability: 20%
- Camera variety and continuity: 15%
- Captions and phone readability: 10%
- Sound and edit rhythm: 10%

Record render time and technical QA separately; speed never compensates for a critical quality failure.

## Hard gates
- Real animated 3D geometry; no static fallback.
- 9:16 H.264 MP4, 1080x1920 master, native 30fps, audio present, duration 64–70 seconds, full decode passes.
- Exactly 24 storyboard scenes and 24-shot contact sheet.
- Word-timed captions are legible and synchronized.
- Required AI/visual reviewers and deterministic QA complete with no critical findings.
- Actual MP4 and contact sheets are inspected before calling a winner.
- No publishing, queueing, merging, deployment, or paid infrastructure as part of this experiment.

## Decision rule
System B wins only if it passes every hard gate and has a higher weighted human score than A. If the score difference is under 0.3/5, treat the result as inconclusive and run a second paired story. Keep A as the fallback until B wins two comparable tests.