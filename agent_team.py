from __future__ import annotations

"""Parallel, local-LLM review team for one rendered video job.

The reviewers are advisory creative specialists. Objective media checks remain
in free_pipeline.validate_video(); no text-only reviewer may claim pixel-level
visual approval. Every role writes its own report, and the coordinator writes
a combined release-gate report.
"""
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import requests

from independent_auditor import audit_reviews
from agent_status import CONTEXTS, publish_agent_status


ROLES = {
    "story_editor": {
        "files": ["story.json"],
        "focus": "Hook strength, story clarity, causal progression, midpoint reversal, emotional payoff, originality, and whether the 12 beats form one coherent story.",
    },
    "visual_director": {
        "files": ["storyboard.json", "scene_manifest.json"],
        "focus": "Character and prop continuity, shot variety, composition, set progression, prompt contradictions, and whether each shot has a clear visual subject/action.",
    },
    "motion_reviewer": {
        "files": ["storyboard.json", "motion_manifest.json"],
        "focus": "Camera-move repetition, action variety, static or vague beats, transition logic, and temporal continuity across adjacent shots.",
    },
    "audio_caption_reviewer": {
        "files": ["audio_manifest.json", "captions.srt"],
        "focus": "Narration pacing metadata, caption timestamp order/coverage, captions outside media duration, and readability risks. You cannot hear audio; do not claim to have listened.",
    },
}


def _load_inputs(work: Path, names: list[str]) -> dict:
    result = {}
    for name in names:
        path = work / name
        if not path.exists():
            result[name] = {"missing": True}
            continue
        if path.suffix == ".json":
            try:
                result[name] = json.loads(path.read_text(encoding="utf-8"))
            except Exception as exc:
                result[name] = {"parse_error": str(exc)}
        else:
            text = path.read_text(encoding="utf-8", errors="replace")
            result[name] = text[:24000]
    return result


