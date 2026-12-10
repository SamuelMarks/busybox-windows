#!/usr/bin/env python3
"""Update or add '% doc coverage' and '% test coverage' shields in README.md.

This module computes and enforces 100% documentation coverage (module, file,
class, function, and argument docstrings) and 100% unit test coverage (function,
line, and branch coverage), and updates or inserts the corresponding shields.io
badges in ``README.md``.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path

from scripts.errors import BusyBoxCoverageError, BusyBoxErrorCode

DOC_BADGE_ALT = "Doc Coverage"
TEST_BADGE_ALT = "Test Coverage"

DOC_BADGE_LABEL = "doc%20coverage"
TEST_BADGE_LABEL = "test%20coverage"

DOC_RESULT_RE = re.compile(r"actual:\s*([\d.]+)%", re.IGNORECASE)
COV_TOTAL_RE = re.compile(r"^TOTAL\s+.*?\s([\d.]+)%\s*$", re.MULTILINE)

REQUIRED_HEADER_COMMENT_FILES: tuple[str, ...] = (
    "CMakeLists.txt",
    "CPackConfig.cmake",
    "CPackSourceConfig.cmake",
    ".pre-commit-config.yaml",
    ".github/workflows/ci.yml",
    "release.bat",
    "release_dos.bat",
    "vagrant/dos/Vagrantfile",
)


def _has_file_header_doc(text: str) -> bool:
    """Check whether a non-Python config or script file begins with a header comment.

    Args:
        text: Full UTF-8 text of the configuration or script file.

    Returns:
        ``True`` if the leading non-empty line is a documentation comment.
    """
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.lower() == "@echo off":
            continue
        return stripped.startswith("#") or stripped.upper().startswith("REM ")
    return False


def find_undocumented_items(repo_root: Path) -> list[str]:
    """Identify any undocumented modules, files, classes, functions, or arguments.

    Checks all Python modules under ``scripts/`` and ``tests/`` for module,
    class, function (including private, nested, magic, and async), and
    Google-style ``Args:`` parameter documentation, plus file-header comments on
    repository build, packaging, CI, and script files.

    Args:
        repo_root: Root directory of the repository.

    Returns:
        Sorted list of human-readable descriptions for any undocumented items.
    """
    missing: list[str] = []

    for rel_file in REQUIRED_HEADER_COMMENT_FILES:
        candidate = repo_root / rel_file
        if candidate.is_file():
            content = candidate.read_text(encoding="utf-8")
            if not _has_file_header_doc(content):
                missing.append(f"{rel_file}:1: missing file header documentation")

    py_files: list[Path] = []
    for folder in ("scripts", "tests"):
        dir_path = repo_root / folder
        if dir_path.is_dir():
            py_files.extend(sorted(dir_path.rglob("*.py")))

    for py_file in py_files:
        rel = py_file.relative_to(repo_root).as_posix()
        source = py_file.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=rel)
        if not ast.get_docstring(tree):
            missing.append(f"{rel}:1: missing module docstring")
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                if not ast.get_docstring(node):
                    missing.append(f"{rel}:{node.lineno}: missing class docstring ({node.name})")
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                doc = ast.get_docstring(node)
                if not doc:
                    missing.append(f"{rel}:{node.lineno}: missing function docstring ({node.name})")
                    continue
                all_args = [
                    arg.arg
                    for arg in (node.args.posonlyargs + node.args.args + node.args.kwonlyargs)
                ]
                if node.args.vararg is not None:
                    all_args.append(node.args.vararg.arg)
                if node.args.kwarg is not None:
                    all_args.append(node.args.kwarg.arg)
                for arg_name in all_args:
                    if arg_name in ("self", "cls"):
                        continue
                    pattern = rf"^\s*\**{re.escape(arg_name)}\s*(?:\([^)]*\))?:"
                    if re.search(pattern, doc, re.MULTILINE) is None:
                        missing.append(
                            f"{rel}:{node.lineno}: missing argument docstring "
                            f"({node.name}:{arg_name})"
                        )

    return sorted(missing)


def _int_metric(summary: Mapping[str, object], key: str) -> int:
    """Extract an integer metric from a coverage summary dictionary.

    Args:
        summary: Coverage summary mapping from ``coverage json``.
        key: Metric key name (e.g. ``"missing_lines"`` or ``"missing_branches"``).

    Returns:
        Integer value of the requested metric, or ``0`` if absent.
    """
    val = summary.get(key, 0)
    return val if isinstance(val, int) else 0


def find_uncovered_test_items(cov_data: Mapping[str, object]) -> list[str]:
    """Identify any files or functions with missing line or branch test coverage.

    Args:
        cov_data: Parsed JSON dictionary produced by ``coverage json``.

    Returns:
        Sorted list of human-readable descriptions for uncovered lines,
        branches, or functions.
    """
    issues: list[str] = []
    files_obj = cov_data.get("files")
    if not isinstance(files_obj, Mapping):
        return ["coverage JSON is missing 'files' mapping"]

    for file_name, file_info in files_obj.items():
        if not isinstance(file_name, str) or not isinstance(file_info, Mapping):
            continue
        summary = file_info.get("summary")
        if isinstance(summary, Mapping):
            miss_lines = _int_metric(summary, "missing_lines")
            miss_branches = _int_metric(summary, "missing_branches")
            if miss_lines > 0 or miss_branches > 0:
                issues.append(
                    f"{file_name}: missing_lines={miss_lines}, missing_branches={miss_branches}"
                )
        functions = file_info.get("functions")
        if isinstance(functions, Mapping):
            for fn_name, fn_info in functions.items():
                if not isinstance(fn_name, str) or not fn_name or not isinstance(fn_info, Mapping):
                    continue
                fn_summary = fn_info.get("summary")
                if isinstance(fn_summary, Mapping):
                    fn_miss_lines = _int_metric(fn_summary, "missing_lines")
                    fn_miss_branches = _int_metric(fn_summary, "missing_branches")
                    if fn_miss_lines > 0 or fn_miss_branches > 0:
                        issues.append(
                            f"{file_name}:{fn_name}: missing_lines={fn_miss_lines}, "
                            f"missing_branches={fn_miss_branches}"
                        )

    return sorted(issues)


def verify_full_test_coverage(repo_root: Path) -> None:
    """Verify 100% function, line, and branch test coverage via ``coverage json``.

    Args:
        repo_root: Root directory of the repository containing ``.coverage``.

    Raises:
        BusyBoxCoverageError: If ``coverage json`` fails or any function, line,
            or branch has less than 100% coverage.
    """
    with tempfile.TemporaryDirectory() as tmp_dir:
        out_json = Path(tmp_dir) / "coverage.json"
        res = subprocess.run(
            [sys.executable, "-m", "coverage", "json", "-q", "-o", str(out_json)],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode != 0 or not out_json.is_file():
            detail = f"{res.stdout}\n{res.stderr}".strip()
            raise BusyBoxCoverageError(f"Unable to generate coverage JSON report: {detail}")
        loaded: object = json.loads(out_json.read_text(encoding="utf-8"))
        if not isinstance(loaded, Mapping):
            raise BusyBoxCoverageError("Invalid top-level structure in coverage JSON report")
        issues = find_uncovered_test_items(loaded)
        if issues:
            joined = "; ".join(issues)
            raise BusyBoxCoverageError(
                f"Incomplete function/line/branch test coverage: {joined}",
                code=BusyBoxErrorCode.COVERAGE_BELOW_THRESHOLD,
            )


def get_shield_color(percentage: float) -> str:
    """Return the shields.io color corresponding to a coverage percentage.

    Args:
        percentage: Coverage percentage between 0.0 and 100.0.

    Returns:
        Shields.io color identifier string.
    """
    if percentage >= 95.0:
        return "brightgreen"
    if percentage >= 90.0:
        return "green"
    if percentage >= 80.0:
        return "yellowgreen"
    if percentage >= 70.0:
        return "yellow"
    if percentage >= 60.0:
        return "orange"
    return "red"


def format_percentage(percentage: float) -> str:
    """Format a coverage percentage concisely without trailing ``.0``.

    Args:
        percentage: Coverage percentage between 0.0 and 100.0.

    Returns:
        Formatted percentage string (e.g. ``"100"`` or ``"98.5"``).
    """
    rounded = round(percentage, 1)
    if rounded.is_integer():
        return str(int(rounded))
    return f"{rounded:.1f}"


def build_shield_markdown(badge_alt: str, badge_label: str, percentage: float) -> str:
    """Build a Markdown shields.io badge string for the given coverage metric.

    Args:
        badge_alt: Markdown image alt text (e.g. ``"Doc Coverage"``).
        badge_label: URL-encoded shield label (e.g. ``"doc%20coverage"``).
        percentage: Coverage percentage between 0.0 and 100.0.

    Returns:
        Formatted Markdown shield string.
    """
    pct_str = format_percentage(percentage)
    color = get_shield_color(percentage)
    return f"![{badge_alt}](https://img.shields.io/badge/{badge_label}-{pct_str}%25-{color})"


def compute_doc_coverage(repo_root: Path) -> float:
    """Compute docstring coverage percentage across ``scripts`` and ``tests``.

    Args:
        repo_root: Root directory of the repository.

    Returns:
        Docstring coverage percentage between 0.0 and 100.0.

    Raises:
        BusyBoxCoverageError: If ``interrogate`` fails or its output cannot be parsed.
    """
    nl = chr(10)
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "interrogate",
            "--fail-under=0",
            "-vv",
            "scripts",
            "tests",
        ],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )
    combined = f"{result.stdout}{nl}{result.stderr}"
    match = DOC_RESULT_RE.search(combined)
    if match is None:
        raise BusyBoxCoverageError(f"Unable to parse interrogate output: {combined.strip()}")
    return float(match.group(1))


def compute_test_coverage(repo_root: Path) -> float:
    """Compute unit test coverage percentage across ``scripts`` and ``tests``.

    Reads existing ``.coverage`` data via ``coverage report`` if present and
    valid; otherwise runs ``pytest --cov=scripts --cov=tests --cov-branch``.

    Args:
        repo_root: Root directory of the repository.

    Returns:
        Test coverage percentage between 0.0 and 100.0.

    Raises:
        BusyBoxCoverageError: If coverage calculation fails or output cannot be parsed.
    """
    nl = chr(10)
    cov_file = repo_root / ".coverage"
    if cov_file.is_file():
        report_res = subprocess.run(
            [sys.executable, "-m", "coverage", "report"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=False,
        )
        if report_res.returncode == 0:
            match = COV_TOTAL_RE.search(report_res.stdout)
            if match is not None:
                return float(match.group(1))

    pytest_res = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "--cov=scripts",
            "--cov=tests",
            "--cov-branch",
            "--cov-report=term",
        ],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )
    combined = f"{pytest_res.stdout}{nl}{pytest_res.stderr}"
    match = COV_TOTAL_RE.search(combined)
    if match is None:
        raise BusyBoxCoverageError(f"Unable to parse coverage output: {combined.strip()}")
    return float(match.group(1))


def update_or_insert_shield(
    readme_text: str,
    badge_alt: str,
    badge_label: str,
    percentage: float,
) -> tuple[str, bool]:
    """Update an existing coverage shield or insert a new one into ``README.md`` text.

    Args:
        readme_text: Full Markdown contents of ``README.md``.
        badge_alt: Markdown image alt text (e.g. ``"Doc Coverage"``).
        badge_label: URL-encoded shield label (e.g. ``"doc%20coverage"``).
        percentage: Coverage percentage between 0.0 and 100.0.

    Returns:
        Tuple of ``(updated_readme_text, was_modified)``.
    """
    new_badge = build_shield_markdown(badge_alt, badge_label, percentage)
    label_variants = (
        rf"(?:{re.escape(badge_label)}|"
        rf"{re.escape(badge_alt.lower().replace(' ', '_'))}|"
        rf"{re.escape(badge_alt.lower().replace(' ', '__'))}|"
        rf"{re.escape(badge_alt.replace(' ', '%20'))})"
    )
    existing_re = re.compile(
        rf"\[?!\[{re.escape(badge_alt)}\]\("
        rf"https://img\.shields\.io/badge/{label_variants}-[^)]+\)"
        rf"(?:\]\([^)]*\))?",
        re.IGNORECASE,
    )
    if existing_re.search(readme_text):
        updated = existing_re.sub(new_badge, readme_text, count=1)
        return updated, updated != readme_text

    nl = chr(10)
    lines = readme_text.splitlines()
    badge_line_re = re.compile(r"^\s*(\[!\[[^\]]+\]\([^)]+\)\]\([^)]+\)|!\[[^\]]+\]\([^)]+\))\s*$")
    last_badge_idx: int | None = None
    for idx, line in enumerate(lines):
        if badge_line_re.match(line):
            last_badge_idx = idx
        elif last_badge_idx is not None and line.strip():
            break

    if last_badge_idx is not None:
        lines.insert(last_badge_idx + 1, new_badge)
    else:
        insert_at = 0
        if len(lines) >= 2 and set(lines[1].strip()) == {"="} and lines[1].strip():
            insert_at = 2
        elif lines and lines[0].startswith("#"):
            insert_at = 1
        lines.insert(insert_at, new_badge)

    updated = nl.join(lines)
    if readme_text.endswith(nl):
        updated += nl
    return updated, updated != readme_text


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for the coverage shield updater.

    Args:
        argv: Optional sequence of CLI arguments (defaults to ``sys.argv[1:]``).

    Returns:
        Parsed ``argparse.Namespace``.
    """
    parser = argparse.ArgumentParser(
        description="Add or update '% doc coverage' and '% test coverage' shields in README.md."
    )
    parser.add_argument(
        "--doc",
        action="store_true",
        help="Add or update the '%% doc coverage' shield in README.md.",
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="Add or update the '%% test coverage' shield in README.md.",
    )
    parser.add_argument(
        "--readme",
        type=Path,
        default=Path("README.md"),
        help="Path to README.md (default: README.md).",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help="Root directory of the repository (defaults to parent of scripts/).",
    )
    parser.add_argument(
        "--enforce-100",
        action="store_true",
        help=(
            "Fail with exit code 1 unless 100%% module/file/class/function/arg doc "
            "and/or 100%% function/line/branch test coverage is achieved."
        ),
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the coverage shield updater CLI entry point.

    Args:
        argv: Optional sequence of CLI arguments.

    Returns:
        Exit status code (``0`` on success, ``1`` on error).
    """
    args = parse_args(argv)
    repo_root: Path = (
        args.repo_root.resolve()
        if args.repo_root is not None
        else Path(__file__).resolve().parent.parent
    )
    readme_path: Path = args.readme if args.readme.is_absolute() else (repo_root / args.readme)

    if not readme_path.is_file():
        print(f"Error: README file not found: {readme_path}", file=sys.stderr)
        return 1

    run_doc = args.doc or not (args.doc or args.test)
    run_test = args.test or not (args.doc or args.test)

    content = readme_path.read_text(encoding="utf-8")
    modified = False

    try:
        if run_doc:
            doc_pct = compute_doc_coverage(repo_root)
            if args.enforce_100:
                undocumented = find_undocumented_items(repo_root)
                if doc_pct < 100.0 or undocumented:
                    details = "; ".join(undocumented) if undocumented else f"{doc_pct:.1f}%"
                    print(
                        f"Error computing coverage: Doc coverage below 100%: {details}",
                        file=sys.stderr,
                    )
                    return 1
            content, changed = update_or_insert_shield(
                content, DOC_BADGE_ALT, DOC_BADGE_LABEL, doc_pct
            )
            modified = modified or changed
        if run_test:
            test_pct = compute_test_coverage(repo_root)
            if args.enforce_100:
                if test_pct < 100.0:
                    print(
                        f"Error computing coverage: Test coverage below 100%: {test_pct:.1f}%",
                        file=sys.stderr,
                    )
                    return 1
                verify_full_test_coverage(repo_root)
            content, changed = update_or_insert_shield(
                content, TEST_BADGE_ALT, TEST_BADGE_LABEL, test_pct
            )
            modified = modified or changed
    except RuntimeError as exc:
        print(f"Error computing coverage: {exc}", file=sys.stderr)
        return 1

    if modified:
        readme_path.write_text(content, encoding="utf-8")

    return 0


if __name__ == "__main__":
    sys.exit(main())
