---
name: rendered-video-verification
description: Inspect actual rendered frames and encoded MP4 output before release.
---
# Rendered video verification adapter
- Extract hook, middle and ending frames from the final MP4 and inspect them alongside the 24-shot contact sheet.
- Check character identity, limb alignment, clipping, composition, lighting continuity, scene variety, subtitle safe areas and visual defects.
- Probe actual resolution, codec, native 30fps frame rate and duration from the encoded file; then decode the entire MP4.
- The AI vision reviewer must receive actual rendered images and report evidence files; text-only reviews cannot pass pixel QA.
- Any missing image, skipped reviewer, unresolved critical issue or needs_work result blocks automatic publication.