def _parse_json(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^\`\`\`(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*\`\`\`$", "", raw)
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("reviewer did not return a JSON object")
    data = json.loads(raw[start:end + 1])
    if not isinstance(data, dict):
        raise ValueError("reviewer response is not a JSON object")
    return data


def _brain_context(role: str, focus: str, limit: int = 3) -> str:
    """Retrieve production rules from GBrain or the shared Obsidian Markdown vault."""
    query = f"{role} {focus}"
    gbrain = shutil.which("gbrain")
    if gbrain:
        try:
            result = subprocess.run(
                [gbrain, "search", query],
                capture_output=True, text=True, timeout=20, check=False,
            )
            if result.returncode == 0 and result.stdout.strip():
                return "SECOND BRAIN (GBrain cited search):\n" + result.stdout[:7000]
        except (OSError, subprocess.TimeoutExpired):
            pass

    project = Path(__file__).resolve().parent
    roots = [project / "brain"]
    roots.extend(p for p in (project / "skills").glob("generative-media-*") if p.is_dir())
    terms = {term.lower() for term in re.findall(r"[a-zA-Z0-9_-]{3,}", query)}
    hits = []
    for root in roots:
        if not root.exists():
            continue
        for path in root.rglob("*.md"):
            try:
                body = path.read_text(encoding="utf-8")
            except OSError:
                continue
            low = body.lower()
            score = sum(low.count(term) for term in terms)
            if score:
                hits.append((score, path.relative_to(project).as_posix(), body[:3000]))
    hits.sort(key=lambda item: (-item[0], item[1]))
    if not hits:
        return "SECOND BRAIN: no matching note found; report a knowledge gap rather than inventing a rule."
    return "\n\n".join(
        f"SOURCE: {path} (lexical score {score})\n{body}"
        for score, path, body in hits[: max(1, min(limit, 5))]
    )


def _review(role: str, spec: dict, inputs: dict, model: str, url: str) -> dict:
    missing = [name for name, value in inputs.items() if isinstance(value, dict) and (value.get("missing") or value.get("parse_error"))]
    if missing:
        return {"agent": role, "status": "blocked", "critical_issues": [f"Required evidence unavailable: {name}" for name in missing], "warnings": [], "strengths": [], "scene_notes": [], "evidence_files": spec["files"]}
    brain_context = _brain_context(role, spec["focus"])
    prompt = (
        "You are an independent specialist reviewer in a professional short-video studio. "
        "Review only the supplied evidence. Do not invent observations or claim to inspect pixels/audio. "
        "Be strict but constructive. Return JSON only with this schema: "
        '{"status":"pass|needs_work|blocked","critical_issues":["..."],'
        '"warnings":["..."],"strengths":["..."],"scene_notes":[{"scene":0,"issue":"...","fix":"..."}]}. '
        "Use status blocked only for a clear critical defect; needs_work for material but non-blocking improvements. "
        f"Your specialist responsibility: {spec['focus']} "
        f"{brain_context} "
        f"Evidence: {json.dumps(inputs, ensure_ascii=False)[:26000]}"
    )
    response = requests.post(
        url.rstrip("/") + "/api/generate",
        json={
            "model": model,
            "prompt": prompt,
            "format": "json",
            "stream": False,
            "options": {"temperature": 0.15, "top_p": 0.85, "num_ctx": 8192, "num_predict": 1200},
        },
        timeout=(10, 240),
    )
    response.raise_for_status()
    payload = response.json()
    report = _parse_json(payload.get("response", ""))
    report["agent"] = role
    report["model"] = model
    report["evidence_files"] = spec["files"]
    if report.get("status") not in {"pass", "needs_work", "blocked"}:
        raise ValueError(f"{role}: invalid reviewer status")
    report.setdefault("critical_issues", [])
    report.setdefault("warnings", [])
    report.setdefault("strengths", [])
    report.setdefault("scene_notes", [])
    return report



def _vision_review(work: Path, model: str, url: str) -> dict:
    """Inspect the rendered contact sheet with a real Ollama vision request."""
    contact = work / "render" / "contact-sheet.jpg"
    keyframes = work / "render" / "keyframes.jpg"
    if not contact.is_file() or contact.stat().st_size == 0:
        return {"agent": "rendered_visual_inspector", "status": "blocked",
                "critical_issues": ["Rendered contact sheet is missing or empty."],
                "warnings": [], "strengths": [], "scene_notes": []}
    if not keyframes.is_file() or keyframes.stat().st_size == 0:
        return {"agent": "rendered_visual_inspector", "status": "blocked",
                "critical_issues": ["Hook/middle/ending keyframe sheet is missing or empty."],
                "warnings": [], "strengths": [], "scene_notes": []}
    import base64
    image_data = [base64.b64encode(contact.read_bytes()).decode("ascii")]
    evidence_files = ["render/contact-sheet.jpg"]
    image_data.append(base64.b64encode(keyframes.read_bytes()).decode("ascii"))
    evidence_files.append("render/keyframes.jpg")
    prompt = (
        "You are the independent visual quality inspector for a polished vertical 3D voxel story video. "
        "Actually inspect both attached images when two are supplied: the 12-shot contact sheet and the hook/middle/ending keyframe sheet. Evaluate image quality, character consistency, "
        "scene variety, composition, lighting, visible rendering defects, clipping, duplicated/malformed "
        "characters, and whether scenes look like a coherent animated film rather than a slideshow. "
        "Be strict. Do not infer motion from still frames. Return JSON only: "
        '{"status":"pass|needs_work|blocked","critical_issues":["..."],"warnings":["..."],'
        '"strengths":["..."],"scene_notes":[{"scene":0,"issue":"...","fix":"..."}]}. '
        "Use blocked for visible severe defects, needs_work for material quality weaknesses, pass only "
        "when the visible evidence is genuinely production-ready."
    )
    response = requests.post(
        url.rstrip("/") + "/api/generate",
        json={"model": model, "prompt": prompt, "images": image_data,
              "format": "json", "stream": False,
              "options": {"temperature": 0.1, "num_ctx": 8192, "num_predict": 1400}},
        timeout=(10, 300),
    )
    response.raise_for_status()
    report = _parse_json(response.json().get("response", ""))
    if report.get("status") not in {"pass", "needs_work", "blocked"}:
        raise ValueError("vision reviewer returned an invalid status")
    report.update({"agent": "rendered_visual_inspector", "model": model,
                   "evidence_files": evidence_files,
                   "pixel_inspection": True})
    for key in ("critical_issues", "warnings", "strengths", "scene_notes"):
        report.setdefault(key, [])
    return report


def _technical_report(video: Path, work: Path) -> dict:
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_type,codec_name,width,height,avg_frame_rate",
         "-show_entries", "format=duration,size", "-of", "json", str(video)],
        check=True, capture_output=True, text=True,
    )
    metadata = json.loads(probe.stdout)
    streams = metadata.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), {})
    a = next((s for s in streams if s.get("codec_type") == "audio"), {})
    rate = str(v.get("avg_frame_rate", "0/1")).split("/")
    fps = float(rate[0]) / max(1.0, float(rate[1]))
    duration = float(metadata.get("format", {}).get("duration", 0))
    checks = {
        "video_stream": bool(v),
        "audio_stream": bool(a),
        "resolution_1080x1920": (v.get("width"), v.get("height")) == (1080, 1920),
        "fps_24": 23.8 <= fps <= 24.2,
        "duration_45_to_70_seconds": 45 <= duration <= 70,
        "contact_sheet_exists": (work / "render" / "contact-sheet.jpg").exists(),
        "keyframe_sheet_exists": (work / "render" / "keyframes.jpg").exists(),
        "quality_profile_exists": (work / "quality_profile.json").exists(),
        "captions_exist": (work / "captions.srt").exists(),
        "audio_manifest_exists": (work / "audio_manifest.json").exists(),
    }
    decode = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(video), "-f", "null", "-"],
        capture_output=True, text=True,
    )
    checks["full_decode"] = decode.returncode == 0
    failed = [name for name, passed in checks.items() if not passed]
    return {
        "agent": "technical_render_qa",
        "status": "blocked" if failed else "pass",
        "checks": checks,
        "critical_issues": [f"Technical check failed: {name}" for name in failed],
        "warnings": [],
        "metadata": {"width": v.get("width"), "height": v.get("height"), "fps": round(fps, 3),
                     "duration_seconds": round(duration, 3), "video_codec": v.get("codec_name"),
                     "audio_codec": a.get("codec_name"), "file_size_bytes": int(metadata.get("format", {}).get("size", 0))},
        "manual_visual_review_required": True,
        "note": "The rendered contact sheet is separately inspected by the configured image-capable reviewer; this technical report covers stream metadata and full-file decoding only.",
    }


def _run_openai_team(work: Path, video: Path) -> dict:
    """Load and run the optional API-backed brain in its own worker thread."""
    from openai_video_team import run_openai_team
    return run_openai_team(work, video)


def run_agent_team(work: Path, video: Path) -> dict:
    """Run specialist reviews concurrently and create a fail-closed release gate."""
    model = os.getenv("OLLAMA_MODEL", "").strip()
    url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
    reports_dir = work / "agent_reviews"
    reports_dir.mkdir(parents=True, exist_ok=True)
    reports = {}
    run_id = os.getenv("GITHUB_RUN_ID", "").strip()
    run_url = f"https://github.com/{os.getenv('GITHUB_REPOSITORY', '')}/actions/runs/{run_id}" if run_id else None
    for role in CONTEXTS:
        if role != "independent_quality_guardian":
            publish_agent_status(role, "pending", "Wartet auf den konkreten Prüfbericht.", target_url=run_url)

    vision_model = os.getenv("OLLAMA_VISION_MODEL", "").strip()

    def run_text(role):
        spec = ROLES[role]
        return role, _review(role, spec, _load_inputs(work, spec["files"]), model, url)

    def run_vision():
        return _vision_review(work, vision_model, url)

    # Brain 1 (local Ollama), Brain 2 (optional OpenAI), and the rendered
    # vision reviewer in Brain 3 are submitted together. The deterministic
    # guardian runs only after every report has arrived and can only block.
    openai_enabled = os.getenv("OPENAI_AGENT_TEAM", "").strip() == "1"
    with concurrent.futures.ThreadPoolExecutor(max_workers=6, thread_name_prefix="video-brain") as pool:
        futures = {}
        if model:
            for role in ROLES:
                futures[pool.submit(run_text, role)] = role
        else:
            for role in ROLES:
                reports[role] = {
                    "agent": role, "status": "skipped", "critical_issues": [],
                    "warnings": ["OLLAMA_MODEL is not configured; no local text review was performed."],
                }
        if vision_model:
            futures[pool.submit(run_vision)] = "rendered_visual_inspector"
        else:
            reports["rendered_visual_inspector"] = {
                "agent": "rendered_visual_inspector", "status": "skipped",
                "critical_issues": [],
                "warnings": ["OLLAMA_VISION_MODEL is not configured; rendered frames were not visually inspected."],
                "pixel_inspection": False,
            }
        if openai_enabled:
            futures[pool.submit(_run_openai_team, work, video)] = "openai_team"

        for future in concurrent.futures.as_completed(futures):
            role = futures[future]
            try:
                result = future.result()
                if role == "openai_team":
                    reports["openai_executive_producer"] = result
                    reports["openai_independent_auditor"] = result.get(
                        "independent_ai_auditor",
                        {
                            "agent": "openai_independent_auditor",
                            "status": "blocked",
                            "critical_issues": ["OpenAI team did not return its independent AI audit."],
                            "warnings": [],
                        },
                    )
                    reports["openai_independent_auditor"]["agent"] = "openai_independent_auditor"
                elif role == "rendered_visual_inspector":
                    reports[role] = result
                else:
                    _, reports[role] = result
            except Exception as exc:
                failure = f"Reviewer unavailable or invalid response: {type(exc).__name__}: {exc}"
                if role == "openai_team":
                    reports["openai_executive_producer"] = {
                        "agent": "openai_executive_producer", "status": "blocked",
                        "critical_issues": [f"OpenAI team unavailable: {failure}"], "warnings": [],
                        "pixel_inspection": False,
                    }
                    reports["openai_independent_auditor"] = {
                        "agent": "openai_independent_auditor", "status": "blocked",
                        "critical_issues": [f"OpenAI team unavailable: {failure}"], "warnings": [],
                    }
                else:
                    reports[role] = {
                        "agent": role, "status": "skipped", "critical_issues": [],
                        "warnings": [failure],
                        **({"pixel_inspection": False} if role == "rendered_visual_inspector" else {}),
                    }

    reports["technical_render_qa"] = _technical_report(video, work)
    publish_agent_status(
        "technical_render_qa",
        reports["technical_render_qa"].get("status", "blocked"),
        "Technische MP4-Prüfung: " + reports["technical_render_qa"].get("status", "unbekannt"),
        target_url=run_url,
    )

    required_roles = set(ROLES) | {"technical_render_qa", "rendered_visual_inspector"}
    if os.getenv("OPENAI_AGENT_TEAM", "").strip() == "1":
        required_roles |= {"openai_executive_producer", "openai_independent_auditor"}

    # Independent deterministic cross-check. It does not trust a coordinator's
    # release_allowed value and independently inspects all required report evidence.
    independent = audit_reviews(reports, required_roles, work, video)
    reports["independent_quality_guardian"] = independent
    publish_agent_status(
        "independent_quality_guardian",
        independent.get("status", "blocked"),
        "Unabhängige Qualitätsfreigabe: " + independent.get("status", "unbekannt"),
        target_url=run_url,
    )

    critical = []
    skipped = []
    for role, report in reports.items():
        critical.extend(f"{role}: {item}" for item in report.get("critical_issues", []))
        if report.get("status") in {"blocked", "skipped", "needs_work"}:
            skipped.append(role)

    for role, report in reports.items():
        if role in CONTEXTS and role not in {"technical_render_qa", "independent_quality_guardian"}:
            publish_agent_status(
                role,
                report.get("status", "blocked"),
                "Agentenbericht: " + report.get("status", "unbekannt"),
                target_url=run_url,
            )
        (reports_dir / f"{role}.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    complete = (required_roles | {"independent_quality_guardian"}).issubset(reports.keys())
    visual_review_available = (
        reports.get("rendered_visual_inspector", {}).get("pixel_inspection") is True
        and reports.get("rendered_visual_inspector", {}).get("status") == "pass"
    )
    release_allowed = (
        complete and not critical and not skipped
        and visual_review_available and independent.get("status") == "pass"
    )
    reviewers = {role: report.get("status") for role, report in reports.items()}
    gate = {
        "status": "pass" if release_allowed else "blocked",
        "release_allowed": release_allowed,
        "reviewers_complete": complete,
        "reviewers": reviewers,
        "critical_issues": critical,
        "skipped_reviewers": skipped,
        "manual_visual_review_required": not visual_review_available,
        "independent_quality_guardian": independent,
        "brain_triad": {
            "brain_1_local_ollama": {
                "enabled": bool(model),
                "reviewers": {role: reports.get(role, {}).get("status", "missing") for role in ROLES},
            },
            "brain_2_openai_agents": {
                "enabled": openai_enabled,
                "status": reports.get("openai_executive_producer", {}).get("status", "disabled"),
                "reviewers": {
                    "executive_producer": reports.get("openai_executive_producer", {}).get("status", "disabled"),
                    "independent_ai_auditor": reports.get("openai_independent_auditor", {}).get("status", "disabled"),
                },
            },
            "brain_3_independent_quality": {
                "enabled": True,
                "independent": True,
                "reviewers": {
                    "rendered_visual_inspector": reports.get("rendered_visual_inspector", {}).get("status", "missing"),
                    "technical_render_qa": reports.get("technical_render_qa", {}).get("status", "missing"),
                    "deterministic_guardian": independent.get("status", "missing"),
                },
            },
            "parallel_launch": ["brain_1_local_ollama", "brain_2_openai_agents", "brain_3_independent_quality.rendered_visual_inspector"],
        },
        "reason": (
            "All specialist reviewers and the actual rendered-image inspection passed."
            if release_allowed else
            "Publishing blocked: a reviewer failed, needs work, was skipped, or rendered-image inspection did not pass."
        ),
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    (reports_dir / "release_gate.json").write_text(json.dumps(gate, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("AGENT_TEAM_GATE:", json.dumps(gate, ensure_ascii=False), flush=True)
    return gate
