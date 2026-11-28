from fastapi import FastAPI, HTTPException
from . import __version__
from .agents import AGENTS, TeamService
from .schemas import TaskRequest, RunResponse

app = FastAPI(
    title="SYNTRA Autonomous AI Team",
    version=__version__,
    description="A supervised multi-agent team powered by the OpenAI API.",
)
service = TeamService()


@app.get("/health")
async def health():
    return {"status": "ok", "version": __version__}


@app.get("/api/team")
async def team():
    return {
        "ceo": "SYNTRA AI CEO",
        "agents": [{"id": a.key, "name": a.name, "specialty": a.specialty} for a in AGENTS],
        "total_agents": len(AGENTS) + 1,
    }


@app.post("/api/plan", response_model=RunResponse)
async def plan_only(request: TaskRequest):
    try:
        plan = await service.make_plan(request.goal, request.repository)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Planning failed: {type(exc).__name__}") from exc
    return RunResponse(
        plan=plan, reports=[], status="planning_only",
        note="Plan only. No agent execution or GitHub changes were performed.",
    )


@app.post("/api/run", response_model=RunResponse)
async def run_team(request: TaskRequest):
    try:
        plan = await service.make_plan(request.goal, request.repository)
        reports = []
        # Sequential execution keeps the first release predictable and limits API usage.
        for task in plan.tasks[:10]:
            reports.append(await service.run_agent(task))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Team run failed: {type(exc).__name__}") from exc
    return RunResponse(
        plan=plan, reports=reports, status="completed",
        note="Agents produced recommendations only. No GitHub files, issues, PRs, deployments, or payments were changed.",
    )
