import unittest

from deeprag import ChunkingError, split_document


class ChunkingTests(unittest.TestCase):
    def test_markdown_source_coordinates(self):
        source = "# 制度\n总则\n\n## 报销\n甲乙丙丁戊己庚辛壬"
        pieces = split_document(source.encode(), "报销.md", max_chars=8)
        self.assertEqual(
            [(p["body"], p["section"], p["line_start"], p["line_end"]) for p in pieces],
            [
                ("# 制度\n总则", "制度", 1, 2),
                ("## 报销", "制度 / 报销", 4, 4),
                ("甲乙丙丁戊己庚辛", "制度 / 报销", 5, 5),
                ("壬", "制度 / 报销", 5, 5),
            ],
        )

    def test_empty_input(self):
        with self.assertRaisesRegex(ChunkingError, "^文档没有可切分的文本$"):
            split_document(b"\n ", "empty.txt")

    def test_chunk_limit(self):
        with self.assertRaisesRegex(ChunkingError, "8192"):
            split_document(b"x" * 8193, "long.txt", max_chars=1)
