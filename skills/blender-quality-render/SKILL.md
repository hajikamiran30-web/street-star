---
name: blender-quality-render
description: Render a high-detail native-30fps voxel source and verify the actual encoded master.
---
# Blender quality render adapter
- Production source profile: 900x1600 pixels, Eevee 48 samples, native 30fps.
- Final social master: 1080x1920, H.264, CRF16, slow preset; preserve aspect ratio and use Lanczos only for the 900-to-1080 finishing scale.
- The 540x960 / 8-sample profile is a CI preview only and must never be treated as a release-quality production render.
- Record the selected profile in quality_profile.json; do not infer source quality from final dimensions alone.
- Verify the encoded file with scripts/probe-mp4.sh, full FFmpeg decode and contact-sheet inspection.
- If the high-quality production render cannot finish within the free runner budget, report the limitation; do not silently downgrade.
