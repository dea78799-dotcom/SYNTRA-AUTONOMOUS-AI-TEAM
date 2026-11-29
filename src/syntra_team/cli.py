"""Command-line entry point for the SYNTRA read-only repository scanner."""
import argparse
import json
from pathlib import Path

from .scanner import scan_public_repository


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only scanner for public GitHub repositories.")
    parser.add_argument("repository", help="Public GitHub repository in owner/name format")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("--output", help="Optional local output file; never writes to GitHub")
    args = parser.parse_args()

    report = scan_public_repository(args.repository)
    rendered = report.to_markdown() if args.format == "markdown" else json.dumps(report.to_dict(), indent=2)
    if args.output:
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
