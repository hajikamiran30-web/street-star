---
name: caption-animation
description: Build accurate word-timed, high-contrast karaoke captions from Whisper timestamps.
source: https://github.com/iart-ai/tiktok-video-skills
license: MIT
---
# Caption animation adapter
- Use real Whisper word-level timestamps; never divide a sentence evenly to fake timing.
- Keep captions to 1–4 words per reveal where practical, with bold high-contrast text and a strong black outline.
- Highlight the active word in yellow while keeping other words legible.
- Place captions in the center-lower band but above the bottom platform UI; test on a phone-sized preview.
- Ship burned-in captions and retain the SRT sidecar for inspection/accessibility.
