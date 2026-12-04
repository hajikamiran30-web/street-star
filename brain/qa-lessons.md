# QA Lessons

---
type: qa-knowledge
status: active
---

## Verified observations

### 2026-12-03 preview
- GitHub Actions run: 47228135367.
- Preview artifact: 15790179763.
- Technical report passed: 1080x1920 output, 24 fps, audio, captions, 47.8 seconds, and full decode.
- Release gate remained blocked: visual director reported story contradiction; several local Ollama reviewers timed out or were skipped; actual image inspection did not pass.
- Contact sheet showed repetitive desert/pyramid environments and repeated-looking character framing.
- The artifact was a preview profile, not a production master.

## Required response
- Keep the release gate fail-closed.
- Improve set progression and shot variety with story-grounded scene design.
- Resolve story contradictions before rendering.
- Treat skipped reviewers as missing evidence, never as approval.
- Re-run and inspect a fresh artifact after changes.
