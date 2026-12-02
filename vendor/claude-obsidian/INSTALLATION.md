# claude-obsidian skills vendored into street-star

- Upstream: https://github.com/AgriciDaniel/claude-obsidian
- Version: 3.0.1
- License: MIT (see LICENSE)
- Imported: 15 portable skill instruction files and 3 read-only agent definitions.
- The upstream README is preserved in this directory.

## Scope of this integration

The skill prompts and agent definitions are available to repository agents under `skills/` and `agents/obsidian-*.md`. They can guide bounded research, source ingestion, evidence handling, knowledge organization, and deterministic review.

This is a prompt-and-agent import, **not** a complete installation of the upstream Obsidian product. The upstream Python runtime, CLI scripts, reference corpus, vault templates, and Obsidian/Claude plugin adapter are not included. Therefore, commands that require `scripts/claude-obsidian.py`, an initialized Obsidian vault, or the upstream reference files must not be reported as executable in this repository.

The imported wiki skills are not video-generation engines. The video pipeline remains the responsibility of the project's voxel-video skills and Blender/FFmpeg implementation. Use the research and verification skills only where their actual capabilities fit the task.
