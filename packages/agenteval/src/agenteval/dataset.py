"""读取固定检索题集，核对人工标注与题集内的原文。"""
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re


DATASET_PATH = Path(__file__).with_name("data") / "retrieval-v1.json"


def _has_text(value):
    return isinstance(value, str) and bool(value.strip())


def _source_lines(documents):
    if not isinstance(documents, dict) or not documents:
        raise ValueError("题集 documents 必须包含原文")
    lines = {}
    names = set()
    for name, body in documents.items():
        # 运行器会把语料写入临时目录。只接受 Windows 和 POSIX 都能区分的单个文件名。
        path = PureWindowsPath(name)
        if (re.search(r'[<>:"/\\|?*\x00-\x1f]', name) or path.is_reserved()
                or path.suffix.lower() not in {".md", ".txt"} or name.casefold() in names):
            raise ValueError(f"题集原文文件名无效或重名：{name!r}")
        if not _has_text(body):
            raise ValueError(f"{name} 缺少原文")
        lines[name] = body.splitlines()
        names.add(name.casefold())
    return lines


def _check_evidence(item, sources, case_id):
    if not isinstance(item, dict):
        raise ValueError(f"{case_id} 证据格式无效")
    path, first, last, text = (item.get(k) for k in ("path", "line_start", "line_end", "text"))
    if (not isinstance(path, str) or path not in sources
            or type(first) is not int or type(last) is not int
            or not 1 <= first <= last <= len(sources[path]) or not _has_text(text)):
        raise ValueError(f"{case_id} 证据来源、行号或摘录无效")
    # 坐标使用原文从 1 开始的闭区间。还要核对行数，避免过宽的坐标掩盖错标。
    passage = "\n".join(sources[path][first - 1:last])
    if text.count("\n") != last - first or text not in passage:
        raise ValueError(f"{case_id} 证据摘录与 {path} 第 {first}–{last} 行不符")


def load_dataset_bytes(raw: bytes):
    # Git 在 Windows 常自动检出为 CRLF；只规范化文件换行，语料和标注均参与指纹计算。
    normalized = raw.replace(b"\r\n", b"\n")
    dataset = json.loads(normalized.decode("utf-8"))
    if not isinstance(dataset, dict):
        raise ValueError("题集必须是 JSON 对象")
    sources = _source_lines(dataset.get("documents"))
    cases = dataset.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("题集 cases 必须是非空列表")
    ids = set()
    for case in cases:
        if not isinstance(case, dict) or not _has_text(case.get("id")):
            raise ValueError("题目缺少题号")
        case_id = case["id"]
        if case_id in ids:
            raise ValueError(f"题号重复：{case_id}")
        ids.add(case_id)
        if not _has_text(case.get("question")):
            raise ValueError(f"{case_id} 缺少问题")
        evidence = case.get("evidence")
        if not isinstance(evidence, list) or "expected_answer" not in case:
            raise ValueError(f"{case_id} 缺少证据列表或预期答案字段")
        status = case.get("expected_status")
        if status == "insufficient":
            if evidence or case["expected_answer"] is not None:
                raise ValueError(f"{case_id} 拒答题应标注空证据和 null 答案")
        elif status == "answered":
            if not evidence or not _has_text(case["expected_answer"]):
                raise ValueError(f"{case_id} 有依据题须提供证据和预期答案")
            for item in evidence:
                _check_evidence(item, sources, case_id)
        else:
            raise ValueError(f"{case_id} 预期回答状态无效")
    return dataset, hashlib.sha256(normalized).hexdigest()


def load_dataset(path=DATASET_PATH):
    return load_dataset_bytes(Path(path).read_bytes())
