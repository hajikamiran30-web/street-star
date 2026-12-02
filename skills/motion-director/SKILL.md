---
name: motion-director
description: Animate voxel characters and direct cinematic camera movement across storyboard shots.
---

# Motion Director

## Inputs
Blender scene assets, storyboard, and character rig map.

## Method
- Animate purposeful actions: walking, turning, pointing, running, reacting, interacting with props.
- Add camera dolly, pan, tilt, orbit, or restrained handheld movement only when it supports the beat.
- Use easing and readable anticipation/follow-through; avoid random motion.
- Keep screen direction and eyelines continuous across cuts.
- Animate light/fog/particles sparingly to support atmosphere.
- Render at a stable frame rate and use consistent motion blur only if it improves clarity.

## Output
Per-shot animation timeline, rendered shot clips, and a timing manifest.

## Checks
Each shot intended as animated has measurable object or camera transform changes across frames. No accidental camera clipping, character foot sliding, or abrupt unmotivated jumps.
