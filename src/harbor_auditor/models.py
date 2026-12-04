"""Domain models for Harbor task auditing."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class CheckPhase(str, Enum):
    """Execution phase of an audit check."""

    STRUCTURE = "structure"
    ENVIRONMENT = "environment"
    GRADER_AST = "grader_ast"
    SANITY = "sanity"


class Severity(str, Enum):
    """Severity level of an audit finding."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


@dataclass(frozen=True)
class Finding:
    """Single audit finding emitted by a check."""

    check_name: str
    phase: CheckPhase
    severity: Severity
    code: str
    message: str
    file_path: str | None = None
    line: int | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize finding into a JSON-compatible dictionary."""
        data = asdict(self)
        data["phase"] = self.phase.value
        data["severity"] = self.severity.value
        return data


@dataclass
class AuditReport:
    """Aggregated audit report for one Harbor task directory."""

    task_name: str
    task_path: Path
    findings: list[Finding] = field(default_factory=list)

    @property
    def errors(self) -> list[Finding]:
        """Return blocking error findings."""
        return [f for f in self.findings if f.severity == Severity.ERROR]

    @property
    def warnings(self) -> list[Finding]:
        """Return non-blocking warning findings."""
        return [f for f in self.findings if f.severity == Severity.WARNING]

    @property
    def passed(self) -> bool:
        """Task passes static audit when zero blocking errors are present."""
        return len(self.errors) == 0

    def to_dict(self) -> dict[str, Any]:
        """Serialize full report to JSON-compatible dictionary."""
        return {
            "task_name": self.task_name,
            "task_path": str(self.task_path),
            "passed": self.passed,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "findings": [f.to_dict() for f in self.findings],
        }
