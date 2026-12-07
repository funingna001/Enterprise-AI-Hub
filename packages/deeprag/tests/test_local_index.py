from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from deeprag.embeddings import ProcessingError
from deeprag.local_index import build_index, query_index, query_index_with_trace
from deeprag.retrieval import rank


class LocalIndexTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.directory = root / "资料"
        self.directory.mkdir()
        (self.directory / "制度.md").write_text("# 差旅\n报销期限为五天。", encoding="utf-8")
        self.index = root / "索引.json"
        # 固定二维向量仅用于验证检索和引用契约。
        self.provider = Mock(model="test", dimension=2)
        self.provider.embed.side_effect = lambda texts: [[1, 0] for text in texts]
        build_index(self.directory, self.index, self.provider)

    def test_quote_line_and_abstention_despite_high_score(self):
        answer = query_index(self.index, "报销期限多少天？", self.provider)
        self.assertEqual(set(answer), {"status", "answer", "citations"})
        self.assertEqual(answer["citations"], [
            dict(path="制度.md", section="差旅", line_start=2, line_end=2, text="报销期限为五天。")
        ])
        self.assertEqual(query_index(self.index, "天气如何？", self.provider)["status"], "insufficient")

    def test_trace_retains_candidates_from_the_single_query_even_on_abstention(self):
        (self.directory / "访客.txt").write_text("访客携带证件。", encoding="utf-8")
        self.provider.embed.side_effect = lambda texts: [[3, 4] if "访客" in t else [1, 0] for t in texts]
        build_index(self.directory, self.index, self.provider)
        candidates = [
            dict(rank=1, score=1.0, path="制度.md", section="差旅", line_start=1,
                 line_end=2, text="# 差旅\n报销期限为五天。"),
            dict(rank=2, score=0.6, path="访客.txt", section="", line_start=1, line_end=1, text="访客携带证件。")
        ]
        for question, status in [("报销期限多少天？", "answered"), ("天气如何？", "insufficient")]:
            with self.subTest(question=question):
                self.provider.embed.reset_mock()
                traced = query_index_with_trace(self.index, question, self.provider)
                self.provider.embed.assert_called_once_with([question])
                self.assertEqual(traced["candidates"], candidates)
                self.assertEqual(traced["status"], status)
                self.assertEqual({k: traced[k] for k in ("answer", "status", "citations")},
                                 query_index(self.index, question, self.provider))

    def test_incompatible_index_rejected_before_request(self):
        self.provider.embed.reset_mock()
        for model, dimension in [("other", 2), ("test", 3)]:
            with self.subTest(model=model, dimension=dimension):
                self.provider.model, self.provider.dimension = model, dimension
                with self.assertRaisesRegex(ProcessingError, "模型或维度"):
                    query_index(self.index, "报销期限", self.provider)
        self.provider.embed.assert_not_called()

    def test_invalid_response_preserves_previous_index(self):
        previous = self.index.read_bytes()
        self.provider.embed.side_effect = lambda texts: [[1]]
        with self.assertRaisesRegex(ProcessingError, "维度"):
            build_index(self.directory, self.index, self.provider)
        self.assertEqual(self.index.read_bytes(), previous)

    def test_cosine_top_k(self):
        rows = [(0, "甲", [0, 1]), (1, "乙", [3, 4]), (2, "丙", [1, 0])]
        self.assertEqual(rank(rows, [1, 0], 2, 2, 0), [(1.0, 2, "丙"), (0.6, 1, "乙")])
