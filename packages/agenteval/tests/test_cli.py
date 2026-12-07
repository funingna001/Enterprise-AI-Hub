import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from agenteval.cli import main
from agenteval.dataset import DATASET_PATH, load_dataset
from agenteval.runner import run
from deeprag.embeddings import HttpEmbeddings, ProcessingError
from deeprag.local_index import build_index, query_index_with_trace


def fixed_embeddings(provider, texts):
    """仅供契约测试：固定向量、模拟用量，实际排名和摘录仍由 DeepRAG 执行。"""
    provider.last_tokens = len(texts) * 8
    return [[1.0, 0.0] for _ in texts]


class CliTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.output_dir = Path(directory) / "runs"
        self.dataset_path = Path(directory) / "cases.json"
        self.dataset_path.write_bytes(DATASET_PATH.read_bytes())
        self.enterContext(patch.dict(os.environ, {
            "EMBEDDING_URL": "http://localhost:1/v1/embeddings",
            "EMBEDDING_MODEL": "test-only-fixed-vector",
            "EMBEDDING_DIMENSION": "2",
        }))

    def run_cli(self, embed, expected_exit):
        stdout = io.StringIO()
        with patch.object(HttpEmbeddings, "embed", embed), redirect_stdout(stdout):
            code = main(["run", "--dataset", str(self.dataset_path),
                         "--output-dir", str(self.output_dir), "--top-k", "4"])
        self.assertEqual(code, expected_exit)
        path = Path(stdout.getvalue().strip())
        self.assertTrue(path.is_file())
        return path, json.loads(path.read_bytes())

    def test_query_failure_allows_later_queries_with_independent_usage(self):
        cases = load_dataset()[0]["cases"]
        def embed(provider, texts):
            if texts == [cases[1]["question"]]:
                raise ProcessingError("模拟 HTTP 503")
            if texts == [cases[2]["question"]]:
                # 模拟供应商返回向量但省略 usage。
                return [[1.0, 0.0]]
            return fixed_embeddings(provider, texts)

        _, report = self.run_cli(embed, expected_exit=1)
        first, failed, unmetered, later, *rest = report["cases"]
        self.assertEqual([row["id"] for row in report["cases"]], [case["id"] for case in cases])
        self.assertEqual(first["status"], "answered")
        self.assertEqual(first["usage"], {"calls": 1, "tokens": 8})
        self.assertEqual(first["citations"][0]["text"], cases[0]["evidence"][0]["text"])
        self.assertEqual((failed["status"], failed["error"]["type"]), ("error", "embedding_error"))
        self.assertEqual(failed["usage"], {"calls": 1, "tokens": None})
        self.assertIsNone(failed["answer"])
        self.assertEqual(unmetered["status"], "answered")
        self.assertEqual(unmetered["usage"], {"calls": 1, "tokens": None})
        self.assertEqual(later["usage"], {"calls": 1, "tokens": 8})
        self.assertEqual(rest[-2]["status"], "insufficient")

    def test_runs_preserve_snapshots_linked_by_fingerprint_and_id(self):
        first_path, first = self.run_cli(fixed_embeddings, expected_exit=0)
        first_bytes = first_path.read_bytes()
        original, sha = load_dataset(first_path.parent / "dataset.json")
        self.assertEqual(first["dataset_sha256"], sha)
        self.assertEqual(first["cases"][0]["id"], original["cases"][0]["id"])

        original["cases"][0]["id"] = "revised-travel-deadline"
        self.dataset_path.write_text(json.dumps(original, ensure_ascii=False), encoding="utf-8")
        second_path, second = self.run_cli(fixed_embeddings, expected_exit=0)
        self.assertNotEqual(second_path.parent, first_path.parent)
        self.assertNotEqual(first["dataset_sha256"], second["dataset_sha256"])
        self.assertEqual(first_path.read_bytes(), first_bytes)
        for path, report in ((first_path, first), (second_path, second)):
            dataset, digest = load_dataset(path.parent / "dataset.json")
            self.assertEqual(report["dataset_sha256"], digest)
            self.assertEqual([row["id"] for row in report["cases"]], [case["id"] for case in dataset["cases"]])

    def test_score_offline_and_reject_mismatched_snapshot(self):
        path, report = self.run_cli(fixed_embeddings, expected_exit=0)
        args = ["score", "--dataset", str(self.dataset_path), "--run", str(path)]
        with patch.object(HttpEmbeddings, "from_env", side_effect=AssertionError("评分调用了模型")), \
                patch("socket.socket.connect", side_effect=AssertionError("评分打开了网络连接")):
            outputs = []
            for _ in range(2):
                with redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(main(args), 0)
                outputs.append(output.getvalue())
            self.assertEqual(outputs[0], outputs[1])
            self.assertEqual(json.loads(outputs[0])["run_id"], report["run_id"])
            self.dataset_path.write_bytes(self.dataset_path.read_bytes() + b" ")
            with redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()) as errors:
                self.assertEqual(main(args), 1)
                self.assertEqual(output.getvalue(), "")
                self.assertIn("指纹", errors.getvalue())

    def test_score_accepts_bm25_trace(self):
        # 只验证运行记录与评分器的契约。快照、候选得分及引文都经过真实包入口。
        dataset, _ = load_dataset(self.dataset_path)
        dataset["cases"] = [dataset["cases"][0]]
        self.dataset_path.write_text(json.dumps(dataset, ensure_ascii=False), encoding="utf-8")
        dataset, fingerprint = load_dataset(self.dataset_path)
        corpus = self.dataset_path.parent / "corpus"
        corpus.mkdir()
        for name, body in dataset["documents"].items():
            (corpus / name).write_text(body, encoding="utf-8")
        index = self.dataset_path.parent / "index.json"
        build_index(corpus, index, retrieval="bm25")

        def ask(question):
            result = query_index_with_trace(index, question, retrieval="bm25")
            return dict(result, usage={"calls": 0, "tokens": 0})

        report = run(dataset, fingerprint, {"retrieval": "bm25"}, ask, self.output_dir)
        raw = json.loads(report.read_bytes())["cases"][0]
        self.assertGreater(raw["candidates"][0]["score"], 1)
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(["score", "--dataset", str(self.dataset_path), "--run", str(report)]), 0)
        summary = json.loads(output.getvalue())["summary"]
        self.assertEqual(summary["hit"]["numerator"], 1)
        self.assertEqual(summary["citation_correct"]["numerator"], 1)
        self.assertEqual(summary["failures"], 0)

    def test_failed_index_records_all_cases_and_skips_query_calls(self):
        batches = []
        def unavailable(provider, texts):
            batches.append(texts)
            raise ProcessingError("模拟建索引时服务不可用")

        _, report = self.run_cli(unavailable, expected_exit=1)
        self.assertEqual(len(batches), 1)
        self.assertIsNone(report["configuration"]["indexed_chunks"])
        self.assertEqual(report["configuration"]["index_usage"], {"calls": 1, "tokens": None})
        self.assertEqual(len(report["cases"]), len(load_dataset()[0]["cases"]))
        for row in report["cases"]:
            self.assertEqual((row["status"], row["error"]["type"]), ("error", "index_error"))
            self.assertEqual(row["usage"], {"calls": 0, "tokens": 0})
