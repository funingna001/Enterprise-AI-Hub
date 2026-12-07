import pytest
from fastapi import HTTPException
from app.services.documents import MAX_BYTES, validate_file
from app.services.document_worker import split_document
from types import SimpleNamespace
from app.services.document_index import HttpEmbeddings, ProcessingError, validate_vectors


@pytest.mark.parametrize("name,data,code", [
    ("scan.pdf", b"%PDF", 415), ("scan.txt", b"%PDF-1.7", 415), ("a.txt", b"x" * (MAX_BYTES + 1), 413),
    ("a.md", b"\xff", 415), ("a.txt", b"a\0b", 415), ("../a.txt", b"x", 422),
])
def test_invalid_file(name, data, code):
    with pytest.raises(HTTPException) as exc:
        validate_file(name, data)
    assert exc.value.status_code == code


def test_unconfigured_provider_reports_actionable_failure():
    provider = HttpEmbeddings(SimpleNamespace(embedding_url=None, embedding_model="", embedding_dimension=0, embedding_key=None))
    with pytest.raises(ProcessingError, match="尚未配置"):
        provider.embed(["hello"])


def test_source_and_limits():
    validate_file("ok.txt", b"x" * MAX_BYTES)
    text = "# 项目\n\n## 计划\n" + "文" * 1500
    pieces = split_document(text.encode(), "test.md")
    assert pieces[-1]["section"] == "项目 / 计划"
    assert pieces[-1]["line_end"] == 4
    assert all(len(p["body"]) <= 1000 for p in pieces)
    with pytest.raises(ProcessingError, match="^文档没有可切分的文本$"):
        split_document(b"\n ", "empty.txt")
    with pytest.raises(ProcessingError):
        validate_vectors([[float("nan")]], 1, 1)


def test_markdown_chunk_bodies_sections_and_source_lines():
    source = "# 制度\n总则\n\n## 报销\n甲乙丙丁戊己庚辛壬"
    pieces = split_document(source.encode("utf-8"), "报销.md", max_chars=8)
    # 坐标用于打开原文，同一行切出的两个片段都指向第 5 行。
    assert [(p["body"], p["section"], p["line_start"], p["line_end"]) for p in pieces] == [
        ("# 制度\n总则", "制度", 1, 2),
        ("## 报销", "制度 / 报销", 4, 4),
        ("甲乙丙丁戊己庚辛", "制度 / 报销", 5, 5),
        ("壬", "制度 / 报销", 5, 5),
    ]


def test_experimental_chunk_size_preserves_original_line_numbers():
    pieces = split_document(b"abcde\nfgh", "sample.txt", max_chars=3)
    assert [(p["body"], p["line_start"], p["line_end"]) for p in pieces] == [
        ("abc", 1, 1), ("de", 1, 1), ("fgh", 2, 2)]
    with pytest.raises(ValueError):
        split_document(b"x", "sample.txt", max_chars=0)
