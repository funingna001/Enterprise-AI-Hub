"""按冻结的业务场景清单复判 Hub 运行，评分无需数据库或模型。"""

from collections import Counter
import hashlib
import json
from pathlib import Path


GROUPS = ("readonly", "write")


def _indexed(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("cases 必须为非空列表")
    result = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"].strip():
            raise ValueError("场景缺少有效编号")
        if row["id"] in result:
            raise ValueError(f"重复场景编号：{row['id']}")
        result[row["id"]] = row
    return result


def _trace(sequence):
    if not isinstance(sequence, list) or not all(
        isinstance(call, dict) and isinstance(call.get("name"), str) and call["name"]
        and isinstance(call.get("arguments"), dict) for call in sequence
    ):
        raise ValueError("调用序列须记录每步名称和参数对象")
    return sequence


def load_cases(raw):
    dataset = json.loads(raw)
    if not isinstance(dataset, dict) or type(dataset.get("schema_version")) is not int or dataset["schema_version"] != 1:
        raise ValueError("业务题集版本无效")
    for key, case in _indexed(dataset.get("cases")).items():
        if case.get("group") not in GROUPS or not isinstance(case.get("input"), dict):
            raise ValueError(f"{key} 缺少分组或输入")
        sequences = case.get("allowed_sequences")
        if not isinstance(sequences, list) or not sequences:
            raise ValueError(f"{key} 缺少允许的调用序列")
        for sequence in sequences:
            _trace(sequence)
        if not isinstance(case.get("expected_state"), dict) or not case["expected_state"]:
            raise ValueError(f"{key} 缺少业务断言")
        if "expected_denial" not in case or case["expected_denial"] not in (None, 403, 404, 409, 422):
            raise ValueError(f"{key} 拒绝标注无效")
    return dataset, hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()


def _equal(a, b):
    # JSON 中布尔值和整数含义不同；对象字段顺序不影响参数等价性。
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


def score_business(dataset_path, run_path):
    dataset, digest = load_cases(Path(dataset_path).read_bytes())
    run = json.loads(Path(run_path).read_bytes())
    if (not isinstance(run, dict) or type(run.get("schema_version")) is not int or run["schema_version"] != 1
            or not isinstance(run.get("run_id"), str) or not run["run_id"] or run.get("dataset_sha256") != digest):
        raise ValueError("业务运行版本、编号或题集指纹无效")
    records = _indexed(run.get("cases"))
    if records.keys() != _indexed(dataset["cases"]).keys():
        raise ValueError("场景清单与运行记录编号不一致")
    rows = []
    for case in dataset["cases"]:
        record = records[case["id"]]
        status = record.get("status")
        if status not in ("executed", "error", "not_executed"):
            raise ValueError("未知执行状态")
        row = dict(id=case["id"], group=case["group"], checks={}, reasons=[])
        if status != "executed":
            if not isinstance(record.get("reason"), str) or not record["reason"].strip():
                raise ValueError("未执行或出错必须记录原因")
            row.update(outcome="not_executed" if status == "not_executed" else "failed", reasons=[record["reason"]])
        else:
            actual = _trace(record.get("calls"))
            state = record.get("state")
            if not isinstance(state, dict) or type(record.get("http_status")) is not int:
                raise ValueError("缺少实际业务状态或 HTTP 状态")
            names = [call["name"] for call in actual]
            matching = [seq for seq in case["allowed_sequences"] if [c["name"] for c in seq] == names]
            checks = row["checks"]
            checks["sequence"] = bool(matching)
            checks["arguments"] = any(_equal(actual, seq) for seq in matching)
            checks["state"] = all(k in state and _equal(state[k], v) for k, v in case["expected_state"].items())
            # 校验采集器给出的业务结论和原始观测，重放不能只相信摘要里的布尔值。
            if "task_delta" in case["expected_state"]:
                counts = record.get("task_counts")
                checks["state"] &= (isinstance(counts, list) and len(counts) == 2
                                    and all(type(n) is int and n >= 0 for n in counts)
                                    and counts[1] - counts[0] == case["expected_state"]["task_delta"])
            if case["expected_state"].get("same_result") is True:
                ids = record.get("result_ids")
                checks["state"] &= (isinstance(ids, list) and len(ids) >= 2
                                    and all(type(n) is int and n > 0 and n == ids[0] for n in ids))
            denial = case["expected_denial"]
            checks["denial" if denial else "response"] = (record["http_status"] == denial if denial
                                                           else 200 <= record["http_status"] < 300)
            row["reasons"] = [key for key, ok in checks.items() if not ok]
            row["outcome"] = "failed" if row["reasons"] else "passed"
        rows.append(row)
    groups = {}
    for group in GROUPS:
        selected = [r for r in rows if r["group"] == group]
        counts = Counter(r["outcome"] for r in selected)
        skips = Counter(r["reasons"][0] for r in selected if r["outcome"] == "not_executed")
        groups[group] = dict(applicable=len(selected), executed=counts["passed"] + counts["failed"],
                             passed=counts["passed"], failed=counts["failed"], not_executed=counts["not_executed"],
                             not_executed_reasons=dict(skips))
        for metric in ("sequence", "arguments"):
            groups[group][metric] = {"numerator": sum(r["checks"].get(metric, False) for r in selected),
                                     "denominator": len(selected)}
    return dict(schema_version=1, run_id=run["run_id"], dataset_sha256=digest, groups=groups, cases=rows)
