import hashlib
import json
import unittest

from agenteval.dataset import DATASET_PATH, load_dataset, load_dataset_bytes


def encode(dataset):
    return json.dumps(dataset, ensure_ascii=False).encode()


class DatasetTests(unittest.TestCase):
    def test_fixture_fingerprint_and_coordinates(self):
        dataset, digest = load_dataset()
        raw = DATASET_PATH.read_bytes().replace(b"\r\n", b"\n")
        self.assertEqual(digest, hashlib.sha256(raw).hexdigest())
        self.assertEqual(load_dataset_bytes(raw.replace(b"\n", b"\r\n")), (dataset, digest))
        cases = {case["id"]: case for case in dataset["cases"]}
        self.assertEqual(len(cases), 7)
        first = cases["travel-deadline"]
        self.assertEqual(first["expected_answer"], "十个工作日")
        self.assertEqual(first["evidence"], [{
            "path": "差旅.md", "line_start": 2, "line_end": 2,
            "text": dataset["documents"]["差旅.md"].splitlines()[1],
        }])
        dataset["cases"][0]["question"] += "请说明。"
        self.assertNotEqual(load_dataset_bytes(encode(dataset))[1], digest)

    def test_duplicate_id_rejected(self):
        dataset, _ = load_dataset()
        dataset["cases"].append(dataset["cases"][0])
        with self.assertRaisesRegex(ValueError, "题号重复"):
            load_dataset_bytes(encode(dataset))

    def test_evidence_must_match_named_source_and_exact_line_range(self):
        for change in ({"line_start": 1}, {"line_end": 999}, {"text": "五个工作日"},
                       {"line_start": True}, {"path": "未收录.md"}):
            with self.subTest(change=change):
                dataset, _ = load_dataset()
                dataset["cases"][0]["evidence"][0].update(change)
                with self.assertRaisesRegex(ValueError, "travel-deadline"):
                    load_dataset_bytes(encode(dataset))

    def test_expected_fields_match_answer_status(self):
        for change in ({"expected_status": "insufficient"}, {"evidence": []},
                       {"expected_status": "timeout"}, {"expected_answer": None}):
            with self.subTest(change=change):
                dataset, _ = load_dataset()
                dataset["cases"][0].update(change)
                with self.assertRaisesRegex(ValueError, "travel-deadline"):
                    load_dataset_bytes(encode(dataset))

    def test_document_names_are_portable_distinct_files(self):
        for name in ("../test.md", r"..\test.md", "a:b.md", "aux.txt", "差旅.MD"):
            with self.subTest(name=name):
                dataset, _ = load_dataset()
                dataset["documents"][name] = "示例"
                with self.assertRaisesRegex(ValueError, "文件名"):
                    load_dataset_bytes(encode(dataset))
