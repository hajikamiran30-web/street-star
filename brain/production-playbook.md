# Production Playbook

---
type: workflow
status: active
---

## Orchestration
The Executive Producer owns the run, assigns scoped work, integrates reports, and controls the release gate. Specialists do not publish or edit shared state.

## Pipeline
1. Story Editor: hook, rule, causality, reversal, stakes, payoff, originality.
2. Visual Director: character bible, scene variety, composition, lighting, location progression.
3. Scene Builder: distinct sets, reusable assets, deterministic manifests.
4. Motion Director: articulated movement, camera language, timing, continuity.
5. Audio Producer: narration, sound effects, music rights, mix metadata.
6. Caption Editor: word timing, phone readability, safe zones.
7. Shorts Editor: pacing, pattern interrupts, transitions, beat sync.
8. Visual Inspector: inspect actual contact sheet and actual video frames; never infer motion from one still.
9. Technical QA: ffprobe, full decode, resolution, fps, duration, audio, captions, render profile.
10. Release Gate: fail closed on missing evidence, skipped reviewers, unresolved critical issues, or failed visual inspection.

## Specialist output contract
Each reviewer returns status (pass / needs_work / blocked), evidence paths, critical issues, warnings, strengths, and scene-indexed fixes. Every claim must cite supplied evidence.

## OpenAI team
The optional OpenAI Agents SDK team is a creative and metadata reviewer. It does not replace deterministic media checks or actual image inspection. It runs only when explicitly enabled and a server-side OPENAI_API_KEY is configured. Model selection is explicit via OPENAI_AGENT_MODEL. Calls may incur API charges.

## GBrain and Obsidian
This folder is the Obsidian-compatible source corpus. GBrain may index it for cited retrieval. Do not store API keys, personal data, or private credentials in the vault.
