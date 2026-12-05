#!/usr/bin/env python3
"""Local-first narration, measured scene timing, word alignment and original audio beds."""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import requests


def run(command: list[str], *, input_text: str | None = None) -> None:
    subprocess.run(command, input=input_text, text=True, check=True)


def probe_duration(path: Path) -> float:
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path)
    ], text=True).strip()
    duration = float(raw)
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError(f"Invalid audio duration for {path}: {raw}")
    return duration


def validate_story(story: dict[str, Any]) -> None:
    scenes = story.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("story.json must contain a non-empty scenes array")
    required = {"scene_id", "duration_sec", "narration_text", "camera_angle",
                "lighting_preset", "visual_elements", "sfx_cue"}
    ids: set[str] = set()
    for index, scene in enumerate(scenes, 1):
        missing = required - scene.keys()
        if missing:
            raise ValueError(f"Scene {index} missing fields: {sorted(missing)}")
        if scene["scene_id"] in ids:
            raise ValueError(f"Duplicate scene_id: {scene['scene_id']}")
        ids.add(scene["scene_id"])
        if not str(scene["narration_text"]).strip():
            raise ValueError(f"Scene {scene['scene_id']} has no narration")
    words = " ".join(s["narration_text"] for s in scenes).split()
    if len(scenes) != 24:
        raise ValueError(f"Production story must contain exactly 24 scenes; found {len(scenes)}")
    if not 105 <= len(words) <= 155:
        raise ValueError(f"German narration must contain 105-155 words; found {len(words)}")


def _convert_to_wav(source: Path, target: Path) -> None:
    run(["ffmpeg", "-y", "-i", str(source), "-vn", "-ac", "1", "-ar", "48000",
         "-c:a", "pcm_s16le", str(target)])


def synthesize(scene_text: str, target: Path) -> str:
    """TTS provider seam: optional paid APIs require explicit provider selection and env keys."""
    provider = os.getenv("TTS_PROVIDER", "local").lower()
    with tempfile.TemporaryDirectory(prefix="streetstar-tts-") as tmp:
        raw = Path(tmp) / ("speech.wav" if provider == "openai" else "speech.mp3")
        if provider == "openai":
            key = os.getenv("OPENAI_API_KEY")
            if not key:
                raise RuntimeError("TTS_PROVIDER=openai requires OPENAI_API_KEY; no key is stored by this project")
            response = requests.post(
                "https://api.openai.com/v1/audio/speech",
                headers={"Authorization": f"Bearer {key}"},
                json={"model": os.getenv("OPENAI_TTS_MODEL", "gpt-4o-mini-tts"),
                      "voice": os.getenv("OPENAI_TTS_VOICE", "alloy"),
                      "input": scene_text, "response_format": "wav"},
                timeout=180,
            )
            response.raise_for_status()
            raw.write_bytes(response.content)
        elif provider == "elevenlabs":
            key, voice = os.getenv("ELEVENLABS_API_KEY"), os.getenv("ELEVENLABS_VOICE_ID")
            if not key or not voice:
                raise RuntimeError("ElevenLabs requires ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID")
            response = requests.post(
                f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
                headers={"xi-api-key": key, "Content-Type": "application/json",
                         "Accept": "audio/mpeg"},
                json={"text": scene_text,
                      "model_id": os.getenv("ELEVENLABS_MODEL", "eleven_multilingual_v2")},
                timeout=180,
            )
            response.raise_for_status()
            raw.write_bytes(response.content)
        elif provider == "local":
            piper = shutil.which("piper")
            model = os.getenv("PIPER_MODEL_PATH")
            espeak = shutil.which("espeak-ng") or shutil.which("espeak")
            if piper and model and Path(model).is_file():
                run([piper, "--model", model, "--length_scale", os.getenv("PIPER_LENGTH_SCALE", "1.15"), "--output_file", str(raw)], input_text=scene_text)
                provider = "piper"
            elif espeak:
                raw = Path(tmp) / "speech.wav"
                run([espeak, "-v", os.getenv("ESPEAK_VOICE", "de"),
                     "-s", os.getenv("ESPEAK_SPEED", "150"), "-w", str(raw), scene_text])
                provider = "espeak-ng"
            else:
                raise RuntimeError("No local TTS found. Install Piper with PIPER_MODEL_PATH or espeak-ng.")
        else:
            raise ValueError("TTS_PROVIDER must be local, openai, or elevenlabs")

        _convert_to_wav(raw, target)
        return provider


def _sfx_frequency(cue: str) -> int:
    mapping = {
        "mystery_chime": 880, "wood_creak": 170, "metal_click": 1250,
        "glass_reverse": 660, "clock_tick": 980, "soft_pulse": 110,
        "wood_crack": 95, "heartbeat_riser": 72, "rewind_whoosh": 330,
        "memory_swell": 523, "soft_strings": 392, "emotional_resolve": 587,
    }
    return mapping.get(cue, 440)


