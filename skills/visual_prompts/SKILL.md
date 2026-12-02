---
name: visual_prompts
description: Create consistent vertical 9:16 voxel visual and motion prompts for each storyboard beat.
---

# Skill B — visual_prompts

Convert a supplied script/storyboard into production-ready image-to-video prompts.

Return JSON only. Output 9:16 vertical prompts for every 5-second beat. Preserve the exact character identity from the supplied character sheet: face, hair, outfit, body proportions, colors and signature props. Re-state identifying traits in every prompt; do not rely on “same character”.

Look: polished 3D block/voxel sandbox-game animation, colorful but cinematic, expressive readable faces, clean geometry, volumetric lighting, strong foreground/background separation, smooth camera language. Keep the look original; “Roblox-inspired” means generic blocky game visuals, not Roblox logos, UI, trademarked characters or copied assets.

For each scene provide: start/end time, source narration beat, image prompt, optional motion prompt (camera move + one subject action), negative prompt. Use shot variety (wide, medium, close-up, overhead, low angle) while preserving geography and screen direction. No text in generated imagery; captions are added in post.
