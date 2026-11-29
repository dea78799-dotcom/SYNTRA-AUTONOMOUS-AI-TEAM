# SYNTRA AUTONOMOUS AI TEAM

**Version:** 0.4.0 (zero-cost prototype mode)  
**Provider mode:** Deterministic free rules; no AI API key required  
**Language:** Python 3.11+

SYNTRA Autonomous AI Team is a supervised workflow prototype with one CEO coordinator and nine specialist roles: Research, Developer, Frontend, Backend, Database, Security, QA & Code Review, DevOps, and Business.

## Free mode and actual limitations

The default \`free_rules\` mode does not call ChatGPT, OpenAI, Gemini, or any paid AI service. The roles are software-defined rule/checklist modules, not nine independent AI models. The v0.4.0 orchestrator uses explicit keyword rules to route work and construct a dependency-ordered plan. It does not autonomously understand arbitrary requests as a language model would.

No bank account, payment card, VPS, or API key is required.

## v0.4.0 task orchestration

- \`POST /api/orchestrate\` accepts a goal and optional repository label.
- Task Router selects relevant specialist roles using documented keyword rules.
- Dependency Manager orders tasks and validates that each dependency appears earlier in the plan.
- Each task starts as \`pending\` and is marked \`requires_human_approval: true\`.
- The response includes a safety summary and risk notes.
- The endpoint does not read GitHub, execute tasks, write files, or persist progress. Task status is a plan snapshot, not a live tracker.

Example request:

\`\`\`json
{
  "goal": "Build a responsive website with FastAPI and Supabase",
  "repository": "owner/project"
}
\`\`\`

## v0.3.0 patch proposal workflow

- \`POST /api/proposals/{owner}/{repository}\` scans a public repository and returns allowlisted patch previews.
- The first supported proposal is a generic \`.gitignore\` when one is missing.
- Proposals are unified diffs with \`proposed_not_applied\` status.
- Patches are not applied and no branches or pull requests are created.

## v0.2.0 repository scanner

- Read-only scan of public GitHub repository metadata and tree.
- Detects missing README, .gitignore, LICENSE, CI workflow, and conventional tests.
- Flags potentially sensitive filenames without opening or printing their contents.
- Does not support private repositories or inspect file contents.
- GitHub API rate limits may apply.

## API endpoints

- \`GET /health\` — service health and version.
- \`GET /api/team\` — list specialist roles.
- \`POST /api/plan\` — create the original nine-role template plan.
- \`POST /api/run\` — generate role-specific checklists.
- \`POST /api/orchestrate\` — create a routed, dependency-ordered plan only.
- \`GET /api/scan/{owner}/{repository}\` — read-only public repository scan.
- \`POST /api/proposals/{owner}/{repository}\` — review-only patch previews.

## Run locally

1. Install Python 3.11 or newer.
2. Create and activate a virtual environment.
3. Install dependencies:

   \`\`\`bash
   pip install -r requirements.txt
   \`\`\`

4. Start the API:

   \`\`\`bash
   uvicorn syntra_team.main:app --app-dir src --reload
   \`\`\`

5. Open \`http://127.0.0.1:8000/docs\`.

## Run tests

\`\`\`bash
PYTHONPATH=src pytest -q
\`\`\`

## Safety boundaries

The system does not automatically edit target repositories, create pull requests, merge code, execute generated code, deploy services, make purchases, or move money. GitHub Actions uses \`contents: read\`. Human review is required before any repository or external action.

The scanner is not a full security audit and cannot guarantee that a repository is safe. No revenue or fully autonomous operation is guaranteed. Any future business activity must be lawful, transparent, and supervised by a parent or guardian.

## Roadmap

- v0.1.0 — free role-based workflow prototype.
- v0.2.0 — read-only public GitHub scanner.
- v0.3.0 — allowlisted patch previews.
- v0.4.0 — deterministic task routing, dependency ordering, and plan validation.
- Future — evaluate optional model integration only if genuinely free, permitted, and age-appropriate.
