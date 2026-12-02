# Piper local narration

The free pipeline uses Piper TTS with the `en_US-john-medium` US English voice, followed by a small pitch-preserving slowdown (`atempo=0.95`). It is fully local in GitHub Actions and requires no paid speech API.

- Piper CLI: `python -m piper`
- Voice: `en_US-john-medium`
- Model card: [official voice model card](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/john/medium/MODEL_CARD)
- Piper CLI docs: [official usage](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/CLI.md)

The voice model's training recordings are public-domain LibriVox recordings. The Piper engine and each voice model have separate licenses; retain the voice model card and check it again if the model version changes. The workflow downloads the voice at run time rather than committing a 63 MB model file into Git.
