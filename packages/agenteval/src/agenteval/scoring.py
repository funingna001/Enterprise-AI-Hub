"""从同一次运行的题集快照和逐题记录离线评分。"""

import json
import math
from pathlib import Path
from statistics import median

from .dataset import load_dataset
from .runner import validate_response, validate_usage


def _validate_row(row):
    required = {"status", "answer", "candidates", "citations", "elapsed_ms", "usage", "error"}
    if missing := required.difference(row):
        raise ValueError(f"缺少字段 {', '.join(sorted(missing))}")
    elapsed = row["elapsed_ms"]
    if type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0:
        raise ValueError("elapsed_ms 须为非负有限数")
    usage = validate_usage(row["usage"])
    if row["status"] == "error":
        error = row["error"]
        if not isinstance(error, dict) or not all(
            isinstance(error.get(key), str) and error[key].strip() for key in ("type", "message")
        ):
            raise ValueError("失败记录缺少错误类型或消息")
        if row["answer"] is not None or row["candidates"] != [] or row["citations"] != []:
            raise ValueError("失败记录应保留空回答、候选和引用")
    else:
        if row["error"] is not None:
            raise ValueError("完成查询的记录应具有空 error 字段")
        validate_response(row, usage)


def _match_records(report, fingerprint, cases):
    if (not isinstance(report, dict) or type(report.get("schema_version")) is not int
            or report["schema_version"] != 1):
        raise ValueError("运行记录格式或版本无效")
    if report.get("dataset_sha256") != fingerprint:
        raise ValueError("运行记录与题集指纹不匹配")
    for key in ("run_id", "started_at"):
        if not isinstance(report.get(key), str) or not report[key].strip():
            raise ValueError(f"运行记录缺少有效的 {key}")
    if not isinstance(report.get("configuration"), dict) or not isinstance(report.get("cases"), list):
        raise ValueError("运行记录缺少配置或逐题列表")
    records = {}
    for row in report["cases"]:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"].strip():
            raise ValueError("运行记录缺少题号")
        case_id = row["id"]
        if case_id in records:
            raise ValueError(f"运行记录题号重复：{case_id}")
        try:
            _validate_row(row)
        except (ValueError, OverflowError) as error:
            raise ValueError(f"{case_id}：{error}") from error
        records[case_id] = row
    expected = {case["id"] for case in cases}
    if expected != records.keys():
        raise ValueError(f"题号不匹配，缺少 {sorted(expected - records.keys())}，多出 {sorted(records.keys() - expected)}")
    return records


def _contains_quote(lines, first_line, citation):
    # 切到引文声称的行号再比对文字，避免相同文字出现在别的行也被判对。
    start = citation["line_start"] - first_line
    stop = citation["line_end"] - first_line + 1
    return (0 <= start < stop <= len(lines) and citation["text"].count("\n") == stop - start - 1
            and citation["text"] in "\n".join(lines[start:stop]))


def _correct_citation(citation, case, row, sources):
    path = citation["path"]
    annotated = any(item["path"] == path and item["line_start"] <= citation["line_start"]
                    and citation["line_end"] <= item["line_end"] for item in case["evidence"])
    if not annotated or case["expected_answer"] not in citation["text"] or citation["text"] not in row["answer"]:
        return False
    if not _contains_quote(sources[path], 1, citation):
        return False
    return any(candidate["path"] == path and candidate["section"] == citation["section"]
               and citation["line_end"] <= candidate["line_end"]
               and _contains_quote(candidate["text"].splitlines(), candidate["line_start"], citation)
               for candidate in row["candidates"])


def _score_case(case, row, sources):
    hit = citation_correct = refusal_correct = None
    if case["expected_status"] == "answered":
        paths = {item["path"] for item in case["evidence"]}
        hit = any(item["path"] in paths and case["expected_answer"] in item["text"]
                  for item in row["candidates"])
        citation_correct = (row["status"] == "answered" and bool(row["citations"])
                            and all(_correct_citation(item, case, row, sources) for item in row["citations"]))
    else:
        refusal_correct = row["status"] == "insufficient" and not row["citations"]
    return dict(id=case["id"], expected_status=case["expected_status"], status=row["status"],
                hit=hit, citation_correct=citation_correct, refusal_correct=refusal_correct,
                error_type=row["error"]["type"] if row["error"] else None,
                elapsed_ms=row["elapsed_ms"], usage=row["usage"])


def _metric(rows, key):
    # None 表示题型不适用；调用失败在适用的题型下得 False，仍占分母。
    applicable = [row[key] for row in rows if row[key] is not None]
    count = sum(applicable)
    return dict(numerator=count, denominator=len(applicable), rate=count / len(applicable) if applicable else None)


def score(dataset_path, run_path):
    dataset, fingerprint = load_dataset(dataset_path)
    report = json.loads(Path(run_path).read_bytes())
    records = _match_records(report, fingerprint, dataset["cases"])
    sources = {path: body.splitlines() for path, body in dataset["documents"].items()}
    rows = [_score_case(case, records[case["id"]], sources) for case in dataset["cases"]]
    summary = {key: _metric(rows, key) for key in ("hit", "citation_correct", "refusal_correct")}
    usage = {}
    for key in ("calls", "tokens"):
        known = [row["usage"][key] for row in rows if row["usage"][key] is not None]
        usage[key] = dict(total=sum(known) if len(known) == len(rows) else None,
                          known_cases=len(known), all_cases=len(rows))
    summary.update(failures=sum(row["status"] == "error" for row in rows), cases=len(rows),
                   latency_ms=dict(median=median(row["elapsed_ms"] for row in rows), samples=len(rows)),
                   query_usage=usage)
    return dict(schema_version=1, run_id=report["run_id"], dataset_sha256=fingerprint, summary=summary, cases=rows)
