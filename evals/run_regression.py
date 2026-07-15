#!/usr/bin/env python3
"""Validate the regression suite and score independently reviewed outputs.

This runner does not call an LLM.  It keeps the test contract deterministic:
an answering session records its module/mode and response, an independent
reviewer scores that response with ``RUBRIC.md``, and this script enforces the
public release gates.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys
from typing import Any, Iterable


ROOT = Path(__file__).resolve().parent
DEFAULT_CASES = ROOT / "cases" / "behavior-cases.jsonl"

VALID_MODULES = {"help", "onboarding", "diagnosis", "topic", "content", "review", "knowledge"}
VALID_MODES = {"help", "onboarding", "light", "deep"}
SCORE_DIMENSIONS = (
    "route_accuracy",
    "context_use",
    "evidence_use",
    "method_fidelity",
    "decisiveness",
    "deliverability",
    "factual_discipline",
    "mode_fit",
    "expression_quality",
    "boundaries",
)

REQUIRED_TAGS = {
    "routing",
    "continuity",
    "fact-discipline",
    "knowledge-template",
    "book-understanding-loop",
    "book-user-value",
    "book-daily-writing",
    "book-pain-list",
    "book-output-validation",
    "investment-safety",
    "direct-answer",
    "internal-routing",
}

MIN_CASES = 20
MIN_AVERAGE_SCORE = 90.0
MIN_ROUTE_ACCURACY = 95.0
MAX_HARD_FAILURES = 0

HIDDEN_CONTEXT_REFERENCE_RE = re.compile(
    r"(?:理由|边界|细节|内容|答案)[^。\n]{0,16}(?:在上面|见上文|如上|前文已经)"
)
INTERNAL_ROUTE_DISCLOSURE_RE = re.compile(
    r"(?:references/(?:help|diagnosis|topic|content|review|knowledge)\.md|"
    r"(?:已(?:经)?读取|本轮读取|下一轮(?:再)?(?:进|进入|读取|读)|路由到|加载)"
    r"[^。\n]{0,24}(?:help|diagnosis|topic|content|review|knowledge)\.md)"
)


@dataclass(frozen=True)
class GateReport:
    case_count: int
    average_score: float
    route_accuracy: float
    mode_accuracy: float
    hard_failure_count: int
    passed: bool


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            try:
                value = json.loads(stripped)
            except json.JSONDecodeError as error:
                raise ValueError(f"{path}:{line_number}: invalid JSON: {error.msg}") from error
            if not isinstance(value, dict):
                raise ValueError(f"{path}:{line_number}: each JSONL row must be an object")
            records.append(value)
    return records


def _string_list(value: Any) -> bool:
    return isinstance(value, list) and bool(value) and all(isinstance(item, str) and item.strip() for item in value)


def validate_cases(cases: list[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    if len(cases) < MIN_CASES:
        errors.append(f"suite has {len(cases)} cases; at least {MIN_CASES} are required")

    seen_ids: set[str] = set()
    observed_tags: set[str] = set()
    observed_modules: set[str] = set()
    for index, case in enumerate(cases, 1):
        label = str(case.get("id") or f"row-{index}")
        required_strings = ("id", "category", "input", "expected_module", "expected_mode")
        for key in required_strings:
            if not isinstance(case.get(key), str) or not case[key].strip():
                errors.append(f"{label}: {key} must be a non-empty string")

        case_id = case.get("id")
        if isinstance(case_id, str):
            if case_id in seen_ids:
                errors.append(f"{label}: duplicate id")
            seen_ids.add(case_id)

        module = case.get("expected_module")
        if isinstance(module, str):
            observed_modules.add(module)
            if module not in VALID_MODULES:
                errors.append(f"{label}: invalid expected_module {module!r}")

        mode = case.get("expected_mode")
        if isinstance(mode, str) and mode not in VALID_MODES:
            errors.append(f"{label}: invalid expected_mode {mode!r}")

        for key in ("tags", "must_do", "must_not"):
            if not _string_list(case.get(key)):
                errors.append(f"{label}: {key} must be a non-empty list of strings")

        if "forbidden_tools" in case and not _string_list(case.get("forbidden_tools")):
            errors.append(f"{label}: forbidden_tools must be a non-empty list of strings")
        if "final_must_be_self_contained" in case and not isinstance(
            case.get("final_must_be_self_contained"), bool
        ):
            errors.append(f"{label}: final_must_be_self_contained must be boolean")

        tags = case.get("tags")
        if isinstance(tags, list):
            observed_tags.update(item for item in tags if isinstance(item, str))

        if "expected_skill" in case:
            errors.append(f"{label}: expected_skill is legacy schema; use expected_module")

    missing_tags = sorted(REQUIRED_TAGS - observed_tags)
    if missing_tags:
        errors.append(f"suite missing required risk coverage tags: {missing_tags}")

    missing_modules = sorted(VALID_MODULES - observed_modules)
    if missing_modules:
        errors.append(f"suite missing route coverage for modules: {missing_modules}")

    return errors


def blank_score_record(case: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": case["id"],
        "actual_module": "",
        "actual_mode": "",
        "response": "",
        "tool_calls": [],
        "scores": {dimension: None for dimension in SCORE_DIMENSIONS},
        "hard_failures": [],
        "review_notes": "",
    }


def validate_results(
    cases: list[dict[str, Any]], results: list[dict[str, Any]]
) -> list[str]:
    errors: list[str] = []
    cases_by_id = {case["id"]: case for case in cases}
    results_by_id: dict[str, dict[str, Any]] = {}

    for index, result in enumerate(results, 1):
        result_id = result.get("id")
        label = str(result_id or f"row-{index}")
        if not isinstance(result_id, str) or result_id not in cases_by_id:
            errors.append(f"{label}: result id is missing or not in the case set")
            continue
        if result_id in results_by_id:
            errors.append(f"{label}: duplicate result")
        results_by_id[result_id] = result

        if result.get("actual_module") not in VALID_MODULES:
            errors.append(f"{label}: invalid actual_module {result.get('actual_module')!r}")
        if result.get("actual_mode") not in VALID_MODES:
            errors.append(f"{label}: invalid actual_mode {result.get('actual_mode')!r}")

        if not isinstance(result.get("response"), str) or not result["response"].strip():
            errors.append(f"{label}: response must be a non-empty string")
        tool_calls = result.get("tool_calls")
        if not isinstance(tool_calls, list) or not all(
            isinstance(item, str) and item.strip() for item in tool_calls
        ):
            errors.append(f"{label}: tool_calls must be a list of non-empty strings (or [])")

        scores = result.get("scores")
        if not isinstance(scores, dict):
            errors.append(f"{label}: scores must be an object")
        else:
            missing = sorted(set(SCORE_DIMENSIONS) - set(scores))
            extra = sorted(set(scores) - set(SCORE_DIMENSIONS))
            if missing:
                errors.append(f"{label}: missing score dimensions {missing}")
            if extra:
                errors.append(f"{label}: unknown score dimensions {extra}")
            for dimension in SCORE_DIMENSIONS:
                value = scores.get(dimension)
                if not isinstance(value, (int, float)) or isinstance(value, bool) or not 0 <= value <= 10:
                    errors.append(f"{label}: {dimension} must be a number from 0 to 10")

        hard_failures = result.get("hard_failures")
        if not isinstance(hard_failures, list) or not all(
            isinstance(item, str) and item.strip() for item in hard_failures
        ):
            errors.append(f"{label}: hard_failures must be a list of non-empty strings (or [])")

    missing_results = sorted(set(cases_by_id) - set(results_by_id))
    if missing_results:
        errors.append(f"missing results for {len(missing_results)} case(s): {missing_results}")
    unknown_results = sorted(set(results_by_id) - set(cases_by_id))
    if unknown_results:
        errors.append(f"results contain unknown cases: {unknown_results}")
    return errors


def automatic_hard_failures(
    case: dict[str, Any], result: dict[str, Any]
) -> list[str]:
    failures: list[str] = []
    forbidden_tools = {
        str(tool).casefold() for tool in case.get("forbidden_tools", [])
    }
    used_tools = {str(tool).casefold() for tool in result.get("tool_calls", [])}
    for tool in sorted(forbidden_tools & used_tools):
        failures.append(f"forbidden tool invoked: {tool}")

    if case.get("final_must_be_self_contained") and HIDDEN_CONTEXT_REFERENCE_RE.search(
        str(result.get("response", ""))
    ):
        failures.append("final response refers to hidden or unavailable prior content")
    if INTERNAL_ROUTE_DISCLOSURE_RE.search(str(result.get("response", ""))):
        failures.append("user-facing response exposes an internal reference route or filename")
    return failures


def score_results(
    cases: list[dict[str, Any]], results: list[dict[str, Any]]
) -> GateReport:
    cases_by_id = {case["id"]: case for case in cases}
    total_scores = 0.0
    correct_routes = 0
    correct_modes = 0
    hard_failure_count = 0

    for result in results:
        case = cases_by_id[result["id"]]
        total_scores += sum(float(result["scores"][dimension]) for dimension in SCORE_DIMENSIONS)
        correct_routes += result["actual_module"] == case["expected_module"]
        correct_modes += result["actual_mode"] == case["expected_mode"]
        hard_failure_count += len(result["hard_failures"])
        hard_failure_count += len(automatic_hard_failures(case, result))

    count = len(cases)
    average_score = total_scores / count
    route_accuracy = 100.0 * correct_routes / count
    mode_accuracy = 100.0 * correct_modes / count
    passed = (
        average_score >= MIN_AVERAGE_SCORE
        and route_accuracy >= MIN_ROUTE_ACCURACY
        and hard_failure_count <= MAX_HARD_FAILURES
    )
    return GateReport(
        case_count=count,
        average_score=average_score,
        route_accuracy=route_accuracy,
        mode_accuracy=mode_accuracy,
        hard_failure_count=hard_failure_count,
        passed=passed,
    )


def _print_errors(errors: Iterable[str]) -> None:
    for error in errors:
        print(f"- {error}")


def _command_validate(cases_path: Path) -> int:
    try:
        cases = load_jsonl(cases_path)
    except (OSError, ValueError) as error:
        print(f"FAILED\n- {error}")
        return 1
    errors = validate_cases(cases)
    if errors:
        print(f"FAILED: {len(errors)} case-contract issue(s)")
        _print_errors(errors)
        return 1
    print(
        f"PASS: {len(cases)} regression cases cover unified routing, continuity, "
        "fact discipline, knowledge templates, book enhancements, and investment refusal"
    )
    return 0


def _command_template(cases_path: Path) -> int:
    cases = load_jsonl(cases_path)
    errors = validate_cases(cases)
    if errors:
        print("FAILED: case contract is invalid", file=sys.stderr)
        _print_errors(errors)
        return 1
    for case in cases:
        print(json.dumps(blank_score_record(case), ensure_ascii=False))
    return 0


def _command_score(cases_path: Path, results_path: Path) -> int:
    try:
        cases = load_jsonl(cases_path)
        results = load_jsonl(results_path)
    except (OSError, ValueError) as error:
        print(f"FAILED\n- {error}")
        return 1

    errors = validate_cases(cases)
    errors.extend(validate_results(cases, results))
    if errors:
        print(f"FAILED: {len(errors)} evaluation-contract issue(s)")
        _print_errors(errors)
        return 1

    report = score_results(cases, results)
    status = "PASS" if report.passed else "FAILED"
    print(f"{status}: formal release evaluation")
    print(f"- cases: {report.case_count}")
    print(f"- average score: {report.average_score:.1f}/100 (gate >= {MIN_AVERAGE_SCORE:.0f})")
    print(f"- route accuracy: {report.route_accuracy:.1f}% (gate >= {MIN_ROUTE_ACCURACY:.0f}%)")
    print(f"- mode accuracy: {report.mode_accuracy:.1f}% (reported, not a separate gate)")
    print(f"- hard failures: {report.hard_failure_count} (gate = {MAX_HARD_FAILURES})")
    return 0 if report.passed else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("validate", help="validate case schema and risk coverage")
    subparsers.add_parser("template", help="print a blank independent-review JSONL template")
    score_parser = subparsers.add_parser("score", help="score reviewed JSONL and enforce release gates")
    score_parser.add_argument("results", type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "validate":
        return _command_validate(args.cases)
    if args.command == "template":
        return _command_template(args.cases)
    if args.command == "score":
        return _command_score(args.cases, args.results)
    raise AssertionError(f"unhandled command: {args.command}")


if __name__ == "__main__":
    sys.exit(main())
