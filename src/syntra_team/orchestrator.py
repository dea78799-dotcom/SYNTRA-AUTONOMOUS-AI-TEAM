"""Deterministic, review-only task orchestration for the free prototype."""
from dataclasses import asdict, dataclass
from .agents import AGENTS


@dataclass(frozen=True)
class RoutedTask:
    task_id: str
    title: str
    agent: str
    description: str
    priority: str
    depends_on: tuple[str, ...]
    status: str = "pending"
    requires_human_approval: bool = True


@dataclass(frozen=True)
class OrchestrationPlan:
    goal: str
    summary: str
    tasks: tuple[RoutedTask, ...]
    risks: tuple[str, ...]

    def to_dict(self) -> dict:
        data = asdict(self)
        data["tasks"] = [asdict(task) for task in self.tasks]
        return data


ROLE_RULES = {
    "frontend": ("frontend", "giao diện", "website", "web", "android", "mobile", "responsive", "design"),
    "backend": ("backend", "api", "fastapi", "server", "endpoint", "máy chủ"),
    "database": ("database", "cơ sở dữ liệu", "sql", "supabase", "sqlite", "postgres"),
    "devops": ("deploy", "deployment", "ci/cd", "github actions", "hosting", "server", "phát hành"),
    "business": ("business", "business model", "monetization", "revenue", "doanh thu", "chi phí", "kiếm tiền", "giá"),
}
AGENT_NAMES = {agent.key: agent.name for agent in AGENTS}


def _matching_roles(goal: str) -> set[str]:
    text = goal.casefold()
    selected = {"research", "developer", "security", "qa_reviewer"}
    for role, keywords in ROLE_RULES.items():
        if any(keyword in text for keyword in keywords):
            selected.add(role)
    return selected


def _ordered_roles(selected: set[str]) -> list[str]:
    stages = [
        ["research"],
        ["developer"],
        ["frontend", "backend", "database", "business"],
        ["security"],
        ["qa_reviewer"],
        ["devops"],
    ]
    return [role for stage in stages for role in stage if role in selected]


def create_orchestration_plan(
    goal: str, repository: str | None = None,
    shared_memory_context: str = ""
) -> OrchestrationPlan:
    cleaned_goal = " ".join(goal.split())
    if len(cleaned_goal) < 5:
        raise ValueError("Goal must contain at least 5 non-whitespace characters.")
    if len(cleaned_goal) > 4000:
        raise ValueError("Goal must not exceed 4000 characters.")

    memory_section = (
        f"\nShared team memory (read-only):\n{shared_memory_context[:700]}"
        if shared_memory_context else
        "\nShared team memory: no saved context yet."
    )
    roles = _ordered_roles(_matching_roles(cleaned_goal))
    tasks = []
    previous_id = None
    for index, role in enumerate(roles, start=1):
        task_id = f"task-{index:02d}-{role}"
        dependencies = (previous_id,) if previous_id else ()
        tasks.append(RoutedTask(
            task_id=task_id,
            title=f"{AGENT_NAMES[role]}: {cleaned_goal[:100]}",
            agent=role,
            description=(
                f"Goal: {cleaned_goal}\n"
                f"Repository: {repository or 'not specified'}\n"
                f"Role: {AGENT_NAMES[role]}. Produce findings, a small proposal, "
                "and verification checks. Do not modify repositories or execute code."
                f"{memory_section}"
            ),
            priority="high" if role in {"security", "qa_reviewer"} else "medium",
            depends_on=dependencies,
        ))
        previous_id = task_id

    return OrchestrationPlan(
        goal=cleaned_goal,
        summary=(
            f"Created {len(tasks)} ordered tasks for {len(roles)} specialist roles "
            "using local keyword rules. Tasks are planned, not executed."
        ),
        tasks=tuple(tasks),
        risks=(
            "Routing is deterministic keyword matching, not independent AI reasoning.",
            "Task states are an initial in-memory plan only; no persistent progress database is configured.",
            "Shared memory is attached as read-only context; tasks do not edit it automatically.",
            "No repository files are read or changed by this endpoint.",
            "Human approval is required before edits, pull requests, merges, deployments, or external actions.",
        ),
    )


def validate_task_graph(plan: OrchestrationPlan) -> bool:
    seen = set()
    for task in plan.tasks:
        if task.task_id in seen:
            return False
        if any(dependency not in seen for dependency in task.depends_on):
            return False
        if task.status != "pending" or not task.requires_human_approval:
            return False
        seen.add(task.task_id)
    return bool(plan.tasks)
