from syntra_team.proposal_engine import build_patch_proposals, proposals_to_dict
from syntra_team.scanner import Finding, ScanReport


def make_report(findings):
    return ScanReport(
        repository="example/project",
        scanned_at="2026-11-29T00:00:00+00:00",
        default_branch="main",
        file_count=3,
        findings=findings,
    )


def test_missing_gitignore_creates_review_only_patch_preview():
    report = make_report([
        Finding("MISSING__GITIGNORE", "warning", ".gitignore is missing", ".gitignore")
    ])
    proposals = build_patch_proposals(report)
    assert len(proposals) == 1
    proposal = proposals[0]
    assert proposal.proposal_id == "add-generic-gitignore"
    assert proposal.path == ".gitignore"
    assert proposal.status == "proposed_not_applied"
    assert proposal.requires_human_approval is True
    assert "!.env.example" in proposal.diff
    assert "node_modules/" in proposal.diff


def test_no_matching_finding_creates_no_patch():
    report = make_report([])
    assert build_patch_proposals(report) == []


def test_proposal_response_confirms_no_github_mutations():
    report = make_report([
        Finding("MISSING__GITIGNORE", "warning", ".gitignore is missing", ".gitignore")
    ])
    response = proposals_to_dict(report)
    assert response["status"] == "review_required"
    assert response["safety"]["patches_applied"] is False
    assert response["safety"]["branch_created"] is False
    assert response["safety"]["pull_request_created"] is False
