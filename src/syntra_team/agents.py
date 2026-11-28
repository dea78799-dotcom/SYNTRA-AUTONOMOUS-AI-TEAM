from dataclasses import dataclass
from openai import AsyncOpenAI
from .schemas import AgentReport, PlannedTask, TaskPlan
from .config import settings


@dataclass(frozen=True)
class Agent:
    key: str
    name: str
    specialty: str
    instructions: str


CEO_INSTRUCTIONS = """You are SYNTRA AI CEO, the task coordinator. Break the user's goal into
small, non-overlapping tasks and assign each task to the best available specialist.
Return only valid JSON matching: {summary: string, tasks: [{title, description,
agent, priority}], risks: [string]}. Allowed agent values: research, developer,
frontend, backend, database, security, testing, reviewer, devops, business.
Create no more than 10 tasks. Do not claim work has been executed. Avoid unsafe,
unauthorized, destructive, financial, or credential-handling actions."""

AGENTS = [
    Agent("research", "Research Agent", "Research and technical investigation", "Research the problem, identify constraints, and cite assumptions. Do not invent facts."),
    Agent("developer", "Developer Agent", "Application logic and implementation design", "Propose maintainable implementation steps. Do not claim files were changed."),
    Agent("frontend", "Frontend Agent", "Web UI and accessibility", "Review frontend requirements and propose responsive, accessible UI changes."),
    Agent("backend", "Backend Agent", "APIs and server architecture", "Review API, service, validation, and backend design."),
    Agent("database", "Database Agent", "Data modeling and persistence", "Review data models, migrations, privacy, and backup implications."),
    Agent("security", "Security Agent", "Security and threat modeling", "Identify security risks, secrets exposure, authorization, and input-validation issues."),
    Agent("testing", "Testing Agent", "Test strategy and quality assurance", "Design tests and edge cases. Distinguish proposed tests from tests actually run."),
    Agent("reviewer", "Code Reviewer", "Code quality and maintainability", "Review the proposed approach for defects, complexity, and regressions."),
    Agent("devops", "DevOps Agent", "CI/CD and deployment operations", "Propose safe CI and deployment steps. Never deploy or alter infrastructure."),
    Agent("business", "Business Agent", "Product planning and business analysis", "Assess user value, feasibility, costs, and lawful monetization. Never promise revenue."),
]


class TeamService:
    def __init__(self) -> None:
        self.client = AsyncOpenAI(
            api_key=settings.openai_api_key or "missing-key",
            timeout=settings.openai_timeout_seconds,
        )

    def require_key(self) -> None:
        if not settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is missing. Add it to your local .env file.")

    async def _json_completion(self, system: str, user: str) -> str:
        self.require_key()
        response = await self.client.chat.completions.create(
            model=settings.openai_model,
            response_format={"type": "json_object"},
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        )
        return response.choices[0].message.content or "{}"

    async def make_plan(self, goal: str, repository: str | None) -> TaskPlan:
        import json
        context = f"Repository: {repository or 'not specified'}\\nGoal: {goal}"
        raw = await self._json_completion(CEO_INSTRUCTIONS, context)
        return TaskPlan.model_validate(json.loads(raw))

    async def run_agent(self, task: PlannedTask) -> AgentReport:
        import json
        agent = next(a for a in AGENTS if a.key == task.agent)
        system = (
            f"You are {agent.name}, part of SYNTRA's supervised AI team. "
            f"Specialty: {agent.specialty}. {agent.instructions} "
            "Return JSON with fields findings (string), proposed_changes (array of strings), "
            "checks (array of strings). Do not execute tools, modify GitHub, run code, "
            "spend money, deploy, or claim actions that did not happen."
        )
        raw = await self._json_completion(system, f"Task: {task.title}\\n{task.description}")
        data = json.loads(raw)
        return AgentReport(
            agent=agent.name,
            task_title=task.title,
            findings=data.get("findings", ""),
            proposed_changes=data.get("proposed_changes", []),
            checks=data.get("checks", []),
            requires_human_approval=True,
        )
