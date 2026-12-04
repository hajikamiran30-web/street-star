from __future__ import annotations

"""Optional OpenAI Agents SDK creative review team.

This team reviews supplied text/JSON production evidence and retrieves relevant
Markdown from the local second brain. It does NOT inspect pixels or audio and
cannot replace the independent visual inspector or deterministic media QA.
Enable explicitly with OPENAI_AGENT_TEAM=1 and OPENAI_API_KEY.
"""
import asyncio
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from agents import Agent, Runner, function_tool


PROJECT_ROOT = Path(__file__).resolve().parent
BRAIN_ROOT = PROJECT_ROOT / "brain"
SKILLS_ROOT = PROJECT_ROOT / "skills"

ROLE_SPECS = {
    "openai_story_editor": (
        "Story Editor",
        "Review story.json for a first-second hook, understandable rule and stakes, "
        "causality, midpoint reversal, originality, emotional payoff, and contradictions. "
        "Return JSON with status, critical_issues, warnings, strengths, scene_notes, evidence_files."
    ),
    "openai_visual_director": (
        "Visual Director",
        "Review storyboard.json and scene_manifest.json for character continuity, "
        "shot variety, environment progression, composition, lighting, and prompt conflicts. "
        "You have text/metadata only; do not claim pixel inspection. Return JSON with status, "
        "critical_issues, warnings, strengths, scene_notes, evidence_files."
    ),
    "openai_motion_director": (
        "Motion Director",
        "Review storyboard.json and motion_manifest.json for purposeful camera moves, "
        "subject action, anticipation, weight, follow-through, shot repetition, and continuity. "
        "Do not infer actual rendered motion from a plan. Return JSON with status, critical_issues, "
        "warnings, strengths, scene_notes, evidence_files."
    ),
    "openai_audio_caption_editor": (
        "Audio and Caption Editor",
        "Review audio_manifest.json and captions.srt for pacing metadata, timestamp order, "
        "coverage, safe-area/readability risks. You cannot hear audio; do not claim to have listened. "
        "Return JSON with status, critical_issues, warnings, strengths, scene_notes, evidence_files."
    ),
    "openai_retention_editor": (
        "Short-form Retention Editor",
        "Review story.json and storyboard.json for first-second hook, pattern interrupts, "
        "new information every 2-5 seconds where story supports it, escalation, clarity, "
        "and earned payoff. Never recommend deceptive hooks. Do not invent analytics. "
        "Return JSON with status, critical_issues, warnings, strengths, scene_notes, evidence_files."
    ),
}


def _read_evidence(work: Path) -> dict[str, Any]:
    names = {
        "story.json": "story.json",
        "storyboard.json": "storyboard.json",
        "scene_manifest.json": "scene_manifest.json",
        "motion_manifest.json": "motion_manifest.json",
        "audio_manifest.json": "audio_manifest.json",
        "captions.srt": "captions.srt",
        "qa/report.json": "qa/report.json",
    }
    evidence: dict[str, Any] = {}
    for rel, key in names.items():
        path = work / rel
        if not path.is_file():
            evidence[key] = {"missing": True}
            continue
        try:
            if path.suffix == ".json":
                evidence[key] = json.loads(path.read_text(encoding="utf-8"))
            else:
                evidence[key] = path.read_text(encoding="utf-8", errors="replace")[:18000]
        except Exception as exc:
            evidence[key] = {"read_error": f"{type(exc).__name__}: {exc}"}
    return evidence


def _parse_object(value: str) -> dict[str, Any]:
    raw = value.strip()
    raw = re.sub(r"^\`\`\`(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*\`\`\`$", "", raw)
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("Agent did not return a JSON object")
    parsed = json.loads(raw[start:end + 1])
    if not isinstance(parsed, dict):
        raise ValueError("Agent response must be a JSON object")
    return parsed


