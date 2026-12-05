# German 9:16 Story Pipeline

## Five stages

1. **Story** — edit story.json (160–240 German narration words). Each scene needs a unique scene_id, duration_sec, narration_text, camera_angle, lighting_preset, visual_elements and sfx_cue. The duration is a planning value and is replaced by the measured voice duration.
2. **Audio and timing** — audio_pipeline.py synthesizes one WAV per scene, probes its real duration, creates original SFX and ambient stems, and aligns words with Faster-Whisper. subtitles.json stores global word start/end times and scene IDs.
3. **3D scene rendering** — scene_renderer.py dispatches each beat to headless Blender. It renders actual voxel geometry, articulated character movement, animated props/particles, camera motion and the selected lighting preset at the story's 1080×1920 / 30fps profile. Missing Blender is a hard failure, not a still-image fallback.
4. **Assembly** — assemble_video.py concatenates the scene clips, creates ASS karaoke captions from measured word timestamps, highlights the active word in gold, ducks the original ambient bed under narration, adds SFX, and writes the H.264/AAC master.
5. **Verification** — the assembler checks 1080×1920, 30fps, 60–120 seconds, video/audio streams, scene-timeline drift, word-caption presence and a complete FFmpeg decode. Evidence is written to output/story_run/qa/report.json.

## Run locally

Install Python 3.12+, Blender with Eevee Next, FFmpeg with libass, espeak-ng (or Piper with a German voice model), then:

    python -m pip install -r requirements.txt
    python build_video.py --story story.json

Default artifacts:

- output/story_run/story.json — copy of the input story with measured scene durations.
- output/story_run/audio/ — per-scene voice and SFX plus full narration, SFX and music stems.
- output/story_run/subtitles.json — word-level timings.
- output/story_run/renders/ — one 1080×1920 animated MP4 per scene.
- output/story_run/captions.ass — burn-in subtitle source.
- output/story_run/qa/report.json — machine-readable final verification.
- output/final_video.mp4 — final social master.

## TTS provider selection

The default is TTS_PROVIDER=local. Piper is used when piper and PIPER_MODEL_PATH point to an installed model; otherwise espeak-ng is used. Optional adapters are selected explicitly:

- OpenAI: TTS_PROVIDER=openai with OPENAI_API_KEY.
- ElevenLabs: TTS_PROVIDER=elevenlabs with ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID.

Credentials are read from the environment only. They are never written to story files, manifests, Notion or Git. A paid provider is never selected by default.

## Reproducible CI render

A push to feature/fluid-character-animation with [story-pipeline-render] in the commit message starts the opt-in end-to-end job. It sets DRY_RUN=1 and ENABLE_PUBLISH=0, creates no public post and uploads the MP4 plus stage evidence as a short-lived Actions artifact. Fast tests run on every push.
