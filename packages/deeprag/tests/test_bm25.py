import io
import json
import math
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from deeprag.cli import main
from deeprag.embeddings import HttpEmbeddings, ProcessingError
from deeprag.local_index import build_index, query_index_with_trace
from deeprag.retrieval import rank_bm25, terms


# 按文件名编号。A、D 同分，B 增加词频，C 保留词频但篇幅加倍。
BODIES = ["报销 发票", "报销 报销", "报销 发票 访客 登记", "报销 发票", "访客 登记"]


class RankingTests(unittest.TestCase):
    def test_hand_calculation_and_ties(self):
        # N=5、df=4、平均长度=12/5，长度 2 和 4 对应的归一化项为 1.05 和 1.8。
        weight = math.log(4 / 3)
        expected = [(1, weight * 4.4 / 3.05), (0, weight * 2.2 / 2.05),
                    (3, weight * 2.2 / 2.05), (2, weight * 2.2 / 2.8)]
        ranked = rank_bm25(reversed(list(enumerate(BODIES))), "报销 报销", 5)
        self.assertEqual([i for _, i, _ in ranked], [i for i, _ in expected])
        for (actual, _, _), (_, manual) in zip(ranked, expected, strict=True):
            self.assertAlmostEqual(actual, manual)
        self.assertEqual(rank_bm25(enumerate(BODIES), "报销", 2), ranked[:2])
        self.assertEqual(rank_bm25(enumerate(BODIES), "报销", 5, ranked[0][0]), ranked[:1])

    def test_rare_term_and_candidate_scope(self):
        # 同长度、同词频下，只有一个片段含有的词比三个片段都含有的词权重高。
        rows = [(4, "通用 稀有"), (1, "通用 普通"), (2, "通用 普通")]
        ranked = rank_bm25(rows, "通用 稀有", 3)
        self.assertEqual([i for _, i, _ in ranked], [4, 1, 2])
        self.assertAlmostEqual(ranked[0][0], math.log(8/7) + math.log(8/3))
        self.assertAlmostEqual(rank_bm25(rows[:1], "通用 稀有", 1)[0][0], 2 * math.log(4/3))

    def test_tokenization_and_empty_matches(self):
        self.assertEqual(terms("报销单，请问 A12 THE a 单。"), {"报销", "销单", "a", "12"})
        for rows, query in [([], "报销"), ([(1, "单！THE")], "报销"), (list(enumerate(BODIES)), "the 如何"),
                            (list(enumerate(BODIES)), "天气")]:
            with self.subTest(query=query):
                self.assertEqual(rank_bm25(rows, query, 3), [])


class IndexStrategyTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.corpus = root / "corpus"
        self.corpus.mkdir()
        for name, body in zip("ABCDE", BODIES, strict=True):
            (self.corpus / f"{name}.txt").write_text(body, encoding="utf-8")
        self.index = root / "index.json"

    def cli(self, *args):
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main([*args, "--index", str(self.index)]), 0)
        return json.loads(output.getvalue())

    def test_cli_switches_on_same_vector_index(self):
        # 固定向量令余弦并列，以便在同一索引上观察 BM25 词频带来的名次变化。
        provider = Mock(model="fixed", dimension=2)
        provider.embed.side_effect = lambda texts: [[1, 0] for _ in texts]
        with patch.object(HttpEmbeddings, "from_env", return_value=provider):
            self.cli("index", str(self.corpus))
            cosine = self.cli("ask", "报销", "--top-k", "1")
            provider.embed.assert_called_with(["报销"])
        before = self.index.read_bytes()
        with patch.object(HttpEmbeddings, "from_env", side_effect=AssertionError("BM25 读取模型配置")):
            bm25 = self.cli("ask", "报销", "--top-k", "1", "--retrieval", "bm25")
            self.assertEqual(self.index.read_bytes(), before)
            self.assertEqual(self.cli("index", str(self.corpus), "--retrieval", "bm25"), {"chunks": 5})
            self.assertEqual(bm25, self.cli("ask", "报销", "--top-k", "1", "--retrieval", "bm25"))
            self.assertEqual(self.cli("ask", "天气", "--retrieval", "bm25")["status"], "insufficient")
        for result, name, body in [(cosine, "A.txt", BODIES[0]), (bm25, "B.txt", BODIES[1])]:
            self.assertEqual(result["status"], "answered")
            self.assertEqual(result["citations"], [dict(path=name, section="", line_start=1, line_end=1, text=body)])

    def test_plain_index_rejects_cosine_before_embedding(self):
        provider = Mock()
        build_index(self.corpus, self.index, provider, retrieval="bm25")
        with self.assertRaisesRegex(ProcessingError, "缺少向量"):
            query_index_with_trace(self.index, "报销", provider)
        provider.embed.assert_not_called()

    def test_bm25_threshold_scale_and_validation(self):
        build_index(self.corpus, self.index, retrieval="bm25")
        for threshold in (-0.1, math.nan, math.inf):
            with self.subTest(threshold=threshold), self.assertRaisesRegex(ValueError, "min-score"):
                query_index_with_trace(self.index, "报销", retrieval="bm25", min_score=threshold)
        result = query_index_with_trace(self.index, "访客 登记", retrieval="bm25", min_score=1.5)
        self.assertEqual([item["path"] for item in result["candidates"]], ["E.txt"])