def _brain_search(query: str, limit: int = 5) -> str:
    """Prefer GBrain's cited index; fall back to local Obsidian Markdown retrieval."""
    gbrain = shutil.which("gbrain")
    if gbrain:
        try:
            result = subprocess.run(
                [gbrain, "search", query],
                capture_output=True, text=True, timeout=20, check=False,
            )
            if result.returncode == 0 and result.stdout.strip():
                return "GBRAIN SEARCH RESULTS (source citations preserved):\n" + result.stdout[:12000]
        except (OSError, subprocess.TimeoutExpired) as exc:
            gbrain_note = f"GBrain search unavailable: {type(exc).__name__}: {exc}"
        else:
            gbrain_note = "GBrain CLI returned no usable search results."
    else:
        gbrain_note = "GBrain CLI is not installed; using local Obsidian Markdown fallback."
    terms = {t.lower() for t in re.findall(r"[a-zA-Z0-9_-]{3,}", query)}
    if not terms:
        return gbrain_note + "\nNo search terms supplied."
    hits: list[tuple[int, str, str]] = []
    roots = [(BRAIN_ROOT, "brain")]
    roots.extend((p, f"skills/{p.name}") for p in SKILLS_ROOT.glob("generative-media-*") if p.is_dir())
    for root, label in roots:
        for path in root.rglob("*.md"):
            try:
                body = path.read_text(encoding="utf-8")
            except OSError:
                continue
            low = body.lower()
            score = sum(low.count(term) for term in terms)
            if score:
                rel = path.relative_to(root).as_posix()
                hits.append((score, f"{label}/{rel}", body[:7000]))
    hits.sort(key=lambda item: (-item[0], item[1]))
    if not hits:
        return gbrain_note + "\nNo matching brain notes. Report this as a knowledge gap; do not invent a rule."
    return "\n\n".join(
        f"SOURCE: brain/{rel} (lexical score {score})\n{body}"
        for score, rel, body in hits[: max(1, min(limit, 8))]
    )


