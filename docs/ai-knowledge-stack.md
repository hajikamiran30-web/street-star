# Shared AI Knowledge Stack: OpenHuman, GBrain, Obsidian, Find Skills

## Goal

Use the uploaded OpenHuman and GBrain projects as complementary systems, not as if they were interchangeable installable skills. Keep one portable Markdown knowledge base for the Street Star video pipeline. Obsidian is the human-facing vault/editor; GBrain is the indexed, cited retrieval layer over the same notes; repository agents use the existing Obsidian ingest/lint/verifier contracts; Find Skills is the discovery workflow for adding narrowly scoped production skills.

## Roles

- **OpenHuman**: reference architecture for a multi-agent assistant platform. The uploaded source is a full application, not a single skill. Reuse its agent orchestration ideas only after evaluating its runtime, infrastructure, provider credentials, and deployment requirements. Do not copy its entire application into the renderer.
- **GBrain**: shared knowledge index over plain Markdown with keyword/vector retrieval, graph links, and cited answers. It is not yet a running service in this repository. The uploaded project documents a self-hosted Bun 1.4.4+ setup and local PGLite mode; the GBrain Codex plugin also requires its CLI and initialized brain.
- **Obsidian**: canonical editable Markdown vault. Obsidian remains usable without a server; wikilinks, frontmatter, and Markdown pages are the durable source of truth.
- **Find Skills**: discovery procedure only. The uploaded SKILL.md describes the skills CLI, source/reputation/download/security checks, and explicit installation. It is not itself a catalogue of video-generation skills and does not install packages merely by being present.

## Combined workflow

1. **Capture** production decisions, character sheets, style references, shot rules, prompt experiments, and QA findings as Markdown in the Obsidian vault.
2. **Index** the same Markdown corpus with GBrain when its CLI/runtime is installed and configured. Retrieval must return source citations; a missing note must be reported as a gap, not invented.
3. **Plan** each video from the vault: story brief -> character bible -> storyboard -> scene manifest -> motion/audio/caption plan.
4. **Produce** with the existing Street Star renderer. OpenHuman-style orchestration may coordinate specialist tasks, but it does not replace the renderer or guarantee access to premium video models.
5. **Review** with the existing obsidian-wiki-lint, obsidian-verifier, and obsidian-wiki-ingest agent contracts where applicable, plus the video-specific release gate. Ingest workers remain read-only; the parent owns any vault write.
6. **Learn** by saving verified QA findings and accepted creative decisions back into Markdown, then re-indexing with GBrain.
7. **Publish** only after actual visual inspection and every required release gate passes. Dry-run remains the default; Buffer publishing stays disabled until explicitly enabled.

## Current repository facts

- agents/obsidian-verifier.md, agents/obsidian-wiki-ingest.md, and agents/obsidian-wiki-lint.md already exist on this branch.
- agents/manifest.json already declares the imported claude-obsidian prompt/agent definitions and explicitly notes that the separate Obsidian vault CLI/runtime and reference corpus are not installed by that prompt-only import.
- The same manifest records HyperFrames as prompt-only; its Node renderer/runtime is not installed.
- GBrain and OpenHuman have not been installed as running services by this documentation change.
- The current video release gate must not be weakened to compensate for missing agents, missing visual evidence, or unavailable models.

## Runtime setup constraints

- GBrain upstream documents self-hosting on macOS/Linux with Bun 1.4.4+. Its documented setup is: bun install -g github:garrytan/gbrain#stable, followed by gbrain setup codex (or gbrain init --pglite --no-embedding for a keyless local brain). Confirm the exact upstream version and platform before executing setup. Do not install the unrelated npm package named gbrain.
- A GBrain MCP server must be configured in a client that supports MCP stdio/HTTP and must point to the intended brain. This repository's GitHub Actions runner does not automatically inherit a developer's local MCP process or Obsidian vault.
- Obsidian's vault is a local folder. Until a real vault path or sync mechanism is configured, repository Markdown is only a portable vault-compatible corpus, not proof that the user's Obsidian app is connected.
- OpenHuman is a separate full-stack application with provider and deployment configuration. Treat it as an optional orchestration service, not a dependency of the free video pipeline. Never copy secrets from .env files into Git.
- Use Find Skills to discover candidate skills, inspect their source, license, popularity, and permissions, then install only the relevant narrow skill. Do not trust a package solely because it appears in search results.

## Safety and quality rules

- No secret values in Markdown, Git, prompts, or logs.
- No automatic remote ingestion or publishing without explicit approval.
- Preserve source locators and distinguish observed evidence from inference.
- Never mark a skipped reviewer as passed.
- Never claim pixel-level visual inspection unless the rendered frames were actually inspected.
- Never call a preview render production quality.

## Three-brain execution model

The rendered-video review now launches three separate lanes in one worker pool:

1. **Brain 1 — local creative brain (Ollama):** four focused text reviewers run concurrently using the local model and retrieve applicable notes from `brain/`.
2. **Brain 2 — strategic review brain (OpenAI Agents SDK, optional):** five specialist agents and an executive producer run as an independent provider team. When enabled, this team is submitted at the same time as the Ollama reviewers; API calls may incur charges.
3. **Brain 3 — independent quality brain:** the image-capable reviewer inspects the actual contact sheet and keyframes while the other lanes run. Technical ffprobe/FFmpeg checks and the deterministic guardian then validate the artifacts and reports. This lane cannot waive a failed review.

The coordinator records per-brain statuses in `agent_reviews/release_gate.json`. A disabled, skipped, blocked, or needs-work reviewer remains visible and blocks automatic release. Parallel review does not lower render quality or change the fail-closed publishing policy.

### ChatGPT access boundary

When the GitHub project is available in this conversation, ChatGPT can read and use the repository's `brain/` Markdown notes as project context. This is not the same as installing a persistent GBrain MCP server or the Obsidian app inside ChatGPT. GBrain remains a separate local index until its CLI/MCP runtime is installed and connected; Obsidian remains the human-facing vault application. The repository notes are the portable shared source of truth.
