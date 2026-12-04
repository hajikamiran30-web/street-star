from __future__ import annotations

"""Independent, deterministic cross-check of the video review team's claims.

This module deliberately does not trust the coordinator's release_allowed flag.
It re-reads report structure, required reviewer statuses, visual evidence paths,
technical check results, and the actual MP4 file before it can return pass.
"""

from pathlib import Path
from typing import Any


def audit_reviews(
    reports: dict[str, dict[str, Any]],
    required_roles: set[str],
    work: Path,
    video: Path,
) -> dict[str, Any]:
    findings: list[str] = []
    checked: list[str] = []

    for role in sorted(required_roles):
        report = reports.get(role)
        if not isinstance(report, dict):
            findings.append(f"Required report is missing or invalid: {role}")
            continue
        checked.append(role)
        if report.get("status") != "pass":
            findings.append(f"{role} did not pass (status={report.get('status')!r}).")
        critical = report.get("critical_issues", [])
        if not isinstance(critical, list):
            findings.append(f"{role} has an invalid critical_issues field.")
        elif critical:
            findings.append(f"{role} reported {len(critical)} critical issue(s).")

    visual = reports.get("rendered_visual_inspector", {})
    if visual.get("pixel_inspection") is not True:
        findings.append("Rendered visual review did not prove actual pixel inspection.")
    visual_files = visual.get("evidence_files", [])
    if not isinstance(visual_files, list) or not visual_files:
        findings.append("Rendered visual review did not list its image evidence.")
    else:
        for relative in visual_files:
            path = work / str(relative)
            if not path.is_file() or path.stat().st_size <= 0:
                findings.append(f"Visual evidence is missing or empty: {relative}")

    technical = reports.get("technical_render_qa", {})
    checks = technical.get("checks")
    if not isinstance(checks, dict) or not checks:
        findings.append("Technical QA did not provide a checks object.")
    else:
        failed = sorted(name for name, result in checks.items() if result is not True)
        if failed:
            findings.append("Technical QA has failed checks: " + ", ".join(failed))

    if not video.is_file() or video.stat().st_size <= 0:
        findings.append("The final MP4 is missing or empty at independent-audit time.")

    return {
        "agent": "independent_quality_guardian",
        "status": "pass" if not findings else "blocked",
        "independent": True,
        "method": "deterministic cross-check; does not reuse the coordinator's verdict",
        "checked_required_roles": checked,
        "checks": {
            "all_required_reports_present_and_pass": not any(
                item.startswith("Required report") or "did not pass" in item
                for item in findings
            ),
            "no_reported_critical_issues": not any("critical_issues" in item or "critical issue(s)" in item for item in findings),
            "actual_visual_evidence_present": not any(
                "pixel inspection" in item.lower() or "visual evidence" in item.lower()
                for item in findings
            ),
            "technical_checks_all_pass": not any("Technical QA" in item for item in findings),
            "final_video_present": video.is_file() and video.stat().st_size > 0,
        },
        "critical_issues": findings,
        "warnings": [],
    }
