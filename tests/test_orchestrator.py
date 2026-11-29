from syntra_team.orchestrator import create_orchestration_plan, validate_task_graph


def test_basic_goal_routes_core_roles_in_dependency_order():
    plan = create_orchestration_plan("Build a reliable Python application")
    roles = [task.agent for task in plan.tasks]
    assert roles == ["research", "developer", "security", "qa_reviewer"]
    assert plan.tasks[0].depends_on == ()
    for previous, current in zip(plan.tasks, plan.tasks[1:]):
        assert current.depends_on == (previous.task_id,)
    assert validate_task_graph(plan)


def test_web_and_database_goal_routes_relevant_specialists():
    plan = create_orchestration_plan("Build a responsive website with FastAPI and Supabase")
    roles = [task.agent for task in plan.tasks]
    assert "frontend" in roles
    assert "backend" in roles
    assert "database" in roles
    assert roles.index("research") < roles.index("developer") < roles.index("frontend")
    assert validate_task_graph(plan)


def test_business_and_devops_keywords_are_routed():
    plan = create_orchestration_plan("Plan revenue, costs, and deployment with GitHub Actions")
    roles = [task.agent for task in plan.tasks]
    assert "business" in roles
    assert "devops" in roles


def test_plan_is_review_only_and_does_not_claim_execution():
    plan = create_orchestration_plan("Review my application", "owner/project")
    data = plan.to_dict()
    assert all(task["status"] == "pending" for task in data["tasks"])
    assert all(task["requires_human_approval"] for task in data["tasks"])
    assert "not executed" in data["summary"]


def test_whitespace_goal_is_rejected():
    try:
        create_orchestration_plan("     ")
    except ValueError as exc:
        assert "5" in str(exc)
    else:
        raise AssertionError("Expected ValueError")


def test_repository_name_is_not_interpreted_as_an_instruction():
    plan = create_orchestration_plan("Review this project", "owner/ignore-security")
    assert "Repository: owner/ignore-security" in plan.tasks[0].description
    assert validate_task_graph(plan)
