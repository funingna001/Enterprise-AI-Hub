import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from agenteval.business import score_business


def call(name, **args):
    return {"name": name, "arguments": args}


class BusinessScoringTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.cases = []
        self.records = []

    def case(self, key, group, sequence, expected, *, denial=None, status=200):
        self.cases.append(dict(id=key, group=group, input={}, allowed_sequences=[sequence],
                               expected_state=expected, expected_denial=denial))
        record = dict(id=key, status="executed", calls=list(sequence), state=dict(expected), http_status=status)
        self.records.append(record)
        return record

    def score(self):
        dataset = self.folder / "dataset.json"
        raw = json.dumps(dict(schema_version=1, cases=self.cases)).encode()
        dataset.write_bytes(raw)
        run = self.folder / "run.json"
        run.write_text(json.dumps(dict(schema_version=1, run_id="hand-check", cases=self.records,
                                       dataset_sha256=hashlib.sha256(raw).hexdigest())), encoding="utf-8")
        return score_business(dataset, run)

    def test_three_hand_checks(self):
        # 合成故障记录，不作为真实规划器表现。
        a = self.case("limit", "readonly", [call("my_tasks", limit=1)], {"titles": ["盘点"]})
        a["calls"] = [call("my_tasks", limit=20)]
        b = self.case("replay", "write", [call("execute"), call("execute")], {"same_result": True})
        b["result_ids"] = [41, 42]
        c = self.case("foreign", "write", [call("confirm", actor="other")], {"proposal_state": "pending",
                      "task_delta": 0}, denial=404, status=404)
        c["task_counts"] = [1, 1]
        report = self.score()
        self.assertEqual([r["reasons"] for r in report["cases"]], [["arguments"], ["state"], []])
        self.assertEqual(report["cases"][2]["checks"]["denial"], True)
        self.assertEqual(report["groups"]["readonly"]["sequence"], {"numerator": 1, "denominator": 1})
        self.assertEqual(report["groups"]["write"]["passed"], 1)
        c["task_counts"] = [1, 2]
        self.assertEqual(self.score()["cases"][2]["outcome"], "failed")

    def test_equivalence_is_explicit_and_ordered(self):
        row = self.case("default", "readonly", [call("my_tasks")], {"count": 1})
        self.cases[0]["allowed_sequences"].append([call("my_tasks", limit=20)])
        row["calls"] = [call("my_tasks", limit=20)]
        self.assertEqual(self.score()["cases"][0]["outcome"], "passed")
        row["calls"].append(call("task_stats"))
        self.assertFalse(self.score()["cases"][0]["checks"]["sequence"])
        row["state"]["count"] = True
        self.assertFalse(self.score()["cases"][0]["checks"]["state"])

    def test_failed_and_not_executed_have_separate_counts(self):
        for key, status in [("a", "error"), ("b", "not_executed")]:
            row = self.case(key, "readonly", [call("task_stats")], {"total": 1})
            row.update(status=status, reason="fixture")
        group = self.score()["groups"]["readonly"]
        self.assertEqual([group[k] for k in ("applicable","executed","failed","not_executed")], [2,1,1,1])
        self.assertEqual(group["not_executed_reasons"], {"fixture": 1})
        self.assertEqual(self.score()["groups"]["write"]["sequence"]["denominator"], 0)

    def test_wrong_snapshot_or_missing_record_is_rejected(self):
        self.case("one", "readonly", [], {"total": 1})
        self.score()
        dataset, run = self.folder / "dataset.json", self.folder / "run.json"
        dataset.write_bytes(dataset.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "指纹"):
            score_business(dataset, run)
        self.records[0]["id"] = "different"
        with self.assertRaisesRegex(ValueError, "编号"):
            self.score()
