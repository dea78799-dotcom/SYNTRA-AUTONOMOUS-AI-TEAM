# SYNTRA AUTONOMOUS AI TEAM

**Version:** 0.1.0  
**Status:** Early prototype  
**Provider:** OpenAI API  
**Language:** Python 3.11+

SYNTRA Autonomous AI Team is a supervised multi-agent framework. One AI CEO plans work and delegates it to nine specialist agents: Research, Developer, Frontend, Backend, Database, Security, QA & Code Review, DevOps, and Business.

## Important architecture note

The team has ten agents total: one CEO plus nine specialist workers. They are role-based workers, not ten separate ChatGPT accounts. They share one configured OpenAI API connection and model. Each model call can incur API charges. ChatGPT subscriptions do not include OpenAI API credits. Keep usage limits enabled and never publish API keys.

## Current v0.1.0 capabilities

- FastAPI service with health and team endpoints.
- CEO planning endpoint: `POST /api/plan`.
- Supervised team run endpoint: `POST /api/run`.
- Nine specialist agent roles.
- Structured JSON outputs and basic tests.
- GitHub Actions test workflow.

## Safety boundaries in this release

Agents produce plans and recommendations only. They do not edit repository files, create pull requests, merge code, run generated code, deploy services, make purchases, or move money. A human must review and approve any future GitHub write or external action.

## Run locally

1. Install Python 3.11 or newer.
2. Create and activate a virtual environment.
3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Copy `.env.example` to `.env` and add your own OpenAI API key locally. Do not commit `.env`.
5. Start the API:

   ```bash
   uvicorn syntra_team.main:app --app-dir src --reload
   ```

6. Open `http://127.0.0.1:8000/docs`.

## API endpoints

- `GET /health` — service health and version.
- `GET /api/team` — list the nine specialist workers and CEO.
- `POST /api/plan` — ask the CEO to create a plan (one model call).
- `POST /api/run` — create a plan and request specialist reports (up to eleven model calls).

Example request:

```json
{
  "goal": "Review the project architecture and propose a safe v0.2.0 roadmap",
  "repository": "dea78799-dotcom/SYNTRA-AUTONOMOUS-AI-TEAM"
}
```

## Run tests

```bash
PYTHONPATH=src pytest -q
```

## Roadmap

- v0.1.0: agent roster, CEO planning, supervised reports, API and CI.
- v0.2.0: read-only GitHub repository analysis and issue drafting.
- v0.3.0: isolated branches and patch proposals with explicit approval.
- Later: review gates, budget controls, audit logs, and optional scheduled runs.

No revenue or fully autonomous operation is guaranteed. Real-world monetization requires a viable product, customer demand, and human oversight.
