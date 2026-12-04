"""AST static analysis of PyTest graders to catch false-positive and cheatable checks."""

from __future__ import annotations

import ast
from pathlib import Path

from harbor_auditor.base import BaseCheck
from harbor_auditor.models import CheckPhase, Finding, Severity


class GraderAstCheck(BaseCheck):
    """Inspect pytest files using Python's AST for weak, mocked, or no-op assertions."""

    phase = CheckPhase.GRADER_AST
    name = "grader_ast"

    def run(self, task_dir: Path) -> list[Finding]:
        findings: list[Finding] = []
        tests_dir = task_dir / "tests"
        if not tests_dir.is_dir():
            return findings

        test_files = sorted(tests_dir.glob("test_*.py"))
        for test_file in test_files:
            self._analyze_file(test_file, findings)
        return findings

    def _analyze_file(self, test_file: Path, findings: list[Finding]) -> None:
        source = test_file.read_text(encoding="utf-8", errors="replace")
        try:
            tree = ast.parse(source, filename=str(test_file))
        except SyntaxError as exc:
            findings.append(
                self.make_finding(
                    Severity.ERROR,
                    "GRADER_SYNTAX_ERROR",
                    f"SyntaxError in grader {test_file.name}: {exc.msg}",
                    file_path=test_file,
                    line=exc.lineno,
                )
            )
            return

        if _imports_mocking(tree):
            findings.append(
                self.make_finding(
                    Severity.WARNING,
                    "GRADER_USES_MOCKING",
                    (
                        f"{test_file.name} imports unittest.mock; verify mocks "
                        "do not mask real implementation bugs."
                    ),
                    file_path=test_file,
                )
            )

        test_funcs = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
            and node.name.startswith("test_")
        ]
        if not test_funcs:
            findings.append(
                self.make_finding(
                    Severity.ERROR,
                    "GRADER_NO_TESTS",
                    f"{test_file.name} defines zero `test_*` functions.",
                    file_path=test_file,
                )
            )
            return

        existence_only_count = 0
        for fn in test_funcs:
            self._analyze_test_function(fn, test_file, findings)
            if _is_existence_only_test(fn):
                existence_only_count += 1

        if existence_only_count == len(test_funcs):
            findings.append(
                self.make_finding(
                    Severity.ERROR,
                    "GRADER_ALL_EXISTENCE_ONLY",
                    (
                        f"All {len(test_funcs)} tests in {test_file.name} only check "
                        "file/path existence without asserting content or behavior."
                    ),
                    file_path=test_file,
                )
            )

    def _analyze_test_function(
        self,
        fn: ast.FunctionDef | ast.AsyncFunctionDef,
        test_file: Path,
        findings: list[Finding],
    ) -> None:
        asserts = [n for n in ast.walk(fn) if isinstance(n, ast.Assert)]
        has_pytest_raises = _calls_pytest_raises(fn)

        if not asserts and not has_pytest_raises:
            findings.append(
                self.make_finding(
                    Severity.ERROR,
                    "GRADER_NO_ASSERTIONS",
                    (
                        f"Test `{fn.name}` has zero `assert` or `pytest.raises` "
                        "checks (always passes)."
                    ),
                    file_path=test_file,
                    line=fn.lineno,
                )
            )

        for node in asserts:
            if isinstance(node.test, ast.Constant) and bool(node.test.value) is True:
                findings.append(
                    self.make_finding(
                        Severity.ERROR,
                        "GRADER_TAUTOLOGY_ASSERT",
                        (
                            f"Test `{fn.name}` contains constant truthy "
                            f"assertion `assert {node.test.value!r}`."
                        ),
                        file_path=test_file,
                        line=node.lineno,
                    )
                )

        for node in ast.walk(fn):
            if isinstance(node, ast.ExceptHandler) and _handler_swallows_error(node):
                findings.append(
                    self.make_finding(
                        Severity.ERROR,
                        "GRADER_BROAD_EXCEPT_PASS",
                        (
                            f"Test `{fn.name}` catches an exception and executes "
                            "`pass`/no-op, hiding failures."
                        ),
                        file_path=test_file,
                        line=node.lineno,
                    )
                )


def _imports_mocking(tree: ast.AST) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and "unittest.mock" in node.module:
            return True
        if isinstance(node, ast.Import):
            for alias in node.names:
                if "unittest.mock" in alias.name:
                    return True
    return False


def _calls_pytest_raises(fn: ast.AST) -> bool:
    for node in ast.walk(fn):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr in {"raises", "fail"}:
                return True
    return False


def _handler_swallows_error(handler: ast.ExceptHandler) -> bool:
    is_broad = handler.type is None or (
        isinstance(handler.type, ast.Name) and handler.type.id in {"Exception", "BaseException"}
    )
    if not is_broad:
        return False
    return len(handler.body) == 1 and isinstance(handler.body[0], ast.Pass)


def _is_existence_only_test(fn: ast.AST) -> bool:
    asserts = [n for n in ast.walk(fn) if isinstance(n, ast.Assert)]
    if not asserts:
        return False
    attr_calls: list[str] = []
    for node in ast.walk(fn):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            attr_calls.append(node.func.attr)
    has_exists = any(
        name in {"exists", "is_file", "is_dir", "isfile", "isdir"} for name in attr_calls
    )
    has_content_check = any(
        name in {"read_text", "read_bytes", "read", "loads", "run", "Popen", "execute", "fetchall"}
        for name in attr_calls
    )
    return has_exists and not has_content_check and len(asserts) == 1
