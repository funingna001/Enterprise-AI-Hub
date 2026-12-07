"""逐题调用检索目标，保存可离线复核的原始运行记录。"""

import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter
from uuid import uuid4


class InvalidResponse(ValueError):
    """仅用于本地契约校验，消息不得拼入接口响应。"""


def validate_usage(value):
    if not isinstance(value, dict) or not {"calls", "tokens"} <= value.keys():
        raise InvalidResponse("缺少用量字段")
    for key in ("calls", "tokens"):
        count = value[key]
        if count is not None and (type(count) is not int or count < 0):
            raise InvalidResponse("用量应为非负整数或 null")
    return {key: value[key] for key in ("calls", "tokens")}


class TargetError(Exception):
    """适配器可附上本题失败前已经观测到的用量。"""

    messages = {"embedding_error": "向量调用失败", "timeout": "检索目标调用超时",
                "index_error": "索引准备失败，未执行本题查询"}

    def __init__(self, code, usage=None):
        super().__init__(self.messages[code])
        self.code = code
        self.usage = validate_usage(usage) if usage is not None else {"calls": None, "tokens": None}


def _passage(item):
    if not isinstance(item, dict):
        raise InvalidResponse("来源格式错误")
    for field in ("path", "text"):
        if not isinstance(item.get(field), str) or not item[field].strip():
            raise InvalidResponse("来源缺少路径或摘录")
    if not isinstance(item.get("section"), str):
        raise InvalidResponse("缺少章节")
    start, end = item.get("line_start"), item.get("line_end")
    if type(start) is not int or type(end) is not int or not 1 <= start <= end:
        raise InvalidResponse("无效的原文行号")
    return {k: item[k] for k in ("path", "section", "line_start", "line_end", "text")}


def validate_response(value, usage):
    if not isinstance(value, dict) or value.get("status") not in ("answered", "insufficient"):
        raise InvalidResponse("未知回答状态")
    if not isinstance(value.get("answer"), str):
        raise InvalidResponse("缺少回答正文")
    if not isinstance(value.get("candidates"), list) or not isinstance(value.get("citations"), list):
        raise InvalidResponse("缺少候选或引用列表")
    candidates = []
    for rank, item in enumerate(value["candidates"], start=1):
        passage = _passage(item)
        score = item.get("score")
        if (type(item.get("rank")) is not int or item["rank"] != rank
                or type(score) not in (int, float) or not math.isfinite(score)):
            raise InvalidResponse("无效的候选排名或得分")
        candidates.append(dict(rank=rank, score=score, **passage))
    return dict(status=value["status"], answer=value["answer"], candidates=candidates,
                citations=[_passage(item) for item in value["citations"]],
                usage=usage, error=None)


def _failure(code, message, usage=None):
    return dict(status="error", answer=None, candidates=[], citations=[],
                usage=usage if usage is not None else {"calls": None, "tokens": None},
                error={"type": code, "message": message})


def _ask_once(ask, question):
    started = perf_counter()
    try:
        response = ask(question)
    except TargetError as error:
        result = _failure(error.code, TargetError.messages[error.code], error.usage)
    except TimeoutError:
        result = _failure("timeout", "检索目标调用超时")
    except Exception:
        # 只隔离当前题。第三方异常可能带 URL、请求体或凭据，使用固定诊断。
        result = _failure("target_error", "检索目标调用失败")
    else:
        elapsed = (perf_counter() - started) * 1000
        usage = None
        try:
            # 即使引用格式有误，已从供应商取得的合法用量仍属于本题。
            usage = validate_usage(response.get("usage") if isinstance(response, dict) else None)
            result = validate_response(response, usage)
        except InvalidResponse as error:
            result = _failure("invalid_response", str(error), usage)
        except OverflowError:
            result = _failure("invalid_response", "候选得分超出范围", usage)
        return dict(elapsed_ms=elapsed, **result)
    return dict(elapsed_ms=(perf_counter() - started) * 1000, **result)


def run(dataset, dataset_sha256, configuration, ask, output_dir):
    """运行已校验的题集。configuration 由调用方显式挑选可公开的配置。"""
    return run_cases(dataset, dataset_sha256, configuration, lambda case: ask(case["question"]), output_dir)


def run_cases(dataset, dataset_sha256, configuration, ask_case, output_dir):
    """按题路由到对应身份；相同问题可以在不同可见范围内分别执行。"""
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    started_at = datetime.now(timezone.utc).isoformat()
    run_id = uuid4().hex
    rows = [dict(id=case["id"], **_ask_once(ask_case, case)) for case in dataset["cases"]]
    report = dict(schema_version=1, run_id=run_id, started_at=started_at,
                  dataset_sha256=dataset_sha256, configuration=configuration, cases=rows)
    destination = directory / f"run-{run_id}.json"
    staging = NamedTemporaryFile(mode="w", dir=directory, encoding="utf-8", suffix=".tmp",
                                 delete=False)
    temporary = Path(staging.name)
    try:
        with staging:
            json.dump(report, staging, ensure_ascii=False, allow_nan=False, indent=2)
            staging.write("\n")
        # 两种方式均原子创建最终名称，并在名称冲突时保留旧文件。
        if os.name == "nt":
            temporary.rename(destination)
        else:
            os.link(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    return destination
