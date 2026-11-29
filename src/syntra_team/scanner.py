"""Read-only scanner for public GitHub repositories.

Only calls GitHub's public repository contents/tree API. It never writes to GitHub.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Callable


@dataclass
class Finding:
    code: str
    severity: str
    message: str
    path: str | None = None


@dataclass
class ScanReport:
    repository: str
    scanned_at: str
    default_branch: str
    file_count: int
    findings: list[Finding]

    def to_dict(self) -> dict:
        data = asdict(self)
        data["findings"] = [asdict(item) for item in self.findings]
        data["summary"] = {
            "critical": sum(f.severity == "critical" for f in self.findings),
            "warning": sum(f.severity == "warning" for f in self.findings),
            "info": sum(f.severity == "info" for f in self.findings),
        }
        return data

    def to_markdown(self) -> str:
        data = self.to_dict()
        lines = [
            f"# Repository scan: {self.repository}",
            "",
            f"- Scanned at: {self.scanned_at}",
            f"- Default branch: {self.default_branch}",
            f"- Files discovered: {self.file_count}",
            f"- Findings: {len(self.findings)}",
            "",
            "## Summary",
            f"- Critical: {data['summary']['critical']}",
            f"- Warning: {data['summary']['warning']}",
            f"- Info: {data['summary']['info']}",
            "",
            "## Findings",
        ]
        if not self.findings:
            lines.append("No findings from the configured checks.")
        for finding in self.findings:
            location = f" ({finding.path})" if finding.path else ""
            lines.append(f"- **{finding.severity.upper()} — {finding.code}**{location}: {finding.message}")
        lines += [
            "",
            "> This is a heuristic read-only scan, not a security audit. Findings require human review.",
        ]
        return "\n".join(lines)


def _github_get(url: str) -> dict:
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "SYNTRA-Autonomous-Repository-Scanner",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise ValueError("Repository or branch not found, or repository is not public.") from exc
        if exc.code == 403:
            raise ValueError("GitHub API rate limit or access restriction reached. Try again later.") from exc
        raise ValueError(f"GitHub API returned HTTP {exc.code}.") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise ValueError("Could not reach GitHub. Check the network and try again.") from exc


def scan_public_repository(repository: str, get_json: Callable[[str], dict] = _github_get) -> ScanReport:
    """Inspect one public owner/repository using read-only GitHub API requests."""
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}", repository):
        raise ValueError("Repository must use the owner/name format.")
    owner, name = repository.split("/", 1)
    base = f"https://api.github.com/repos/{owner}/{name}"
    metadata = get_json(base)
    if metadata.get("private", False):
        raise ValueError("Private repositories are not supported by this scanner.")
    branch = metadata.get("default_branch") or "main"
    tree = get_json(f"{base}/git/trees/{branch}?recursive=1")
    if tree.get("truncated"):
        raise ValueError("Repository tree is too large for a complete scan.")
    paths = {
        item.get("path", "")
        for item in tree.get("tree", [])
        if item.get("type") == "blob"
    }
    findings: list[Finding] = []

    checks = [
        ("README.md", "warning", "README.md is missing; add project purpose and setup instructions."),
        (".gitignore", "warning", ".gitignore is missing; review whether generated or local files could be committed."),
        ("LICENSE", "info", "No LICENSE file found; clarify how others may use the project."),
    ]
    for path, severity, message in checks:
        if path not in paths:
            findings.append(Finding(f"MISSING_{path.upper().replace('.', '_')}", severity, message, path))

    if not any(p.startswith(".github/workflows/") and p.endswith((".yml", ".yaml")) for p in paths):
        findings.append(Finding("NO_CI_WORKFLOW", "warning", "No GitHub Actions workflow was found. Consider adding automated checks."))

    if not any(p.startswith(("tests/", "test/")) or p.endswith(("_test.py", ".spec.js", ".test.js")) for p in paths):
        findings.append(Finding("NO_TESTS_DETECTED", "warning", "No conventional test files or test directory were detected."))

    for path in sorted(paths):
        lower = path.lower()
        basename = lower.rsplit("/", 1)[-1]
        if basename == ".env" or (basename.startswith(".env.") and basename not in {".env.example", ".env.sample", ".env.template"}):
            findings.append(Finding("ENV_FILE_TRACKED", "critical", "An environment file name appears in the repository tree. Verify it contains no secrets and remove it from version control if needed.", path))
        if basename in {"id_rsa", "id_ed25519", "private_key.pem"}:
            findings.append(Finding("PRIVATE_KEY_FILENAME", "critical", "A filename commonly associated with a private key was detected. Do not expose or print its contents.", path))

    return ScanReport(
        repository=repository,
        scanned_at=datetime.now(timezone.utc).isoformat(),
        default_branch=branch,
        file_count=len(paths),
        findings=findings,
    )
