# Production Decisions

---
type: decision-log
status: active
---

## Accepted constraints
- Free/local pipeline remains the default.
- OpenAI specialist team is optional and explicitly enabled; never assume API credentials exist.
- Preview profile is CI-only; production profile remains the release target.
- Publishing requires all required reviews and actual visual inspection.
- No automatic Buffer publication during development or tests.

## Decision entry template
### YYYY-MM-DD — Short title
- Decision:
- Reason:
- Evidence:
- Revisit when:
