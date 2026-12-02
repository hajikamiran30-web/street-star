# In This Town — Free Voxel Video Agent Studio

Automated English-language Egyptian mythology/mystery short videos for the TikTok channel “In This Town...”.

## Production pipeline

The free-first GitHub Actions worker now uses Blender for real voxel/block-world 3D scenes:
1. Story framework selects an original six-beat mystery.
2. Scene renderer builds block characters, Egyptian temple/city geometry, statues, props, materials, lights, and a cinematic camera in Blender.
3. Blender creates 24 distinct shot beats with camera moves, consistent character models, and four Egyptian environment cycles. It renders 480×854 source frames at 4 fps; FFmpeg interpolates to 24 fps and creates a 1080×1920 vertical master.
4. Piper creates local neural narration with the public-domain en_US-john-medium voice; Faster-Whisper aligns each spoken word for timed yellow captions with a heavy black outline.
5. The video is uploaded as a GitHub Release asset and queued to the configured TikTok channel through Buffer.

The 3D render is local and does not require OpenAI, fal.ai, ElevenLabs, or Cloudinary. Blender, FFmpeg, and espeak-ng are open-source tools. GitHub-hosted Actions usage may still be subject to GitHub account limits.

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

## Requirements and local development

Python 3.12+, Blender (Eevee Next), FFmpeg, espeak-ng, and DejaVu fonts.

Run a local test without publishing:
```bash
DRY_RUN=1 REQUIRE_3D=1 python free_pipeline.py
```

The `REQUIRE_3D=1` setting prevents a silent fallback to static images. If Blender is unavailable, the job fails instead of falsely claiming to have rendered 3D animation.

Run contract tests:
```bash
python -m unittest discover -s tests -v
python -m compileall -q .
```

## Publishing and secrets

Publishing is performed only after video generation succeeds. The worker uses GitHub Release assets as public video URLs and Buffer to queue the video. Required GitHub Actions secrets:
- `BUFFER_API_KEY`
- `BUFFER_ORGANIZATION_ID` (when needed)
- `BUFFER_TIKTOK_CHANNEL_ID` (when needed)

Never commit secrets or paste API keys into chat. A successful Buffer response means the post was queued, not that TikTok has published it. Verify the scheduled post in Buffer.

## Schedule

The free GitHub Actions workflow is configured for 09:00 and 17:00 UTC. This corresponds to 10:00 and 18:00 in Germany during winter time, and 11:00 and 19:00 during summer time.

## Current implementation status

- Specialist agent skill contracts and coordinator manifest: present.
- Blender-based 3D scene renderer: present.
- Free pipeline integration with a strict 3D requirement in GitHub Actions: present.
- First 3D test render: successful, but visually repetitive; the current branch contains shot, story, resolution, and caption improvements that still require a fresh rendered preview.
- Buffer/TikTok publication: separate from rendering and must be verified in Buffer.

## Imported knowledge-management skills

The project also includes 15 MIT-licensed portable skill prompts and three read-only agent definitions from [claude-obsidian v3.0.1](vendor/claude-obsidian/README.md). They support bounded research, evidence handling, knowledge capture, and review. This is a prompt-only import; the upstream Obsidian CLI/runtime is not installed and is not required by the TikTok video pipeline. See [the installation note](vendor/claude-obsidian/INSTALLATION.md).

## Additional imported skills

The project also vendors video-motion and editing guidance from [HyperFrames](vendor/hyperframes/README.md), design-review guidance from [Impeccable](vendor/impeccable/README.md), and planning/review guidance from [Claudex Loop](vendor/claudex-loop/README.md). Their skill prompts are under `skills/hyperframes-*`, `skills/impeccable/`, and `skills/claudex-*`. Original licenses are retained. The imports are prompt-level only; external renderers and cross-provider CLI runtimes are not installed. See [the package scope note](vendor/ADDITIONAL_SKILL_PACKAGES.md).

## Story format

The channel follows the uploaded `story_gen` and `visual_prompts` contracts: 300–350 spoken words, 24 five-second storyboard beats, consistent character sheets, vertical 9:16 shot prompts, and an emotional payoff. The actual narration duration is measured after TTS and written back into the storyboard.
