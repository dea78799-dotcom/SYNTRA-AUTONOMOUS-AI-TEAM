"""Generate safe, review-only patch proposals from repository scan findings.

This module never applies patches or writes to GitHub. It only returns unified diff text.
"""
from __future__ import annotations

import difflib
from dataclasses import asdict, dataclass

from .scanner import ScanReport


@dataclass
class PatchProposal:
    proposal_id: str
    title: str
    path: str
    rationale: str
    diff: str
    status: str = "proposed_not_applied"
    requires_human_approval: bool = True


def build_patch_proposals(report: ScanReport) -> list[PatchProposal]:
    """Return only allowlisted, low-risk patch previews supported by scan findings."""
    codes = {finding.code for finding in report.findings}
    proposals: list[PatchProposal] = []

    if "MISSING__GITIGNORE" in codes:
        proposed_lines = [
            "# Local environment and secrets",
            ".env",
            ".env.*",
            "!.env.example",
            "",
            "# Python",
            "__pycache__/",
            "*.py[cod]",
            ".venv/",
            "venv/",
            ".pytest_cache/",
            ".mypy_cache/",
            "",
            "# JavaScript / Node",
            "node_modules/",
            "dist/",
            "build/",
            "",
            "# Operating system",
            ".DS_Store",
            "Thumbs.db",
        ]
        diff = "".join(
            difflib.unified_diff(
                [],
                [line + "\n" for line in proposed_lines],
                fromfile="/dev/null",
                tofile=".gitignore",
            )
        )
        proposals.append(PatchProposal(
            proposal_id="add-generic-gitignore",
            title="Add a generic .gitignore",
            path=".gitignore",
            rationale="The scanner did not find a .gitignore. This preview excludes common local environments, generated files, and environment files.",
            diff=diff,
        ))

    return proposals


def proposals_to_dict(report: ScanReport) -> dict:
    proposals = [asdict(item) for item in build_patch_proposals(report)]
    return {
        "repository": report.repository,
        "status": "review_required",
        "proposal_count": len(proposals),
        "proposals": proposals,
        "safety": {
            "patches_applied": False,
            "branch_created": False,
            "pull_request_created": False,
            "human_approval_required": True,
        },
        "note": "Only allowlisted patch previews are generated. Review and adapt every diff before applying it.",
    }
