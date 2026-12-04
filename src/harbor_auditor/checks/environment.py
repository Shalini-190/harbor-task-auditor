"""Checks for Harbor / pw-harness Dockerfile, compose, and shell script pitfalls."""

from __future__ import annotations

import re
from pathlib import Path

from harbor_auditor.base import BaseCheck
from harbor_auditor.models import CheckPhase, Finding, Severity


class EnvironmentPitfallCheck(BaseCheck):
    """Detect Harbor harness pitfalls (Docker collisions, exec pytest, pipx PATH, CRLF, leaks)."""

    phase = CheckPhase.ENVIRONMENT
    name = "environment_pitfalls"

    def run(self, task_dir: Path) -> list[Finding]:
        findings: list[Finding] = []

        for compose_name in (
            "docker-compose.yaml",
            "docker-compose.yml",
            "environment/docker-compose.yaml",
            "environment/docker-compose.yml",
        ):
            compose_path = task_dir / compose_name
            if compose_path.is_file():
                findings.append(
                    self.make_finding(
                        Severity.ERROR,
                        "CUSTOM_DOCKER_COMPOSE",
                        (
                            f"Found {compose_name}: custom docker-compose files "
                            "conflict with Harbor harness."
                        ),
                        file_path=compose_path,
                    )
                )

        self._check_dockerfile(task_dir / "environment/Dockerfile", findings)
        self._check_shell_script(
            task_dir / "solution/solve.sh", is_test_runner=False, findings=findings
        )
        self._check_shell_script(
            task_dir / "tests/test.sh", is_test_runner=True, findings=findings
        )
        return findings

    def _check_dockerfile(self, dockerfile: Path, findings: list[Finding]) -> None:
        if not dockerfile.is_file():
            return
        lines = dockerfile.read_text(encoding="utf-8", errors="replace").splitlines()
        for idx, line in enumerate(lines, start=1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue

            # Pitfall: /tests directory in Dockerfile collapses with Harbor's /tests mount
            if re.search(r"(?:^|\s)/tests(?:/|\s|$)", stripped) and not stripped.startswith("#"):
                findings.append(
                    self.make_finding(
                        Severity.ERROR,
                        "DOCKER_TESTS_COLLISION",
                        (
                            "Dockerfile references `/tests`, which collides with "
                            "Harbor's mounted `/tests` volume."
                        ),
                        file_path=dockerfile,
                        line=idx,
                    )
                )

            # Pitfall: RUN pipx ensurepath stops working across non-interactive layers
            if re.search(r"pipx\s+ensurepath", stripped):
                findings.append(
                    self.make_finding(
                        Severity.ERROR,
                        "DOCKER_PIPX_ENSUREPATH",
                        (
                            "`RUN pipx ensurepath` breaks PATH availability in Harbor "
                            "containers; use explicit `/root/.local/bin` or a venv."
                        ),
                        file_path=dockerfile,
                        line=idx,
                    )
                )

            # Security/Leak check: never copy solution files into container image
            if re.search(r"^(?:COPY|ADD)\s+.*(?:solution|solve\.sh)", stripped, re.IGNORECASE):
                findings.append(
                    self.make_finding(
                        Severity.ERROR,
                        "ORACLE_LEAK_IN_IMAGE",
                        (
                            "Dockerfile copies `solution` or `solve.sh` into the "
                            "container image, leaking the ground truth."
                        ),
                        file_path=dockerfile,
                        line=idx,
                    )
                )

    def _check_shell_script(
        self,
        script_path: Path,
        *,
        is_test_runner: bool,
        findings: list[Finding],
    ) -> None:
        if not script_path.is_file():
            return
        raw_bytes = script_path.read_bytes()
        if b"\r\n" in raw_bytes:
            findings.append(
                self.make_finding(
                    Severity.ERROR,
                    "CRLF_LINE_ENDINGS",
                    (
                        f"{script_path.name} uses CRLF (\\r\\n) line endings, "
                        "which fails inside Linux containers."
                    ),
                    file_path=script_path,
                    line=1,
                )
            )

        text = raw_bytes.decode("utf-8", errors="replace")
        lines = text.splitlines()
        if not lines or not lines[0].startswith("#!"):
            findings.append(
                self.make_finding(
                    Severity.WARNING,
                    "MISSING_SHEBANG",
                    f"{script_path.name} should start with `#!/bin/bash`.",
                    file_path=script_path,
                    line=1,
                )
            )

        if not is_test_runner:
            return

        has_reward_write = False
        for idx, line in enumerate(lines, start=1):
            stripped = line.strip()
            if re.search(r"\bexec\b.*\bpytest\b", stripped):
                findings.append(
                    self.make_finding(
                        Severity.ERROR,
                        "EXEC_PYTEST_SWALLOWS_REWARD",
                        (
                            "`exec ... pytest` replaces the shell process so Harbor "
                            "reward logging (`reward.txt`) cannot execute."
                        ),
                        file_path=script_path,
                        line=idx,
                    )
                )
            if "/logs/verifier/reward.txt" in stripped:
                has_reward_write = True

        if not has_reward_write:
            findings.append(
                self.make_finding(
                    Severity.ERROR,
                    "MISSING_REWARD_TXT",
                    "tests/test.sh must write `1` or `0` to `/logs/verifier/reward.txt`.",
                    file_path=script_path,
                )
            )
