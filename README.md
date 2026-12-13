# In This Town — Free Voxel Video Agent Studio

Automated English-language Egyptian mythology/mystery short videos for the TikTok channel “In This Town...”.

## Production pipeline

The free-first GitHub Actions worker now uses one unified, action-led Blender renderer for real voxel/block-world 3D scenes. It combines the 24-shot cinematic camera library with beat-aware framing and renders isolated scenes in parallel (up to four Blender workers, one thread each):
1. Ollama attempts an original 24-scene, 67-second mystery; three curated 12-beat fallback stories are deterministically expanded into 24 distinct visual beats without repeating narration if the small local model returns invalid output.
2. Scene planning creates exactly 24 distinct visual beats across approximately 67 seconds, with consistent character descriptions and varied camera/set prompts.
3. Blender builds actual block-world 3D geometry and articulated character rigs at native 30 fps. Pull-request preview uses 540×960 / 8 Eevee samples; scheduled production uses 900×1600 / 48 samples before finishing to a 1080×1920 vertical master.
4. Piper creates local neural narration; Faster-Whisper aligns each spoken word for timed yellow captions with a heavy black outline.
5. Technical QA checks duration, streams, resolution, frame rate, captions, and full-file decoding. Four text specialists and an image-capable reviewer inspect the render concurrently; the release gate blocks publishing unless all required reviews pass.
6. Only after the release gate passes is the video uploaded as a GitHub Release asset and queued to Buffer. Queueing is not proof of TikTok publication.

The 3D render is local and does not require OpenAI, fal.ai, ElevenLabs, or Cloudinary. Blender, FFmpeg, and espeak-ng are open-source tools. GitHub-hosted Actions usage may still be subject to GitHub account limits.

## Agent Village dashboard

The mobile-friendly dashboard visualizes the production crew, second brain, and independent release guardians. It reads public GitHub Actions run metadata and does not expose API keys:
- Source: `dashboard/index.html`
- The Pages workflow deploys it to the repository's GitHub Pages site after changes reach `main`.
- Dashboard status reflects real workflow runs; role cards describe configured architecture and do not pretend an agent is currently running.

## Agent skills

The repository contains a coordinator and specialist skill instructions in `skills/`:
- `voxel-video-studio` coordinates production.
- `story-architect` writes the story.
- `voxel-storyboard` plans shots and continuity.
- `voxel-scene-builder` specifies and builds voxel assets.
- `motion-director` directs camera and character motion.
- `voice-and-sound` handles local narration and sound.
- `caption-timing` creates readable synchronized captions.
- `shorts-editor` assembles the final vertical MP4.
- `video-qa` checks media and story requirements.
- `buffer-publisher` handles the optional publishing handoff.

The executable Blender renderer is `voxel_render.py`; it creates actual 3D geometry and animated scene clips. The production integration is in `free_pipeline.py`.

## Uploaded visual references

The four uploaded MP4 references were inspected and documented in [`references/reference-video-style-analysis.md`](references/reference-video-style-analysis.md). The first three define the Roblox / voxel 3D channel style; the fourth is a separate illustrated rural-story style and must not be mixed into the Roblox visual identity.

## Video quality profiles

- Scheduled production: Blender Eevee at 900×1600 source resolution, 48 samples, native 30fps; final H.264 master 1080×1920 at CRF16 / slow preset.
- Pull-request validation: 540×960 / 8 samples for a quick smoke test only. A preview is not a production deliverable.
- The release gate checks the encoded MP4, full decode, a 24-shot contact sheet, and hook/middle/ending keyframes. The actual high-quality production render still needs a fresh visual inspection.

## Requirements and local development

Python 3.12+, Blender (Eevee Next), FFmpeg, espeak-ng, and DejaVu fonts.

Run a local test without publishing:
```bash
DRY_RUN=1 REQUIRE_3D=1 python free_pipeline.py
```

Publishing is disabled by default. The scheduled production workflow explicitly opts in with `ENABLE_PUBLISH=1` after the render and AI release gate pass.

The `REQUIRE_3D=1` setting prevents a silent fallback to static images. If Blender is unavailable, the job fails instead of falsely claiming to have rendered 3D animation.

Run contract tests:
```bash
python -m unittest discover -s tests -v
python -m compileall -q .
```


## Reproducible German 9:16 story pipeline

Detailed stage contract and troubleshooting: [docs/GERMAN_STORY_PIPELINE.md](docs/GERMAN_STORY_PIPELINE.md).

A separate, story-driven pipeline is available without changing the existing System A workflow:

