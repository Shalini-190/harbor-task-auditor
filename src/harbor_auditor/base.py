"""Base check protocol and shared TOML/file helpers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from harbor_auditor.models import CheckPhase, Finding, Severity

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover
    tomllib = None  # type: ignore[assignment]


def load_toml(path: Path) -> dict[str, Any]:
    """Parse a TOML file using stdlib tomllib or a minimal fallback."""
    text = path.read_text(encoding="utf-8")
    if tomllib is not None:
        return tomllib.loads(text)
    try:
        import tomli

        return tomli.loads(text)
    except ModuleNotFoundError:
        return _minimal_toml_parse(text)


def _minimal_toml_parse(text: str) -> dict[str, Any]:
    """Parse basic TOML key/value tables when tomllib/tomli are absent."""
    root: dict[str, Any] = {}
    current: dict[str, Any] = root
    for raw_line in text.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            current = root.setdefault(section, {})
            continue
        if "=" not in line:
            continue
        key, raw_val = (part.strip() for part in line.split("=", 1))
        current[key] = _parse_toml_value(raw_val)
    return root


def _parse_toml_value(raw_val: str) -> Any:
    if raw_val.startswith('"') and raw_val.endswith('"'):
        return raw_val[1:-1]
    if raw_val.startswith("'") and raw_val.endswith("'"):
        return raw_val[1:-1]
    if raw_val.startswith("[") and raw_val.endswith("]"):
        inner = raw_val[1:-1].strip()
        if not inner:
            return []
        return [_parse_toml_value(item.strip()) for item in inner.split(",")]
    if raw_val in {"true", "false"}:
        return raw_val == "true"
    try:
        return int(raw_val) if "." not in raw_val else float(raw_val)
    except ValueError:
        return raw_val


class BaseCheck(ABC):
    """Abstract base class for modular Harbor audit checks."""

    phase: CheckPhase
    name: str

    @abstractmethod
    def run(self, task_dir: Path) -> list[Finding]:
        """Run audit check against a single Harbor task directory."""

    def make_finding(
        self,
        severity: Severity,
        code: str,
        message: str,
        file_path: Path | str | None = None,
        line: int | None = None,
    ) -> Finding:
        """Create a Finding bound to this check's metadata."""
        return Finding(
            check_name=self.name,
            phase=self.phase,
            severity=severity,
            code=code,
            message=message,
            file_path=str(file_path) if file_path is not None else None,
            line=line,
        )
