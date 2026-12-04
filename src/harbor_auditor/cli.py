"""CLI entry point for harbor-task-auditor."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from harbor_auditor.models import AuditReport
from harbor_auditor.runner import audit_directory, audit_task, verify_nop_and_oracle


def _print_report(report: AuditReport) -> None:
    status = "PASS" if report.passed else "FAIL"
    print(
        f"[{status}] {report.task_name} "
        f"(errors={len(report.errors)}, warnings={len(report.warnings)})"
    )
    for finding in report.findings:
        loc = ""
        if finding.file_path:
            loc = Path(finding.file_path).name
            if finding.line is not None:
                loc = f"{loc}:{finding.line}"
            loc = f" ({loc})"
        print(
            f"  - [{finding.severity.value.upper()}] "
            f"[{finding.phase.value}] {finding.code}{loc}: {finding.message}"
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="harbor-audit",
        description="Audit Harbor-format benchmark tasks and verify nop vs oracle sanity.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    audit_cmd = sub.add_parser("audit", help="Run static structure, env, and AST grader checks.")
    audit_cmd.add_argument("target", type=Path, help="Path to a task folder or tasks root.")
    audit_cmd.add_argument(
        "--single",
        action="store_true",
        help="Treat target as a single task folder rather than a directory of tasks.",
    )
    audit_cmd.add_argument("--json", action="store_true", help="Emit JSON output.")

    verify_cmd = sub.add_parser(
        "verify",
        help="Run static audit plus live nop (0%%) and oracle (100%%) verification.",
    )
    verify_cmd.add_argument("target", type=Path, help="Path to a single Harbor task directory.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "audit":
        if args.single or (args.target / "task.toml").is_file():
            reports = [audit_task(args.target)]
        else:
            reports = audit_directory(args.target)

        if args.json:
            print(json.dumps([r.to_dict() for r in reports], indent=2))
        else:
            for report in reports:
                _print_report(report)
        return 0 if all(r.passed for r in reports) else 1

    if args.command == "verify":
        report = audit_task(args.target)
        _print_report(report)
        if not report.passed:
            return 1
        sanity = verify_nop_and_oracle(args.target)
        status = "PASS" if sanity.passed else "FAIL"
        print(
            f"[{status}] sanity({sanity.task_name}): "
            f"nop_exit={sanity.nop_exit_code}, "
            f"oracle_apply_exit={sanity.oracle_apply_exit_code}, "
            f"oracle_exit={sanity.oracle_exit_code}"
        )
        return 0 if sanity.passed else 1

    return 2


if __name__ == "__main__":
    sys.exit(main())
