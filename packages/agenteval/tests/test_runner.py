import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from agenteval.runner import TargetError, run, run_cases


SOURCE = dict(path="差旅.md", section="报销", line_start=2, line_end=2, text="十个工作日。")
ANSWER = dict(status="answered", answer=SOURCE["text"], candidates=[dict(rank=1, score=.8, **SOURCE)],
              citations=[SOURCE], usage={"calls": 1, "tokens": 6})
REFUSAL = dict(status="insufficient", answer="依据不足。", candidates=ANSWER["candidates"],
               citations=[], usage={"calls": 1, "tokens": None})


class RunnerTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.output_dir = Path(temp.name)

    def record(self, *outputs):
        ask = Mock(side_effect=outputs)
        cases = [{"id": str(i), "question": f"问题{i}"} for i in range(1, len(outputs) + 1)]
        path = run({"cases": cases}, "a" * 64, {"top_k": 2}, ask, self.output_dir)
        self.assertEqual([c.args[0] for c in ask.call_args_list], [c["question"] for c in cases])
        return path, json.loads(path.read_text(encoding="utf-8"))

    def test_outcomes_and_report_linkage(self):
        path, report = self.record(ANSWER, TargetError("timeout", {"calls": 1, "tokens": None}), REFUSAL)
        self.assertEqual(report["dataset_sha256"], "a" * 64)
        self.assertEqual(report["configuration"], {"top_k": 2})
        self.assertEqual(path.stem, f"run-{report['run_id']}")
        cases = report["cases"]
        self.assertEqual([c["id"] for c in cases], ["1", "2", "3"])
        self.assertEqual([c["status"] for c in cases], ["answered", "error", "insufficient"])
        for row in cases:
            self.assertGreaterEqual(row["elapsed_ms"], 0)
        self.assertEqual(cases[0]["answer"], SOURCE["text"])
        self.assertEqual(cases[0]["usage"], ANSWER["usage"])
        self.assertEqual(cases[0]["citations"], [SOURCE])
        self.assertEqual(cases[1]["error"]["type"], "timeout")
        self.assertEqual(cases[1]["usage"], {"calls": 1, "tokens": None})
        self.assertIsNone(cases[1]["answer"])
        self.assertEqual(cases[2]["candidates"], ANSWER["candidates"])
        self.assertEqual(cases[2]["citations"], [])
        self.assertIsNone(cases[2]["usage"]["tokens"])

    def test_identical_question_is_dispatched_with_each_cases_identity(self):
        dataset = {"cases": [{"id": role, "actor": role, "question": "同一个问题"} for role in ("reader", "buyer")]}
        results = {"reader": REFUSAL, "buyer": ANSWER}
        path = run_cases(dataset, "a" * 64, {}, lambda case: results[case["actor"]], self.output_dir)
        rows = json.loads(path.read_bytes())["cases"]
        self.assertEqual([(r["id"], r["status"]) for r in rows], [("reader", "insufficient"), ("buyer", "answered")])

    def test_safe_errors_and_malformed_contract(self):
        secret = "sensitive-provider-credential"
        bad_rank = dict(ANSWER, candidates=[dict(ANSWER["candidates"][0], rank=0)])
        bad_citation = dict(ANSWER, citations=[dict(SOURCE, line_end=0)])
        bad_usage = dict(ANSWER, usage={"calls": True, "tokens": "zero"})
        path, report = self.record(RuntimeError(secret), bad_rank, bad_citation, bad_usage, ANSWER)
        self.assertNotIn(secret, path.read_text(encoding="utf-8"))
        self.assertEqual([row["error"]["type"] for row in report["cases"][:-1]],
                         ["target_error", "invalid_response", "invalid_response", "invalid_response"])
        self.assertEqual(report["cases"][0]["usage"], {"calls": None, "tokens": None})
        self.assertEqual(report["cases"][2]["usage"], ANSWER["usage"])
        self.assertIn("行号", report["cases"][2]["error"]["message"])
        self.assertEqual(report["cases"][-1]["status"], "answered")

    def test_repeat_keeps_history_even_on_filename_collision(self):
        with patch("agenteval.runner.uuid4", return_value=Mock(hex="same")):
            first, _ = self.record(ANSWER)
            content = first.read_bytes()
            with self.assertRaises(FileExistsError):
                self.record(REFUSAL)
        second, _ = self.record(REFUSAL)
        self.assertNotEqual(first, second)
        self.assertEqual(first.read_bytes(), content)
        self.assertEqual(set(self.output_dir.iterdir()), {first, second})


if __name__ == "__main__":
    unittest.main()
