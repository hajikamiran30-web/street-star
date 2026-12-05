from __future__ import annotations

"""Read-only, independent CI audit for repository changes."""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECRET_PATTERNS = [
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
]
FORBIDDEN_PATH_PARTS = {".env", ".env.local", ".env.production", "id_rsa", "id_ed25519"}
FORBIDDEN_SUFFIXES = {".pem", ".p12", ".pfx", ".key"}


def changed_paths() -> list[str]:
    result = subprocess.run(
        ["git", "diff", "--name-only", "--diff-filter=ACMRT", "origin/main...HEAD"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]



def render_job_is_feature_branch_only(workflow: str) -> bool:
    """Require the expensive render job to be explicitly gated to its feature branch."""
    job = re.search(
        r"(?ms)^  full-preview-render:\n(?P<body>.*?)(?=^  [A-Za-z0-9_-]+:\s*$|\Z)",
        workflow,
    )
    if not job:
        return False
    condition = re.search(r"(?m)^    if: >-\n(?P<expr>(?:^      [^\n]*\n?)+)", job.group("body"))
    if not condition:
        return False
    normalized = " ".join(condition.group("expr").split())
    expected = (
        "needs.independent-code-audit.result == 'success' "
        "&& github.ref == 'refs/heads/feature/fluid-character-animation' "
        "&& ( (github.event_name == 'workflow_dispatch' && inputs.full_preview == true) "
        "|| (github.event_name == 'push' && contains(github.event.head_commit.message, '[render-video]')) )"
    )
    return normalized == expected



def workflow_preserves_active_render(workflow: str) -> bool:
    """Ensure a later push cannot cancel an already-running full render."""
    return re.search(r"(?m)^  cancel-in-progress:\s*false\s*$", workflow) is not None


def audit_repository() -> dict:
    findings: list[str] = []
    changed = changed_paths()

    for relative in changed:
        path = Path(relative)
        if path.name in FORBIDDEN_PATH_PARTS or path.suffix.lower() in FORBIDDEN_SUFFIXES:
            if relative != ".env.example":
                findings.append(f"Sensitive file path added or modified: {relative}")
                continue
        full_path = ROOT / path
        if not full_path.is_file():
            continue
        try:
            content = full_path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for pattern in SECRET_PATTERNS:
            if pattern.search(content):
                findings.append(f"Possible credential material found in: {relative}")
                break

    manifest_path = ROOT / "agents" / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        openai = manifest.get("openai_agent_team", {})
        if openai.get("enabled_by_default") is not False:
            findings.append("Optional OpenAI team must remain disabled by default.")
        if openai.get("api_key_env") != "OPENAI_API_KEY":
            findings.append("OpenAI API key must be read only from OPENAI_API_KEY.")
        if not manifest.get("agent_team", {}).get("independent_quality_guardian", {}).get("required"):
            findings.append("Independent quality guardian is not marked as required.")
    except Exception as exc:
        findings.append(f"Agent manifest could not be validated: {type(exc).__name__}: {exc}")

    validate_workflow = (ROOT / ".github" / "workflows" / "validate.yml").read_text(encoding="utf-8")
    if 'DRY_RUN: "1"' not in validate_workflow:
        findings.append("Validation workflow must keep DRY_RUN=1.")
    if "ENABLE_PUBLISH: \"1\"" in validate_workflow:
        findings.append("Validation workflow must never enable publishing.")

    if not render_job_is_feature_branch_only(validate_workflow):
        findings.append("Full video render must be gated to the feature branch and explicit opt-in.")
    if not workflow_preserves_active_render(validate_workflow):
        findings.append("A newer push must not cancel an active full video render.")

    report = {
        "auditor": "independent_code_audit",
        "status": "pass" if not findings else "blocked",
        "changed_files_checked": changed,
        "checks": {
            "no_obvious_secrets": not any("credential" in item.lower() or "sensitive file" in item.lower() for item in findings),
            "free_first_optional_openai_policy": not any("OpenAI" in item or "OPENAI" in item for item in findings),
            "dry_run_validation_without_publish": not any("DRY_RUN" in item or "publishing" in item for item in findings),
            "independent_video_guardian_required": not any("guardian" in item for item in findings),
        },
        "critical_issues": findings,
        "scope": "repository diff and core release-policy files; not a penetration test",
    }
    output = ROOT / "output" / "independent_code_audit.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    result = audit_repository()
    print(json.dumps(result, indent=2, ensure_ascii=False))
    sys.exit(0 if result["status"] == "pass" else 1)