def run_openai_team(work: Path, video: Path | None = None) -> dict[str, Any]:
    if os.getenv("OPENAI_AGENT_TEAM", "").strip() != "1":
        return {"agent": "openai_executive_producer", "status": "skipped",
                "critical_issues": [], "warnings": ["OPENAI_AGENT_TEAM is not enabled."]}
    if not os.getenv("OPENAI_API_KEY"):
        return {"agent": "openai_executive_producer", "status": "blocked",
                "critical_issues": ["OPENAI_AGENT_TEAM=1 but OPENAI_API_KEY is missing."],
                "warnings": []}
    model = os.getenv("OPENAI_AGENT_MODEL", "").strip()
    if not model:
        return {"agent": "openai_executive_producer", "status": "blocked",
                "critical_issues": ["Set OPENAI_AGENT_MODEL to an available model in the connected OpenAI project."],
                "warnings": []}

    evidence = _read_evidence(work)
    if any(isinstance(v, dict) and (v.get("missing") or v.get("read_error")) for v in evidence.values()):
        missing = [k for k, v in evidence.items() if isinstance(v, dict) and (v.get("missing") or v.get("read_error"))]
    else:
        missing = []

    async def execute() -> dict[str, Any]:
        @function_tool
        def search_second_brain(query: str) -> str:
            """Search the Obsidian-compatible production knowledge base; return source paths."""
            return _brain_search(query)

        tasks = []
        for role, (name, focus) in ROLE_SPECS.items():
            agent = Agent(
                name=name,
                model=model,
                instructions=(
                    "You are a specialist in a professional vertical-video studio. "
                    "Use the supplied evidence only. Search the second brain for applicable standards. "
                    "Never claim to inspect pixels or listen to audio. Never invent observations, "
                    "analytics, approvals, or citations. Return one JSON object with fields: "
                    "status (pass|needs_work|blocked), critical_issues (array), warnings (array), "
                    "strengths (array), scene_notes (array of {scene, issue, fix}), evidence_files (array). "
                    + focus
                ),
                tools=[search_second_brain],
            )
            tasks.append(Runner.run(agent, json.dumps({
                "role": role, "evidence": evidence,
                "known_missing_evidence": missing,
            }, ensure_ascii=False)[:45000]))
        results = await asyncio.gather(*tasks, return_exceptions=True)
        specialist_reports: dict[str, Any] = {}
        for (role, (name, _)), result in zip(ROLE_SPECS.items(), results):
            if isinstance(result, Exception):
                specialist_reports[role] = {
                    "agent": role, "status": "skipped", "critical_issues": [],
                    "warnings": [f"{type(result).__name__}: {result}"],
                    "strengths": [], "scene_notes": [],
                }
                continue
            try:
                report = _parse_object(str(result.final_output))
                if report.get("status") not in {"pass", "needs_work", "blocked"}:
                    raise ValueError("invalid status")
                report["agent"] = role
                report["model"] = model
                specialist_reports[role] = report
            except Exception as exc:
                specialist_reports[role] = {
                    "agent": role, "status": "skipped", "critical_issues": [],
                    "warnings": [f"Invalid specialist output: {type(exc).__name__}: {exc}"],
                    "strengths": [], "scene_notes": [],
                }

        coordinator = Agent(
            name="OpenAI Executive Producer",
            model=model,
            instructions=(
                "You are the executive producer. Integrate the specialist reports without "
                "overriding evidence. Return JSON only with fields status (pass|needs_work|blocked), "
                "critical_issues, warnings, strengths, required_fixes, and specialist_statuses. "
                "If any specialist is skipped, blocked, or needs_work, your status cannot be pass. "
                "This is a text-evidence review only; actual rendered-image inspection and technical "
                "QA remain separate mandatory gates."
            ),
        )
        final = await Runner.run(coordinator, json.dumps({
            "specialist_reports": specialist_reports,
            "known_missing_evidence": missing,
            "video_path": str(video) if video else None,
            "visual_inspection_performed": False,
            "audio_listening_performed": False,
        }, ensure_ascii=False)[:30000])
        try:
            summary = _parse_object(str(final.final_output))
        except Exception as exc:
            summary = {
                "status": "blocked", "critical_issues": ["Executive producer output was not valid JSON."],
                "warnings": [f"{type(exc).__name__}: {exc}"],
            }
        summary.update({
            "agent": "openai_executive_producer",
            "model": model,
            "runtime": "OpenAI Agents SDK",
            "specialists": specialist_reports,
            "second_brain": "brain/*.md lexical retrieval",
            "pixel_inspection": False,
            "audio_listening": False,
            "missing_evidence": missing,
        })
        if any(r.get("status") in {"blocked", "skipped", "needs_work"} for r in specialist_reports.values()):
            if summary.get("status") == "pass":
                summary["status"] = "needs_work"

        # A separate AI reviewer gets the raw evidence and prior reports, but
        # not authority to change artifacts or waive the deterministic release gate.
        auditor_model = os.getenv("OPENAI_AUDITOR_MODEL", "").strip() or model
        auditor = Agent(
            name="Independent Quality Auditor",
            model=auditor_model,
            instructions=(
                "You are a second-opinion auditor, not the executive producer. "
                "Re-evaluate the raw supplied evidence and every specialist report independently. "
                "Look for contradictions, unsupported pass claims, missing files, story continuity "
                "issues, weak evidence, and reviewers that claim capabilities they did not use. "
                "Do not merely repeat the executive producer verdict. You cannot inspect pixels or "
                "listen to audio. The local rendered-image inspector and deterministic technical QA "
                "remain mandatory. Search the second brain for the relevant project rules. "
                "Return JSON only with status (pass|needs_work|blocked), critical_issues, warnings, "
                "strengths, unsupported_claims, and required_fixes. If evidence is missing or any "
                "specialist has not passed, do not return pass."
            ),
            tools=[search_second_brain],
        )
        audit_input = {
            "raw_evidence": evidence,
            "specialist_reports": specialist_reports,
            "executive_producer_report": summary,
            "known_missing_evidence": missing,
            "pixel_inspection_performed_by_this_agent": False,
            "audio_listening_performed_by_this_agent": False,
        }
        try:
            audit_run = await Runner.run(
                auditor, json.dumps(audit_input, ensure_ascii=False)[:45000]
            )
            independent_audit = _parse_object(str(audit_run.final_output))
            if independent_audit.get("status") not in {"pass", "needs_work", "blocked"}:
                raise ValueError("independent auditor returned an invalid status")
            for key in ("critical_issues", "warnings", "strengths", "unsupported_claims", "required_fixes"):
                independent_audit.setdefault(key, [])
        except Exception as exc:
            independent_audit = {
                "status": "blocked",
                "critical_issues": ["Independent AI audit did not complete successfully."],
                "warnings": [f"{type(exc).__name__}: {exc}"],
                "strengths": [],
                "unsupported_claims": [],
                "required_fixes": ["Rerun the independent AI audit and inspect its output."],
            }
        independent_audit.update({
            "agent": "openai_independent_auditor",
            "model": auditor_model,
            "runtime": "OpenAI Agents SDK",
            "second_brain": "GBrain or Obsidian Markdown retrieval",
            "pixel_inspection": False,
            "audio_listening": False,
        })
        summary["independent_ai_auditor"] = independent_audit
        if independent_audit.get("status") != "pass" and summary.get("status") == "pass":
            summary["status"] = "needs_work"
        return summary

    try:
        return asyncio.run(execute())
    except Exception as exc:
        return {"agent": "openai_executive_producer", "status": "skipped",
                "critical_issues": [], "warnings": [f"{type(exc).__name__}: {exc}"],
                "model": model}
