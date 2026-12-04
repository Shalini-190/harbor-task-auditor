"""Live end-to-end static audit + nop/oracle verification tests for bundled Harbor tasks."""

from __future__ import annotations

from pathlib import Path

from harbor_auditor.runner import audit_task, verify_nop_and_oracle

TASKS_ROOT = Path(__file__).resolve().parent.parent / "tasks"


def test_sqlite_wal_worker_deadlock_passes_audit_and_sanity() -> None:
    task_dir = TASKS_ROOT / "sqlite-wal-worker-deadlock"
    report = audit_task(task_dir)
    assert report.passed, f"Unexpected audit findings: {report.findings}"
    assert report.findings == []

    sanity = verify_nop_and_oracle(task_dir)
    assert sanity.nop_exit_code != 0, "nop run should fail on starter broken worker"
    assert sanity.oracle_apply_exit_code == 0, f"solve.sh failed:\n{sanity.oracle_output}"
    assert sanity.oracle_exit_code == 0, f"oracle pytest failed:\n{sanity.oracle_output}"


def test_c_parser_asan_makefile_passes_audit_and_sanity() -> None:
    task_dir = TASKS_ROOT / "c-parser-asan-makefile"
    report = audit_task(task_dir)
    assert report.passed, f"Unexpected audit findings: {report.findings}"
    assert report.findings == []

    sanity = verify_nop_and_oracle(task_dir)
    assert sanity.nop_exit_code != 0, "nop run should fail on broken C parser"
    assert sanity.oracle_apply_exit_code == 0, f"solve.sh failed:\n{sanity.oracle_output}"
    assert sanity.oracle_exit_code == 0, f"oracle pytest failed:\n{sanity.oracle_output}"
