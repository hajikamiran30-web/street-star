# Additional agent skill packages

This repository vendors prompt instructions from three additional uploaded packages.

| Package | Imported skills | Version / license | Intended use here |
|---|---|---|---|
| HyperFrames | captions-overlay, changelog-video, cut-the-curve, motion-doctrine, oversized-cursor, seam-craft | 0.10.10 / Apache-2.0 | Motion continuity, caption overlays, cut/transition design, visual editing guidance |
| Claudex Loop | claudex-loop, claudex-route, codex-build, codex-review | 2.1.0 / MIT | Bounded planning, routing, implementation review and independent inspection guidance |
| Impeccable | impeccable | 4.13.0 / Apache-2.0 | Visual polish, typography, animation, critique and design review |

Original package READMEs and licenses are retained in each package folder.

## Runtime boundary

The imported SKILL.md files are available as agent instructions. This does not install HyperFrames' Node renderer, browser/runtime, or project scaffolds; it does not install both Claude and Codex CLIs needed for the full Claudex Loop; and it does not install Impeccable's complete command engine, scripts, or every reference. Do not claim those external runtimes are executable until their prerequisites are installed and validated.

For the current TikTok workflow:
- Use HyperFrames motion and caption doctrines as design constraints, not as proof that the HyperFrames renderer is running.
- Use Impeccable's selected references for visual review and polish guidance.
- Use Claudex Loop as a review protocol only; no second model/CLI handoff is available in this repository's GitHub Actions pipeline.
- The Blender/FFmpeg pipeline remains the actual renderer and publisher.

| User-provided YouTube agent pack | story_gen, visual_prompts, optimizer | User upload / license not specified | 24-beat story writing, consistent visual prompts, evidence-based TikTok optimization |

The user-provided YouTube pack is installed under `skills/story_gen/`, `skills/visual_prompts/`, and `skills/optimizer/`. Its story contract drives the current 300–350 word, 24-beat format. The analytics optimizer is only used after five comparable videos have real metrics.
