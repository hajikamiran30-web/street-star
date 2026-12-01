---
name: voxel-scene-builder
description: Build consistent, original block-world 3D scene assets with a free local Blender-first workflow.
---

# Voxel Scene Builder

## Inputs
Storyboard, character bible, environment bible, and render profile.

## Preferred implementation
Use Blender in background mode with Python scripts and real mesh geometry. Build reusable block-based characters from cubes/beveled cubes, simple rig controls, modular props, and reusable environment kits. Use a deterministic seed for procedural variation.

## Scene requirements
- Maintain character proportions, clothing colors, face details, and scale across shots.
- Use real 3D geometry, materials, lights, camera, and depth; do not describe a flat Pillow illustration as a 3D scene.
- Build layered environments with recognizable landmarks and readable silhouettes.
- Use physically coherent lighting and shadows; keep the subject separated from the background.
- Save source `.blend` and preview renders for reproducibility.

## Fallback
If Blender is unavailable, create a clearly labelled 2.5D/static fallback only when the caller permits it. The QA report must identify the fallback and must not pass a requirement for animated 3D.

## Output
Per-scene Blender source or asset package, preview image, and a manifest of asset IDs and dimensions.
