from typing import Literal
from pydantic import BaseModel, Field

AgentRole = Literal[
    "research", "developer", "frontend", "backend", "database",
    "security", "testing", "reviewer", "devops", "business"
]


class TaskRequest(BaseModel):
    goal: str = Field(min_length=5, max_length=4000)
    repository: str | None = None


class PlannedTask(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    description: str = Field(min_length=5, max_length=2000)
    agent: AgentRole
    priority: Literal["low", "medium", "high"] = "medium"


class TaskPlan(BaseModel):
    summary: str
    tasks: list[PlannedTask] = Field(min_length=1, max_length=10)
    risks: list[str] = Field(default_factory=list, max_length=10)


class AgentReport(BaseModel):
    agent: str
    task_title: str
    findings: str
    proposed_changes: list[str] = Field(default_factory=list)
    checks: list[str] = Field(default_factory=list)
    requires_human_approval: bool = True


class RunResponse(BaseModel):
    plan: TaskPlan
    reports: list[AgentReport]
    status: Literal["completed", "planning_only"]
    note: str
