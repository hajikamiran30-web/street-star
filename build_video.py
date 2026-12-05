#!/usr/bin/env python3
"""Run the five reproducible stages for a German 9:16 voxel story."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def stage(label: str, command: list[str]) -> None:
    print(f"\n=== {label} ===", flush=True)
    subprocess.run(command, cwd=ROOT, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--story", type=Path, default=ROOT / "story.json")
    parser.add_argument("--workspace", type=Path, default=ROOT / "output" / "story_run")
    parser.add_argument("--output", type=Path, default=ROOT / "output" / "final_video.mp4")
    args = parser.parse_args()
    story_source = args.story.resolve()
    workspace = args.workspace.resolve()
    output = args.output.resolve()
    if not story_source.is_file():
        raise FileNotFoundError(story_source)
    workspace.mkdir(parents=True, exist_ok=True)
    run_story = workspace / "story.json"
    shutil.copy2(story_source, run_story)

    stage("Phase 1/5 · story contract", [
        sys.executable, "-c",
        "import json,sys; from audio_pipeline import validate_story; "
        "validate_story(json.load(open(sys.argv[1], encoding='utf-8'))); "
        "print('story.json valid')",
        str(run_story),
    ])
    stage("Phase 2/5 · narration, measured timing and word alignment", [
        sys.executable, str(ROOT / "audio_pipeline.py"),
        "--story", str(run_story), "--workspace", str(workspace),
    ])
    shutil.copy2(run_story, story_source)  # persist measured duration_sec back to the source story
    stage("Phase 3/5 · animated Blender voxel scenes", [
        sys.executable, str(ROOT / "scene_renderer.py"),
        "--story", str(run_story), "--output-dir", str(workspace / "renders"),
    ])
    stage("Phase 4/5 · captions, sound mix and final master", [
        sys.executable, str(ROOT / "assemble_video.py"),
        "--workspace", str(workspace), "--output", str(output),
    ])
    report = workspace / "qa" / "report.json"
    if not report.is_file():
        raise RuntimeError("The final QA report was not created")
    result = json.loads(report.read_text(encoding="utf-8"))
    if result.get("status") != "pass":
        raise RuntimeError("Final verification did not pass")
    print("\n=== Phase 5/5 · verified ===")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
