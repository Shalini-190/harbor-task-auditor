"""Audit orchestration and live nop/oracle verification runner."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from harbor_auditor.base import BaseCheck
from harbor_auditor.checks import (
    EnvironmentPitfallCheck,
    GraderAstCheck,
    HarborStructureCheck,
)
from harbor_auditor.models import AuditReport

DEFAULT_CHECKS: tuple[BaseCheck, ...] = (
    HarborStructureCheck(),
    EnvironmentPitfallCheck(),
    GraderAstCheck(),
)


@dataclass(frozen=True)
class SanityResult:
    """Result of executing nop (unsolved) and oracle (solved) sanity runs."""

    task_name: str
    nop_exit_code: int
    oracle_apply_exit_code: int
    oracle_exit_code: int
    nop_output: str
    oracle_output: str

    @property
    def passed(self) -> bool:
        """Sanity check passes iff nop fails (!=0) and oracle passes (==0)."""
        return (
            self.nop_exit_code != 0
            and self.oracle_apply_exit_code == 0
            and self.oracle_exit_code == 0
        )


def audit_task(
    task_dir: Path,
    checks: tuple[BaseCheck, ...] = DEFAULT_CHECKS,
) -> AuditReport:
    """Run all static Harbor audit checks against one task directory."""
    resolved = task_dir.resolve()
    report = AuditReport(task_name=resolved.name, task_path=resolved)
    for check in checks:
        report.findings.extend(check.run(resolved))
    return report


def audit_directory(
    tasks_root: Path,
    checks: tuple[BaseCheck, ...] = DEFAULT_CHECKS,
) -> list[AuditReport]:
    """Audit every immediate subdirectory inside a Harbor tasks root."""
    root = tasks_root.resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Tasks directory not found: {root}")
    reports: list[AuditReport] = []
    for entry in sorted(root.iterdir()):
        if entry.is_dir() and not entry.name.startswith("."):
            reports.append(audit_task(entry, checks=checks))
    return reports


def find_bash_executable() -> str | None:
    """Locate a working bash executable on Windows or POSIX."""
    for candidate in (
        r"D:\Git\bin\bash.exe",
        r"C:\Program Files\Git\bin\bash.exe",
        shutil.which("bash"),
    ):
        if candidate and Path(candidate).is_file():
            return str(candidate)
    return None


def verify_nop_and_oracle(task_dir: Path, bash_exe: str | None = None) -> SanityResult:
    """Execute live nop (expects fail) and oracle solve.sh (expects pass) locally."""
    resolved = task_dir.resolve()
    app_src = resolved / "environment" / "app"
    solve_sh = resolved / "solution" / "solve.sh"
    tests_dir = resolved / "tests"
    test_py = sorted(tests_dir.glob("test_*.py"))
    if not app_src.is_dir():
        raise FileNotFoundError(f"Missing starter app directory: {app_src}")
    if not solve_sh.is_file():
        raise FileNotFoundError(f"Missing oracle script: {solve_sh}")
    if not test_py:
        raise FileNotFoundError(f"Missing pytest suite in: {tests_dir}")

    bash_bin = bash_exe or find_bash_executable()
    if bash_bin is None:
        raise RuntimeError("No bash executable found to execute solution/solve.sh")

    with tempfile.TemporaryDirectory(prefix=f"harbor_{resolved.name}_") as tmp:
        work_app = Path(tmp) / "app"
        shutil.copytree(app_src, work_app)
        work_tests = Path(tmp) / "tests"
        shutil.copytree(tests_dir, work_tests)

        env = os.environ.copy()
        env["APP_DIR"] = str(work_app)

        # 1. Nop run: tests MUST fail on unmodified starter code
        nop_proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", str(work_tests)],
            cwd=str(work_app),
            env=env,
            capture_output=True,
            text=True,
            timeout=90,
        )

        # 2. Oracle run: apply solution/solve.sh inside isolated work_app
        solve_text = solve_sh.read_text(encoding="utf-8").replace("\r\n", "\n")
        temp_solve = work_app / "_oracle_solve.sh"
        temp_solve.write_bytes(solve_text.encode("utf-8"))

        apply_proc = subprocess.run(
            [bash_bin, "./_oracle_solve.sh"],
            cwd=str(work_app),
            env=env,
            capture_output=True,
            text=True,
            timeout=90,
        )
        temp_solve.unlink(missing_ok=True)

        # 3. Oracle test verification: tests MUST pass 100%
        oracle_proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", str(work_tests)],
            cwd=str(work_app),
            env=env,
            capture_output=True,
            text=True,
            timeout=90,
        )

        return SanityResult(
            task_name=resolved.name,
            nop_exit_code=nop_proc.returncode,
            oracle_apply_exit_code=apply_proc.returncode,
            oracle_exit_code=oracle_proc.returncode,
            nop_output=(nop_proc.stdout + "\n" + nop_proc.stderr).strip(),
            oracle_output=(
                apply_proc.stdout
                + "\n"
                + apply_proc.stderr
                + "\n"
                + oracle_proc.stdout
                + "\n"
                + oracle_proc.stderr
            ).strip(),
        )
