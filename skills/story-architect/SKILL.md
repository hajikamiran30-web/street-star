---
name: story-architect
description: Write original high-retention short mystery and fantasy stories with a strong hook, escalation, reveal, and cliffhanger.
---

# Story Architect

## Inputs
Channel premise, target duration, language, audience rating, prior story titles to avoid, and optional theme.

## Method
1. Create a one-sentence impossible mystery.
2. Open with a concrete, visual hook in the first spoken line.
3. Introduce one relatable protagonist, one clear goal, and one central rule.
4. Escalate through 5–9 causal beats; each beat must change what the viewer knows.
5. Deliver a fair twist that reinterprets an earlier detail.
6. End on a memorable reveal or open loop, not a generic "follow for part two".

## Output
Write valid `story.json` with: `title`, `logline`, `language`, `target_seconds`, `characters[]`, `locations[]`, `beats[]`, `narration`, `final_twist`, `caption`, and `content_notes[]`.

## Checks
- Narration is speakable and avoids long, tangled sentences.
- No unsupported factual claims presented as real events.
- Avoid repetitive plots, names, hooks, and endings from recent channel episodes.
- Never promise virality; optimize for clarity, curiosity, and retention.
