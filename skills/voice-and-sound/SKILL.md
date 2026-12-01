---
name: voice-and-sound
description: Produce clear narration, dialogue, ambience, and sound effects using free local tools by default.
---

# Voice and Sound

## Inputs
Approved narration, character dialogue, language, target timing, and mood.

## Method
- Prefer a locally installed, licensed TTS voice such as Piper or espeak-ng; inspect available binaries before selecting.
- Split narration at scene boundaries and preserve exact text for caption alignment.
- Normalize loudness, remove long dead air, and prevent clipping.
- Add subtle ambience and original/appropriately licensed sound effects; keep narration dominant.
- Do not fetch copyrighted music or imitate a living person's voice.

## Output
Narration WAV, optional dialogue/effects stems, mix WAV/AAC, and timing metadata.

## Checks
Correct language/pronunciation, intelligibility, no clipping, and total duration aligned with storyboard.
