# SYNTRA AUTONOMOUS AI TEAM

**Version:** 0.3.0 (zero-cost prototype mode)  
**Provider mode:** Free rule-based workflow; no AI API key required  
**Language:** Python 3.11+

SYNTRA Autonomous AI Team is a supervised multi-agent workflow prototype. It has one CEO coordinator and nine specialist roles: Research, Developer, Frontend, Backend, Database, Security, QA & Code Review, DevOps, and Business.

## What works for free

The default `free_rules` mode does not call ChatGPT, OpenAI, Gemini, or any paid AI service. The CEO assigns template-based tasks and specialist roles return role-specific checklists. This is an automation prototype, not nine independent reasoning models. It requires no bank account, payment card, VPS, or API key.

A future language-model adapter can be considered only if a genuinely free and age-appropriate provider is available. Do not add payment details or borrow an adult's financial account to enable this project.

## v0.2.0 capabilities

- FastAPI service with health and team endpoints.
- CEO task allocation to nine specialist roles.
- `POST /api/plan` creates a nine-task plan.
- `POST /api/run` creates nine role-specific checklists.
- Read-only scanner for public GitHub repositories.
- Detects missing README, .gitignore, LICENSE, CI workflow, and conventional tests.
- Flags potentially sensitive filenames such as tracked `.env` files and common private-key filenames without opening or printing their contents.
- Scheduled GitHub Actions scan of this repository (daily) and manual workflow dispatch.
- JSON and Markdown scan report formats; optional output file is local only.
- Automated tests run in GitHub Actions.

## v0.3.0 patch proposal workflow\n\n- `POST /api/proposals/{owner}/{repository}` scans a public repository and returns allowlisted patch previews.\n- The first supported proposal is a generic `.gitignore` when one is missing.\n- Proposals are unified diffs with `proposed_not_applied` status.\n- This version does not apply patches, create branches, create pull requests, or merge changes. Review the diff and adapt it before any manual use.\n\n## Important scanner limits

The scanner uses GitHub's public read-only API and does not support private repositories. It checks repository structure and filenames only; it does not inspect file contents, prove that secrets are present, perform a full vulnerability audit, or guarantee that a project is safe. GitHub API rate limits may apply.

## Safety boundaries

This release does not automatically edit target repositories, create pull requests, merge code, execute generated code, deploy services, make purchases, or move money. The scheduled workflow has `contents: read` permission. Human review is required before any repository or external action.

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

## Run the repository scanner

Scan a public repository:

```bash
PYTHONPATH=src python -m syntra_team.cli owner/repository
```

Output JSON:

```bash
PYTHONPATH=src python -m syntra_team.cli owner/repository --format json
```

Save a local Markdown report:

```bash
PYTHONPATH=src python -m syntra_team.cli owner/repository --output scan-report.md
```

The scanner only reads public GitHub metadata and the repository tree. It never writes to GitHub.

## API endpoints

- `GET /health` — service health and active mode.
- `GET /api/team` — list the nine specialists and CEO.
- `POST /api/plan` — create a plan without executing it.
- `POST /api/run` — generate nine role-specific checklists.\n- `POST /api/proposals/{owner}/{repository}` — generate review-only patch previews.

## Run tests

```bash
PYTHONPATH=src pytest -q
```

## Roadmap

- v0.1.0: free workflow prototype and role-based task allocation.
- v0.2.0: read-only public GitHub repository inspection and automated report generation.
- v0.3.0: allowlisted patch previews with human review; no automatic application.
- Later: optional free-model integration if its terms, availability, and age requirements allow it.

No revenue or fully autonomous operation is guaranteed. Any future business activity must be lawful, transparent, and supervised by a parent or guardian.
