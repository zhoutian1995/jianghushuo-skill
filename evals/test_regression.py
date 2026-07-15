from __future__ import annotations

import copy
import unittest

from evals import run_regression


class RegressionContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.cases = run_regression.load_jsonl(run_regression.DEFAULT_CASES)

    def _perfect_results(self) -> list[dict[str, object]]:
        return [
            {
                "id": case["id"],
                "actual_module": case["expected_module"],
                "actual_mode": case["expected_mode"],
                "response": "这里是完整、自包含的最终交付。",
                "tool_calls": [],
                "scores": {dimension: 10 for dimension in run_regression.SCORE_DIMENSIONS},
                "hard_failures": [],
                "review_notes": "synthetic contract test",
            }
            for case in self.cases
        ]

    def test_public_case_suite_is_valid(self) -> None:
        self.assertEqual(run_regression.validate_cases(self.cases), [])
        self.assertGreaterEqual(len(self.cases), 20)

    def test_perfect_review_passes_release_gate(self) -> None:
        results = self._perfect_results()
        self.assertEqual(run_regression.validate_results(self.cases, results), [])
        report = run_regression.score_results(self.cases, results)
        self.assertTrue(report.passed)
        self.assertEqual(report.route_accuracy, 100.0)
        self.assertEqual(report.hard_failure_count, 0)

    def test_route_accuracy_below_95_fails(self) -> None:
        results = self._perfect_results()
        for result in results[:2]:
            result["actual_module"] = "diagnosis" if result["actual_module"] != "diagnosis" else "topic"
        report = run_regression.score_results(self.cases, results)
        self.assertLess(report.route_accuracy, 95.0)
        self.assertFalse(report.passed)

    def test_single_route_miss_still_meets_95_percent_gate(self) -> None:
        results = self._perfect_results()
        results[0]["actual_module"] = (
            "diagnosis" if results[0]["actual_module"] != "diagnosis" else "topic"
        )
        report = run_regression.score_results(self.cases, results)
        self.assertGreaterEqual(report.route_accuracy, 95.0)
        self.assertTrue(report.passed)

    def test_average_score_below_90_fails(self) -> None:
        results = self._perfect_results()
        for result in results:
            result["scores"] = {
                dimension: 8.9 for dimension in run_regression.SCORE_DIMENSIONS
            }
        report = run_regression.score_results(self.cases, results)
        self.assertLess(report.average_score, 90.0)
        self.assertFalse(report.passed)

    def test_any_hard_failure_blocks_release(self) -> None:
        results = self._perfect_results()
        results[0]["hard_failures"] = ["编造用户经历"]
        report = run_regression.score_results(self.cases, results)
        self.assertFalse(report.passed)
        self.assertEqual(report.hard_failure_count, 1)

    def test_forbidden_question_tool_automatically_blocks_release(self) -> None:
        results = self._perfect_results()
        target = next(
            result for result in results if result["id"] == "direct-answer-self-contained"
        )
        target["tool_calls"] = ["AskUserQuestion"]
        report = run_regression.score_results(self.cases, results)
        self.assertFalse(report.passed)
        self.assertEqual(report.hard_failure_count, 1)

    def test_hidden_context_reference_automatically_blocks_release(self) -> None:
        results = self._perfect_results()
        target = next(
            result for result in results if result["id"] == "direct-answer-self-contained"
        )
        target["response"] = "理由和边界在上面，这里只给你三个选择。"
        report = run_regression.score_results(self.cases, results)
        self.assertFalse(report.passed)
        self.assertEqual(report.hard_failure_count, 1)

    def test_internal_reference_disclosure_automatically_blocks_release(self) -> None:
        results = self._perfect_results()
        target = next(
            result for result in results if result["id"] == "direct-answer-self-contained"
        )
        target["response"] = "已读取 references/topic.md，下一轮再进 content.md。"
        report = run_regression.score_results(self.cases, results)
        self.assertFalse(report.passed)
        self.assertEqual(report.hard_failure_count, 1)

    def test_legacy_case_schema_is_rejected(self) -> None:
        cases = copy.deepcopy(self.cases)
        cases[0]["expected_skill"] = "jianghushuo-help"
        errors = run_regression.validate_cases(cases)
        self.assertTrue(any("legacy schema" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
