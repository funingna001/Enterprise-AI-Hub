from collections import Counter
from heapq import nlargest
import math
import re

from .embeddings import ProcessingError, validate_vectors


def _top_chunks(scored, top_k):
    # 两种策略均用稳定的片段编号打破同分，输入迭代顺序不影响结果。
    return nlargest(top_k, scored, key=lambda item: (item[0], -item[1]))


def rank(rows, query_vector, dimension, top_k, min_score):
    validate_vectors([query_vector], 1, dimension)
    norm = math.hypot(*query_vector)
    if not norm:
        raise ProcessingError("问题向量无效")

    def scored():
        for chunk_id, body, vector in rows:
            validate_vectors([vector], 1, dimension)
            length = math.hypot(*vector)
            if length:
                score = sum((a / norm) * (b / length) for a, b in zip(query_vector, vector, strict=True))
                if score >= min_score:
                    yield score, chunk_id, body

    return _top_chunks(scored(), top_k)


def excerpt_context(ranked, remaining):
    context = {}
    for _, chunk_id, body in ranked:
        if len(body) <= remaining:
            context[chunk_id] = body
            remaining -= len(body)
        elif not context:
            # 超出预算时仅保留完整句子，避免把半截条件作为依据。
            end = max((m.end() for m in re.finditer(r"[。！？.!?\n]", body[:remaining])), default=0)
            if end:
                context[chunk_id] = body[:end]
                remaining -= end
    return context


_STOP_WORDS = {"什么", "多少", "如何", "哪些", "需要", "可以", "请问", "怎么", "是否", "的是", "the", "what", "is"}


def _tokens(text):
    for part in re.findall(r"[a-z]+|[0-9]+|[\u3400-\u9fff]+", text.casefold()):
        if part.isascii():
            if part not in _STOP_WORDS:
                yield part
        else:
            for i in range(len(part) - 1):
                token = part[i:i + 2]
                if token not in _STOP_WORDS:
                    yield token


def terms(text):
    return set(_tokens(text))


def rank_bm25(rows, question, top_k, min_score=0.0):
    """在传入的 (片段编号, 正文) 候选内计算 BM25，返回与余弦相同的三元组。"""
    query_terms = sorted(terms(question))
    if not query_terms:
        return []
    documents = []
    document_frequency = Counter()
    total_length = 0
    for chunk_id, body in rows:
        counts = Counter(_tokens(body))
        length = counts.total()
        total_length += length
        # 即使一个词在同一片段出现多次，文档频率也只加一。
        document_frequency.update(counts.keys())
        documents.append((chunk_id, body, counts, length))
    if not total_length:
        return []

    size = len(documents)
    average_length = total_length / size
    weights = {term: math.log1p((size - df + 0.5) / (df + 0.5))
               for term in query_terms if (df := document_frequency[term])}
    k1, b = 1.2, 0.75
    scored = []
    for chunk_id, body, counts, length in documents:
        normalization = k1 * (1 - b + b * length / average_length)
        score = sum(weight * tf * (k1 + 1) / (tf + normalization)
                    for term, weight in weights.items() if (tf := counts[term]))
        if score > 0 and score >= min_score:
            scored.append((score, chunk_id, body))
    return _top_chunks(scored, top_k)


def extract(question, context):
    keys = terms(question)
    best = []
    for chunk_id, body in context.items():
        for match in re.finditer(r"[^。！？!?\n]+[。！？!?]?", body):
            sentence = match.group().strip()
            if not sentence or sentence.startswith("#"):
                continue
            overlap = len(keys & terms(sentence))
            # A shared topic word alone is weak evidence for a different fact.
            if overlap and overlap / len(keys) >= 0.45:
                offset = body.index(sentence, match.start())
                best.append((overlap, [chunk_id, offset, offset + len(sentence)]))
    if not best:
        return []
    # One self-contained passage keeps the default answer concise.
    return [max(best, key=lambda item: item[0])[1]]
