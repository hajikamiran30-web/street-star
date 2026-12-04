---
name: voxel-video-studio
description: Coordinate the specialist skills that plan, create, animate, edit, quality-check, and optionally queue cinematic voxel-world vertical story videos.
---

# Voxel Video Studio — coordinator skill

Use this skill as the single coordinator for a complete original short-video production. Read the relevant specialist skill before assigning each stage.

## Visual target
- Vertical 9:16 composition, normally 1080x1920.
- Cinematic voxel/block-world 3D scenes with consistent characters and locations.
- Saturated, high-contrast color; warm gold/orange desert light when the story calls for an ancient setting.
- Clear subject silhouettes, expressive poses, foreground/background depth, purposeful camera movement.
- Large, readable yellow subtitles with a thick black outline; keep text inside safe margins.
- Original characters and settings. Do not copy protected characters, logos, or another creator's exact shots.

## Production contract
- Target duration: approximately 67 seconds; exactly 24 distinct visual scenes; final MP4 must measure 64–70 seconds.
- Render native 30fps to match the uploaded Roblox/voxel reference clips; do not interpolate from a lower frame rate.
Every stage writes a structured artifact to the job workspace:
1. `story.json`
2. `storyboard.json`
3. `assets/scene_XX.*`
4. `audio/narration.wav` and optional music/effects
5. `captions.srt`
6. `render/final.mp4`
7. `qa/report.json`

Do not start a downstream stage when its required input is missing or invalid.

## Specialist production skills

For the corresponding stage, load and apply these imported provider-independent production skills in addition to the existing voxel skills:
- `pro-social-short-production`: audience promise, retention structure, vertical-platform contract, accessibility and delivery.
- `pro-character-design-continuity`: character bible, locked/flexible traits, reference pack and cross-shot continuity.
- `pro-storyboard-previsualization`: beat-to-shot board, scene geography, action, camera, audio and continuity plan.
- `pro-cinematic-shot-direction`: motivated framing, lens, camera position, movement and coverage.
- `pro-editing-montage`: pacing, shot selection, transitions, rhythm and editorial continuity.
- `pro-sound-design-foley`: ambience, Foley, sound effects, mix priorities and audio QA.
- `pro-generated-media-qa`: evidence-based visual, motion, audio, caption, provenance and release gates.

Use the existing project-specific voxel skills for implementation details; use the imported skills as the professional direction and review standards. Do not treat skill installation as proof of output quality. A release still requires inspection of the actual rendered video and passing QA.

## Stage order
Story → Storyboard → Visual assets → Animation → Voice/audio → Captions → Edit/render → QA → optional publishing.

Use the skills `story-architect`, `voxel-storyboard`, `voxel-scene-builder`, `motion-director`, `voice-and-sound`, `caption-timing`, `shorts-editor`, `video-qa`, and `buffer-publisher`.

## Free-first constraints
- Local/open-source tools are the default: Blender, FFmpeg, Pillow, espeak-ng/Piper when available.
- Check tool availability and license/usage terms before relying on a model or hosted service.
- Do not silently fall back from 3D animation to static images. Mark the result as a fallback and fail QA when motion is a required acceptance criterion.
- Do not require OpenAI, ElevenLabs, fal.ai, or Cloudinary for the default path.

## Quality gates
- Hook appears in the first 1–2 seconds.
- Story is original, coherent, and ends with a satisfying reveal or cliffhanger.
- Character identity, clothing, scale, and environment remain consistent across scenes.
- Every scene has visible motion or an intentional camera move.
- Captions match narration timing and remain readable on a phone.
- Audio is intelligible; clipping and unintended silence are absent.
- Final file is valid MP4, 9:16, H.264/AAC, and meets the configured duration/size limits.
- QA must report objective checks and visual-review limitations separately.

## Publishing
Publishing is opt-in and only runs after QA passes. Use `buffer-publisher`. Never publish from a test run. A queued post is not a published post.
