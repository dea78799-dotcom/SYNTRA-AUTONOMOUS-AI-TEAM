# SYNTRA AUTONOMOUS AI TEAM

**Version:** 0.1.0 (zero-cost prototype mode)  
**Provider mode:** Free rule-based workflow; no API key required  
**Language:** Python 3.11+

SYNTRA Autonomous AI Team is a supervised multi-agent workflow prototype. It has one CEO coordinator and nine specialist roles: Research, Developer, Frontend, Backend, Database, Security, QA & Code Review, DevOps, and Business.

## Important: what works for free

The default `free_rules` mode does not call ChatGPT, OpenAI, Gemini, or any paid AI service. The CEO assigns template-based tasks and the specialist roles return role-specific checklists. This is an automation prototype, not nine independent reasoning models. It requires no bank account, payment card, VPS, or API key.

A future language-model adapter can be added only when a genuinely free and age-appropriate provider is available. Do not add payment details or borrow an adult's financial account to enable this project.

## Current capabilities

- FastAPI service with health and team endpoints.
- CEO task allocation to nine specialist roles.
- `POST /api/plan` creates a nine-task plan.
- `POST /api/run` creates role-specific checklists.
- GitHub Actions runs automated tests.
- No external AI calls or paid services in default mode.

## Safety boundaries

This release does not read private repositories, edit files, create pull requests, merge code, execute generated code, deploy services, make purchases, or move money. Human review is required before any repository or external action.

## Run locally

1. Install Python 3.11 or newer.
2. Create and activate a virtual environment.
3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Start the API:

   ```bash
   uvicorn syntra_team.main:app --app-dir src --reload
   ```

5. Open `http://127.0.0.1:8000/docs`.

## API endpoints

- `GET /health` — service health and active mode.
- `GET /api/team` — list the nine specialists and CEO.
- `POST /api/plan` — create a plan without executing it.
- `POST /api/run` — generate nine role-specific checklists.

Example request:

```json
{
  "goal": "Review the project architecture and suggest safe improvements",
  "repository": "dea78799-dotcom/SYNTRA-AUTONOMOUS-AI-TEAM"
}
```

## Run tests

```bash
PYTHONPATH=src pytest -q
```

## Roadmap

- v0.1.0: free workflow prototype and role-based task allocation.
- v0.2.0: read-only public GitHub repository inspection and automated report generation.
- v0.3.0: proposed patches on isolated branches, with explicit approval before pull requests.
- Later: optional free-model integration if its terms, availability, and age requirements allow it.

No revenue or fully autonomous operation is guaranteed. Any future business activity must be lawful, transparent, and supervised by a parent or guardian.
