# Agent Village — Team Map and Release Authority

## Purpose
The Agent Village describes who owns each production and review responsibility. Role cards are architecture, not proof that a role ran. A role is active only when its report exists for the current run.

## Local production review
The local Ollama review crew runs five AI reviewers concurrently after the rendered MP4 exists:
1. Story Editor — hook, logic, reversals, originality, emotional ending.
2. Visual Director — storyboard continuity, framing, environments, and shot variety. This is plan review, not pixel review.
3. Motion Reviewer — action, camera movement, transitions, and shot repetition.
4. Audio and Caption Reviewer — timing metadata and subtitle coverage/readability. It does not listen to audio.
5. Rendered Visual Inspector — actual image-capable inspection of the contact sheet and keyframes. This is the only automated visual reviewer allowed to claim pixel inspection.

Deterministic Technical Render QA separately probes the MP4 streams, resolution, fps, duration, audio, captions, full decode, and evidence files. It is not counted as an AI agent.

## Optional OpenAI review team
When OPENAI_AGENT_TEAM=1, the OpenAI Agents SDK adds five text specialists and an Executive Producer. A separate Independent Quality Auditor receives raw text/JSON evidence and the specialist reports in a second model call. It can challenge claims but cannot inspect pixels, listen to audio, or override local technical and visual checks.

OpenAI roles are disabled by default. They require a repository secret OPENAI_API_KEY, repository variable OPENAI_AGENT_MODEL, and may incur API charges. OPENAI_AUDITOR_MODEL can select a different model for the second opinion; otherwise it uses the configured agent model.

## Second brain retrieval
The canonical knowledge corpus is this Obsidian-compatible brain/ folder. Local Ollama reviewers retrieve relevant notes from brain/ and the vendored skills/generative-media-* prompts before reviewing. When GBrain is installed, its CLI is preferred; otherwise a deterministic lexical Markdown search is used. The optional OpenAI reviewers use the same GBrain-first / Markdown-fallback strategy.

GBrain is an optional local index, not a cloud service. The setup script must be run on the machine that should own the PGLite database. Obsidian opens brain/ directly as a vault.

## Independent release authority
independent_auditor.py is an always-on deterministic guardian. It independently checks every required report status, critical-issue arrays, actual visual evidence files and pixel-inspection flag, all technical QA booleans, and the final MP4 file. It cannot grant an exception or turn a failed report into a pass.

scripts/independent_code_audit.py runs in a separate GitHub Actions job. It checks the PR diff for obvious credential material and sensitive files, confirms free-first OpenAI configuration, and verifies that the validation workflow stays dry-run and non-publishing. It is a bounded policy scan, not a penetration test.

## Release rule
The release gate is fail-closed. Missing evidence, skipped reviewers, needs_work, critical findings, failed technical checks, absent visual proof, or a failed independent audit blocks publication. No dashboard card or AI opinion can bypass this rule.


## KI-Town dashboard
The read-only mobile dashboard at `dashboard/index.html` visualizes the production stations as an isometric town. GitHub Actions run and job-step metadata are the only live status source. A house card is a configured role, not proof of execution; internal agent completion requires an actual job/report artifact. User feedback typed into the dashboard is stored only in local browser storage until the user deliberately opens a prefilled GitHub issue. Suggestions must be reviewed before changing production skills or release rules.
