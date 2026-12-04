from __future__ import annotations
"""Evidence-backed per-agent GitHub commit statuses for KI-Town."""
import os
import requests

CONTEXTS = {
    "story_editor": "ki-town/agent/story",
    "visual_director": "ki-town/agent/storyboard",
    "motion_reviewer": "ki-town/agent/motion",
    "audio_caption_reviewer": "ki-town/agent/audio-captions",
    "rendered_visual_inspector": "ki-town/agent/vision",
    "technical_render_qa": "ki-town/agent/technical-qa",
    "independent_quality_guardian": "ki-town/agent/quality-guardian",
}

def github_state(status: str) -> str:
    return {"pending":"pending","pass":"success","needs_work":"failure","blocked":"error"}.get(status,"error")

def publish_agent_status(role, status, description, target_url=None, environ=None, post=None):
    """Publish one allowlisted status; network failure must never weaken the release gate."""
    context=CONTEXTS.get(role)
    env=os.environ if environ is None else environ
    token=env.get("GH_TOKEN","").strip()
    repository=env.get("GITHUB_REPOSITORY","").strip()
    sha=env.get("GITHUB_SHA","").strip()
    if not context or not token or "/" not in repository or len(sha)<7 or any(c.isspace() for c in repository+sha):
        return False
    run_id=env.get("GITHUB_RUN_ID","").strip()
    if target_url is None and run_id:
        target_url="https://github.com/"+repository+"/actions/runs/"+run_id
    payload={"state":github_state(status),"context":context,"description":(description or status)[:140]}
    if target_url:
        payload["target_url"]=target_url
    sender=post or requests.post
    try:
        response=sender("https://api.github.com/repos/"+repository+"/statuses/"+sha,
            headers={"Accept":"application/vnd.github+json","Authorization":"Bearer "+token,
                     "X-GitHub-Api-Version":"2022-11-28"},
            json=payload,timeout=(5,15))
        response.raise_for_status()
        return True
    except requests.RequestException:
        return False
