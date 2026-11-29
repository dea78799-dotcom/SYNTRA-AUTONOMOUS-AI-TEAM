from dataclasses import dataclass
from .schemas import AgentReport, PlannedTask, TaskPlan
from .config import settings


@dataclass(frozen=True)
class Agent:
    key: str
    name: str
    specialty: str
    instructions: str


AGENTS = [
    Agent("research", "Research Agent", "Research and technical investigation", "Identify facts to verify, constraints, and unknowns."),
    Agent("developer", "Developer Agent", "Application logic and implementation", "Break implementation into small, maintainable code changes."),
    Agent("frontend", "Frontend Agent", "Web UI and accessibility", "Review responsive layout, usability, and accessibility."),
    Agent("backend", "Backend Agent", "APIs and server architecture", "Review endpoints, validation, and backend boundaries."),
    Agent("database", "Database Agent", "Data modeling and persistence", "Review data structures, persistence, and data-loss risks."),
    Agent("security", "Security Agent", "Security and threat modeling", "Check permissions, secrets, input validation, and privacy."),
    Agent("qa_reviewer", "QA & Code Reviewer Agent", "Testing and code review", "Propose tests and inspect changes for likely regressions."),
    Agent("devops", "DevOps Agent", "CI/CD and deployment operations", "Review CI, reproducibility, and safe deployment practices."),
    Agent("business", "Business Agent", "Product and business analysis", "Assess user value, feasibility, costs, and lawful monetization."),
]


class TeamService:
    """Zero-cost rule-based prototype; no external model calls are made."""

    @property
    def mode(self) -> str:
        return "free_rules"

    async def make_plan(
        self, goal: str, repository: str | None,
        shared_memory_context: str = ""
    ) -> TaskPlan:
        tasks = []
        memory_section = (
            f"\n\nShared team memory (read-only):\n{shared_memory_context[:700]}"
            if shared_memory_context else
            "\n\nShared team memory: no saved context yet."
        )
        for agent in AGENTS:
            tasks.append(PlannedTask(
                title=f"{agent.name}: analyze the goal",
                description=(
                    f"Goal: {goal}\nRepository: {repository or 'not specified'}\n"
                    f"Specialty: {agent.specialty}. Provide a checklist of what should be inspected "
                    "and a safe proposed next step. Do not claim to have changed files."
                    f"{memory_section}"
                )[:2000],
                agent=agent.key,
                priority="high" if agent.key in {"security", "qa_reviewer"} else "medium",
            ))
        return TaskPlan(
            summary="Free prototype plan: the CEO assigned one analysis task to each specialist role. Shared memory context is attached to every role.",
            tasks=tasks,
            risks=[
                "Free rules mode does not use a language model; its task allocation is template-based.",
                "Shared memory is read-only during planning; repository changes, merges, deployments, and payments require separate human approval.",
            ],
        )

    async def run_agent(self, task: PlannedTask) -> AgentReport:
        agent = next(a for a in AGENTS if a.key == task.agent)
        return AgentReport(
            agent=agent.name,
            task_title=task.title,
            findings=(
                f"{agent.specialty}: this free prototype created a role-specific checklist. "
                "It has not independently inspected repository contents or executed code."
            ),
            proposed_changes=[
                f"Inspect the relevant project files for: {agent.specialty.lower()}.",
                "Write a small proposal with expected impact and possible regressions.",
            ],
            checks=[
                "Confirm the relevant files and current behavior before editing.",
                "Run the project test suite after any approved change.",
            ],
            requires_human_approval=True,
        )
