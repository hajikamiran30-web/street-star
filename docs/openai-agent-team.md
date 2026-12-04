# OpenAI Video Agent Team and Second Brain

## Architecture

- **OpenAI Agents SDK** provides five specialist agents (story, visual direction, motion, audio/captions, retention) and an Executive Producer that integrates their reports.
- **Second brain** is the `brain/` Markdown folder. It is an Obsidian-compatible vault and includes a small deterministic lexical retrieval tool used by the OpenAI agents.
- **GBrain** can index the same notes locally for cited cross-agent retrieval.
- Existing Ollama rendered-vision inspection and deterministic ffprobe/FFmpeg QA remain separate required checks.
- An independent OpenAI Quality Auditor receives the raw evidence and specialist reports in a separate run. It cannot inspect pixels or audio and cannot waive local visual or technical checks.
- An always-on deterministic guardian (`independent_auditor.py`) cross-checks report files, evidence paths, QA booleans, and the MP4 before the release gate can pass.

The OpenAI team reviews text/JSON production evidence. It does not inspect rendered pixels, listen to audio, render video, or replace human visual review.

## Enable the optional OpenAI team in GitHub Actions

The default remains free/local and makes no OpenAI calls.

1. Add repository secret `OPENAI_API_KEY`.
2. Add repository variable `OPENAI_AGENT_TEAM=1` to explicitly enable the paid agent run.
3. Add repository variable `OPENAI_AGENT_MODEL` with a model available to the API project.
4. Optionally add `OPENAI_AUDITOR_MODEL` to use a different model for the second opinion. When omitted, the auditor uses `OPENAI_AGENT_MODEL`.
5. The workflow then installs `optional-requirements-openai.txt` and runs the team as part of the existing QA gate. If any specialist is skipped or needs work, publishing remains blocked.

API usage may incur charges. Never put the key in Git, the Obsidian vault, logs, or chat messages.

## Local setup

Install the optional SDK in your virtual environment:

```bash
python -m pip install -r optional-requirements-openai.txt
export OPENAI_API_KEY='...'
export OPENAI_AGENT_TEAM=1
export OPENAI_AGENT_MODEL='<model available to your API project>'
python free_pipeline.py
```

## Obsidian and GBrain

Open `brain/` as an Obsidian vault. For GBrain self-hosting on macOS/Linux, install Bun 1.4.4+ and run:

```bash
bash scripts/setup-second-brain.sh
```

This installs GBrain from its upstream GitHub repository (not the unrelated npm package) and imports `brain/` into a local PGLite brain without embeddings. The script runs on the machine where you execute it; it does not install GBrain into ChatGPT, GitHub Actions, or Railway.

## Limits

- OpenHuman is a separate full-stack app, not a pip dependency or a skill file. Its orchestration and media-generation design informed the role separation, but its Rust/Tauri runtime is not deployed by this change.
- OpenAI model access, image-generation providers, and GBrain embeddings depend on account/configuration and may cost money.
- No agent can guarantee exact 1:1 replication or virality. Quality must be demonstrated by rendered output and review evidence.


## Parallel execution with the three-brain coordinator

When `OPENAI_AGENT_TEAM=1`, `agent_team.py` submits this provider team to the same worker pool as the local Ollama text reviewers and the local rendered-image inspector. The OpenAI specialists do not wait for the local team to finish. After all concurrent reports return, technical media checks and the independent deterministic guardian run; neither OpenAI nor the executive producer can waive those checks.

The three lanes are: local Ollama creative review, this independent OpenAI strategy/review team, and the rendered-vision plus deterministic quality lane. Their per-run status is written to `agent_reviews/release_gate.json` under `brain_triad`.