def create_scene_sfx(cue: str, duration: float, target: Path) -> None:
    hit = min(0.65, max(0.18, duration * 0.16))
    freq = _sfx_frequency(cue)
    expression = f"sine=frequency={freq}:sample_rate=48000:duration={hit:.3f}"
    run(["ffmpeg", "-y", "-f", "lavfi", "-i", expression, "-af",
         f"afade=t=in:st=0:d=0.02,afade=t=out:st={max(0.01, hit-0.18):.3f}:d=0.18,volume=0.22,apad,atrim=0:{duration:.3f}",
         "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(target)])


def concat_wavs(files: list[Path], target: Path, workspace: Path) -> None:
    listing = workspace / (target.stem + "_concat.txt")
    listing.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in files), encoding="utf-8")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
         "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", str(target)])


def create_music_bed(duration: float, target: Path) -> None:
    # Original generated ambient bed; no copyrighted recording or downloaded track.
    expr = ("aevalsrc=0.020*sin(2*PI*110*t)+0.012*sin(2*PI*164.81*t)"
            "+0.009*sin(2*PI*220*t)+0.006*sin(2*PI*329.63*t):s=48000:d="
            f"{duration:.3f}")
    fade_out = max(0.1, duration - 3.0)
    run(["ffmpeg", "-y", "-f", "lavfi", "-i", expr, "-af",
         f"afade=t=in:st=0:d=2,afade=t=out:st={fade_out:.3f}:d=3,volume=0.7",
         "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(target)])


def align_words(audio_file: Path, scene_id: str, offset: float, model: Any) -> list[dict[str, Any]]:
    segments, _ = model.transcribe(
        str(audio_file), language="de", word_timestamps=True, vad_filter=False,
        beam_size=5, condition_on_previous_text=False
    )
    words: list[dict[str, Any]] = []
    for segment in segments:
        for word in segment.words or []:
            token = word.word.strip()
            if token:
                words.append({
                    "scene_id": scene_id,
                    "text": token,
                    "start": round(offset + float(word.start), 3),
                    "end": round(offset + float(word.end), 3),
                    "confidence": round(float(word.probability), 4),
                })
    return words


def build_audio(story_path: Path, workspace: Path) -> dict[str, Any]:
    story = json.loads(story_path.read_text(encoding="utf-8"))
    validate_story(story)
    audio_dir = workspace / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    narration_files: list[Path] = []
    sfx_files: list[Path] = []
    providers: set[str] = set()
    offsets: dict[str, float] = {}
    elapsed = 0.0

    for scene in story["scenes"]:
        scene_id = scene["scene_id"]
        voice = audio_dir / f"{scene_id}_voice.wav"
        provider = synthesize(scene["narration_text"], voice)
        providers.add(provider)
        duration = probe_duration(voice)
        offsets[scene_id] = elapsed
        scene["duration_sec"] = round(duration, 3)
        scene["measured_audio_sec"] = round(duration, 3)
        narration_files.append(voice)

        sfx = audio_dir / f"{scene_id}_sfx.wav"
        create_scene_sfx(scene["sfx_cue"], duration, sfx)
        sfx_files.append(sfx)
        elapsed += duration

    narration_full = audio_dir / "narration_full.wav"
    sfx_full = audio_dir / "sfx_full.wav"
    concat_wavs(narration_files, narration_full, workspace)
    concat_wavs(sfx_files, sfx_full, workspace)
    music = audio_dir / "music_bed.wav"
    create_music_bed(elapsed, music)

    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError("faster-whisper is required for genuine word-level subtitle alignment") from exc
    model = WhisperModel(os.getenv("WHISPER_MODEL", "small"), device="cpu",
                         compute_type=os.getenv("WHISPER_COMPUTE_TYPE", "int8"))
    words: list[dict[str, Any]] = []
    for scene, voice in zip(story["scenes"], narration_files):
        words.extend(align_words(voice, scene["scene_id"], offsets[scene["scene_id"]], model))

    story["measured_duration_sec"] = round(elapsed, 3)
    story["audio_provider"] = sorted(providers)
    story_path.write_text(json.dumps(story, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    subtitles = {"schema_version": "1.0", "timing_source": "faster-whisper word_timestamps",
                 "duration_sec": round(elapsed, 3), "words": words}
    (workspace / "subtitles.json").write_text(
        json.dumps(subtitles, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest = {
        "narration": str(narration_full), "music": str(music), "sfx": str(sfx_full),
        "scene_audio": [str(p) for p in narration_files],
        "scene_offsets_sec": offsets, "duration_sec": round(elapsed, 3),
        "tts_providers": sorted(providers), "word_count": len(words),
    }
    (audio_dir / "audio_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--story", type=Path, default=Path("story.json"))
    parser.add_argument("--workspace", type=Path, default=Path("output/story_run"))
    args = parser.parse_args()
    manifest = build_audio(args.story, args.workspace)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
