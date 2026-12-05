#!/usr/bin/env python3
"""Concatenate rendered scenes, burn word-timed karaoke captions and mix audio."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any


def run(command: list[str]) -> None:
    subprocess.run(command, check=True)


def ffprobe(path: Path) -> dict[str, Any]:
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)
    ], text=True)
    return json.loads(raw)


def ass_time(seconds: float) -> str:
    centiseconds = max(0, round(seconds * 100))
    hours, remainder = divmod(centiseconds, 360000)
    minutes, remainder = divmod(remainder, 6000)
    whole_seconds, cs = divmod(remainder, 100)
    return f"{hours}:{minutes:02d}:{whole_seconds:02d}.{cs:02d}"


def build_ass(subtitles: dict[str, Any], target: Path) -> None:
    words = subtitles.get("words", [])
    if not words:
        raise ValueError("subtitles.json contains no word-level timestamps")
    header = r"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Karaoke,DejaVu Sans,66,&H00FFFFFF,&H0000D7FF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,6,2,2,90,90,420,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    # Three words per card keeps captions readable while karaoke tags highlight the active word.
    for offset in range(0, len(words), 3):
        group = words[offset:offset + 3]
        start = float(group[0]["start"])
        end = float(group[-1]["end"])
        pieces: list[str] = []
        for word in group:
            duration_cs = max(1, round((float(word["end"]) - float(word["start"])) * 100))
            token = str(word["text"]).replace("{", "").replace("}", "").replace("\n", " ")
            pieces.append(f"{{\\k{duration_cs}}}{token}")
        text = " ".join(pieces)
        lines.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Karaoke,,0,0,0,,{text}\n")
    target.write_text("".join(lines), encoding="utf-8")


def verify_output(video: Path, expected_scene_duration: float,
                  subtitle_count: int) -> dict[str, Any]:
    metadata = ffprobe(video)
    streams = metadata.get("streams", [])
    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not video_stream or not audio_stream:
        raise RuntimeError("Final MP4 must contain both video and audio streams")
    width, height = int(video_stream["width"]), int(video_stream["height"])
    fps_parts = str(video_stream.get("avg_frame_rate", "0/1")).split("/")
    fps = float(fps_parts[0]) / max(float(fps_parts[1]), 1.0)
    duration = float(metadata["format"]["duration"])
    if (width, height) != (1080, 1920):
        raise RuntimeError(f"Expected 1080x1920, got {width}x{height}")
    if abs(fps - 30.0) > 0.05:
        raise RuntimeError(f"Expected native 30fps, got {fps:.3f}")
    if not 64 <= duration <= 70:
        raise RuntimeError(f"Production master must be 64-70 seconds; got {duration:.2f}")
    if abs(duration - expected_scene_duration) > 0.45:
        raise RuntimeError(
            f"Scene timeline ({expected_scene_duration:.3f}s) and master ({duration:.3f}s) drift"
        )
    decode = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-f", "null", "-"],
                            capture_output=True, text=True)
    if decode.returncode:
        raise RuntimeError(f"Full MP4 decode failed: {decode.stderr[-2000:]}")
    if subtitle_count <= 0:
        raise RuntimeError("No word-level captions were supplied")
    return {
        "status": "pass", "file": str(video), "width": width, "height": height,
        "fps": round(fps, 3), "duration_sec": round(duration, 3),
        "has_audio": True, "word_caption_count": subtitle_count,
        "scene_timeline_sec": round(expected_scene_duration, 3),
        "full_decode": "pass", "timeline_drift_sec": round(duration - expected_scene_duration, 3),
    }


def create_visual_evidence(video: Path, qa_dir: Path, duration: float) -> dict[str, str]:
    qa_dir.mkdir(parents=True, exist_ok=True)
    contact_sheet = qa_dir / "contact_sheet_4x6.png"
    fps_filter = f"fps=24/{duration:.6f},scale=270:480,tile=4x6:padding=4:margin=4"
    run(["ffmpeg", "-y", "-i", str(video), "-vf", fps_filter, "-frames:v", "1",
         str(contact_sheet)])
    keyframes: dict[str, str] = {}
    for label, timestamp in (("hook", 1.0), ("middle", duration / 2), ("ending", max(0.0, duration - 1.0))):
        target = qa_dir / f"keyframe_{label}.jpg"
        run(["ffmpeg", "-y", "-ss", f"{timestamp:.3f}", "-i", str(video),
             "-frames:v", "1", "-q:v", "2", str(target)])
        keyframes[label] = str(target)
    if not contact_sheet.is_file() or contact_sheet.stat().st_size == 0:
        raise RuntimeError("Visual QA contact sheet was not generated")
    if any(not Path(path).is_file() or Path(path).stat().st_size == 0 for path in keyframes.values()):
        raise RuntimeError("One or more visual QA keyframes were not generated")
    return {"contact_sheet_4x6": str(contact_sheet), **{f"keyframe_{k}": v for k, v in keyframes.items()}}


def assemble(workspace: Path, output: Path) -> dict[str, Any]:
    story_path = workspace / "story.json"
    if not story_path.is_file():
        story_path = Path("story.json")
    story = json.loads(story_path.read_text(encoding="utf-8"))
    audio_dir, render_dir = workspace / "audio", workspace / "renders"
    manifest = json.loads((audio_dir / "audio_manifest.json").read_text(encoding="utf-8"))
    subtitles = json.loads((workspace / "subtitles.json").read_text(encoding="utf-8"))
    clips = [render_dir / f"{scene['scene_id']}.mp4" for scene in story["scenes"]]
    missing = [str(path) for path in clips if not path.is_file() or path.stat().st_size == 0]
    if missing:
        raise FileNotFoundError(f"Missing rendered scene clips: {missing}")
    for key in ("narration", "music", "sfx"):
        if not Path(manifest[key]).is_file():
            raise FileNotFoundError(f"Missing audio stem: {manifest[key]}")

    workspace.mkdir(parents=True, exist_ok=True)
    concat_list = workspace / "video_concat.txt"
    concat_list.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in clips),
                           encoding="utf-8")
    ass_path = workspace / "captions.ass"
    build_ass(subtitles, ass_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    # Paths in the subtitles filter need escaping for FFmpeg's filter grammar.
    ass_filter_path = ass_path.resolve().as_posix().replace("\\", "\\\\").replace(":", "\\:")
    filter_graph = (
        "[2:a]volume=0.16[music];"
        "[music][1:a]sidechaincompress=threshold=0.025:ratio=8:attack=20:release=450[ducked];"
        "[1:a]volume=1.0[voice];"
        "[3:a]volume=0.32[sfx];"
        "[voice][ducked][sfx]amix=inputs=3:duration=longest:dropout_transition=2,"
        "alimiter=limit=0.95[aout]"
    )
    run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
        "-i", manifest["narration"], "-i", manifest["music"], "-i", manifest["sfx"],
        "-filter_complex", filter_graph, "-vf",
        f"subtitles='{ass_filter_path}':force_style='FontName=DejaVu Sans,FontSize=66,Outline=6,Shadow=2,Alignment=2,MarginV=420'",
        "-map", "0:v:0", "-map", "[aout]", "-r", "30", "-s", "1080x1920",
        "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart",
        str(output),
    ])

    expected = sum(float(scene["duration_sec"]) for scene in story["scenes"])
    report = verify_output(output, expected, len(subtitles.get("words", [])))
    report["scenes"] = len(clips)
    report["caption_file"] = str(ass_path)
    report["audio_mix"] = "voice + sidechain-ducked original ambient bed + scene SFX"
    qa_dir = workspace / "qa"
    visual_evidence = create_visual_evidence(output, qa_dir, float(report["duration_sec"]))
    report["visual_evidence"] = visual_evidence
    report["visual_review_status"] = "evidence_generated_pending_image_review"
    (qa_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                        encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=Path("output/story_run"))
    parser.add_argument("--output", type=Path, default=Path("output/final_video.mp4"))
    args = parser.parse_args()
    print(json.dumps(assemble(args.workspace, args.output), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