- `story.json`: editable German script (160–240 words), scene durations, camera angles, lighting presets, visual elements and SFX cues.
- `audio_pipeline.py`: local Piper/espeak-ng narration by default, measured per-scene WAV duration, Faster-Whisper word timestamps, original generated ambient music and scene SFX. Optional OpenAI/ElevenLabs adapters are disabled unless explicitly selected with `TTS_PROVIDER`; credentials are read only from environment variables.
- `scene_renderer.py`: headless Blender renders actual animated voxel geometry and moving cameras at 1080×1920 / 30fps. It fails if Blender is missing; there is no static-frame fallback.
- `assemble_video.py`: FFmpeg concatenation, three-word karaoke captions with gold active-word highlighting, voice/music side-chain ducking, SFX mix, ffprobe and full-decode checks.
- `build_video.py`: runs the stages in order and writes the QA report.

Install Blender, FFmpeg, espeak-ng and the Python requirements, then run:

```bash
python -m pip install -r requirements.txt
python build_video.py --story story.json
```

The default run writes measured scene timing back to `story.json`, stores voice/music/SFX and word timestamps under `output/story_run/audio/` and `output/story_run/subtitles.json`, renders clips under `output/story_run/renders/`, writes `output/story_run/qa/report.json`, and creates `output/final_video.mp4`. No publish, deploy, paid API, or external upload is part of this pipeline. A full GitHub Actions smoke render can be requested with a commit message containing `[story-pipeline-render]`; it runs dry and uploads the result as an artifact.

## Publishing and secrets

Publishing is performed only after video generation succeeds. The worker uses GitHub Release assets as public video URLs and Buffer to queue the video. Required GitHub Actions secrets:
- `BUFFER_API_KEY`
- `BUFFER_ORGANIZATION_ID` (when needed)
- `BUFFER_TIKTOK_CHANNEL_ID` (when needed)

Never commit secrets or paste API keys into chat. A successful Buffer response means the post was queued, not that TikTok has published it. Verify the scheduled post in Buffer.

## Schedule

Automatic scheduling is disabled while render quality is being validated. The production workflow is manual-only (`workflow_dispatch`) and runs with `DRY_RUN=1` and `ENABLE_PUBLISH=0`; it cannot contact Buffer or publish. Re-enable scheduling or publishing only after explicit approval and a successful visual quality review.

## Current implementation status

- Specialist agent skill contracts and coordinator manifest: present.
- Blender-based 3D scene renderer: present.
- Free pipeline integration with a strict 3D requirement in GitHub Actions: present.
- A previous 3D sample rendered but was visually repetitive and did not pass the visual review.
- The December 5 preview run reached 11 of 24 scenes before the 120-minute job timeout: CPU-only hosted rendering and serial scene processing were the bottleneck. The unified renderer now parallelizes scene jobs and prevents newer pushes from cancelling an active render; a fresh full render is still required to validate the improvement.
- No new final MP4 or TikTok publication is currently verified.
- Buffer/TikTok publication: separate from rendering and must be verified in Buffer.

## Imported knowledge-management skills

The project also includes 15 MIT-licensed portable skill prompts and three read-only agent definitions from [claude-obsidian v3.0.1](vendor/claude-obsidian/README.md). They support bounded research, evidence handling, knowledge capture, and review. This is a prompt-only import; the upstream Obsidian CLI/runtime is not installed and is not required by the TikTok video pipeline. See [the installation note](vendor/claude-obsidian/INSTALLATION.md).

## Additional imported skills

The project also vendors video-motion and editing guidance from [HyperFrames](vendor/hyperframes/README.md), design-review guidance from [Impeccable](vendor/impeccable/README.md), and planning/review guidance from [Claudex Loop](vendor/claudex-loop/README.md). Their skill prompts are under `skills/hyperframes-*`, `skills/impeccable/`, and `skills/claudex-*`. Original licenses are retained. The imports are prompt-level only; external renderers and cross-provider CLI runtimes are not installed. See [the package scope note](vendor/ADDITIONAL_SKILL_PACKAGES.md).

## Story format

The channel follows the uploaded `story_gen` and `visual_prompts` contracts: 105–155 spoken words, 24 visual storyboard beats across approximately 67 seconds, consistent character sheets, vertical 9:16 shot prompts, and an emotional payoff. The actual narration duration is measured after TTS and written back into the storyboard.

### Controlled render validation
- Push a commit with `[render-video]` in its message to run the full dry-run render after fast checks pass.
- Add `[production]` to select the 900x1600 / 48-sample quality master instead of the preview smoke-test profile.
- Add `[system-b]` to select the System B action-led camera; otherwise System A is used.
- The validation workflow always sets `DRY_RUN=1` and `ENABLE_PUBLISH=0`; it never queues or publishes.
