import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from agenteval.dataset import load_dataset, load_dataset_bytes
from agenteval.scoring import score


class ScoringTests(unittest.TestCase):
    def setUp(self):
        directory = Path(self.enterContext(TemporaryDirectory()))
        self.dataset_path = directory / "dataset.json"
        self.run_path = directory / "run.json"
        self.dataset, _ = load_dataset()
        positive, negative = self.dataset["cases"][0], self.dataset["cases"][-1]
        self.dataset["cases"] = [positive, negative]
        self.quote = dict(positive["evidence"][0], section="报销")
        self.candidate = dict(self.quote, line_start=1, rank=1, score=0.8,
                              text="# 报销\n" + self.quote["text"])
        self.positive = dict(id=positive["id"], status="answered", answer=self.quote["text"],
                             candidates=[self.candidate], citations=[self.quote], elapsed_ms=3,
                             usage=dict(calls=1, tokens=8), error=None)
        self.negative = dict(id=negative["id"], status="insufficient", answer="资料不足",
                             candidates=[self.candidate], citations=[], elapsed_ms=9,
                             usage=dict(calls=1, tokens=0), error=None)
        self.report = dict(schema_version=1, run_id="fixture", started_at="2026-12-04T00:00:00Z",
                           configuration={}, cases=[self.negative, self.positive])
        self.save_dataset()

    def save_dataset(self):
        raw = json.dumps(self.dataset, ensure_ascii=False).encode()
        self.dataset_path.write_bytes(raw)
        self.report["dataset_sha256"] = load_dataset_bytes(raw)[1]

    def evaluate(self):
        self.run_path.write_text(json.dumps(self.report), encoding="utf-8")
        return score(self.dataset_path, self.run_path)

    def test_join_by_id_and_metric_denominators(self):
        result = self.evaluate()
        self.assertEqual(result, self.evaluate())
        positive, negative = result["cases"]
        self.assertEqual(positive["id"], self.positive["id"])
        self.assertIsNone(positive["refusal_correct"])
        self.assertIsNone(negative["hit"])
        summary = result["summary"]
        for key in ("hit", "citation_correct", "refusal_correct"):
            self.assertEqual(summary[key], dict(numerator=1, denominator=1, rate=1))
        self.assertEqual(summary["latency_ms"], dict(median=6, samples=2))
        self.assertEqual(summary["query_usage"]["tokens"], dict(total=8, known_cases=2, all_cases=2))

    def test_hit_can_have_incorrect_citations(self):
        for changes in (dict(citations=[]), dict(answer="五个工作日"),
                        dict(citations=[self.quote, dict(self.quote, line_start=5, line_end=5)]),
                        dict(citations=[dict(self.quote, path="机房.md")]),
                        dict(candidates=[dict(self.candidate, line_start=2, line_end=3)]),
                        dict(candidates=[dict(self.candidate, text="# 报销\n十个工作日")])):
            with self.subTest(changes=changes):
                self.report["cases"][1] = dict(self.positive, **changes)
                row = self.evaluate()["cases"][0]
                self.assertTrue(row["hit"])
                self.assertFalse(row["citation_correct"])
        # 即便回答和候选同时捏造了含参考短语的句子，也必须能在快照原文复核。
        invented = "一律十个工作日报到"
        self.report["cases"][1] = dict(self.positive, answer=invented,
                                       candidates=[dict(self.candidate, text="# 报销\n" + invented)],
                                       citations=[dict(self.quote, text=invented)])
        self.assertFalse(self.evaluate()["cases"][0]["citation_correct"])

    def test_wrong_retrieval_and_invalid_refusal(self):
        self.candidate["path"] = "机房.md"
        self.negative["citations"] = [self.quote]
        positive, negative = self.evaluate()["cases"]
        self.assertFalse(positive["hit"])
        self.assertFalse(positive["citation_correct"])
        self.assertFalse(negative["refusal_correct"])

    def test_errors_stay_in_denominators_and_usage_can_be_unknown(self):
        for row in self.report["cases"]:
            row.update(status="error", answer=None, candidates=[], citations=[],
                       error=dict(type="timeout", message="调用超时"))
        self.negative["usage"]["tokens"] = None
        summary = self.evaluate()["summary"]
        for key in ("hit", "citation_correct", "refusal_correct"):
            self.assertEqual(summary[key], dict(numerator=0, denominator=1, rate=0))
        self.assertEqual((summary["failures"], summary["cases"]), (2, 2))
        self.assertEqual(summary["latency_ms"], dict(median=6, samples=2))
        self.assertEqual(summary["query_usage"]["calls"]["total"], 2)
        self.assertEqual(summary["query_usage"]["tokens"], dict(total=None, known_cases=1, all_cases=2))

    def test_empty_denominator(self):
        self.dataset["cases"].pop()
        self.save_dataset()
        self.report["cases"] = [self.positive]
        self.assertEqual(self.evaluate()["summary"]["refusal_correct"], dict(numerator=0, denominator=0, rate=None))

    def test_rejects_wrong_fingerprint_and_unmatched_ids(self):
        self.report["dataset_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "指纹"):
            self.evaluate()
        self.save_dataset()
        for rows in ([self.positive], [self.positive, self.positive],
                     [self.positive, dict(self.negative, id="unknown")]):
            self.report["cases"] = rows
            with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, "题号"):
                self.evaluate()

    def test_rejects_incomplete_and_inconsistent_rows(self):
        for key in self.positive:
            row = self.positive.copy()
            del row[key]
            self.report["cases"] = [row, self.negative]
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.evaluate()
        for changes in (dict(status="error"), dict(elapsed_ms=True), dict(elapsed_ms=float("nan")),
                        dict(candidates=[dict(self.candidate, rank=2)]), dict(error={"type": "timeout"}),
                        dict(usage={"calls": 1}), dict(status="other")):
            self.report["cases"] = [dict(self.positive, **changes), self.negative]
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, self.positive["id"]):
                self.evaluate()
