"""为两个只读规划器和独立的提议流程采集可离线复判的记录。"""
import argparse
from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
from time import perf_counter
from unittest.mock import patch
from uuid import uuid4

from agentcore import ChatCompletionsAdapter, ToolRegistry
from agenteval.business import load_cases, score_business
from app.core.config import Settings
from app.services import agent, agentcore_tasks
from scripts import agent_business as business


@contextmanager
def observe_model(row):
    rounds = row["model_rounds"] = []
    invoke = ToolRegistry.invoke_async

    class MeasuredChat(ChatCompletionsAdapter):
        async def complete(self, messages, tools, *, remaining_seconds):
            started = perf_counter()
            event = {"tools": [tool["name"] for tool in tools]}
            rounds.append(event)
            try:
                reply = await super().complete(messages, tools, remaining_seconds=remaining_seconds)
                event["reply"] = "final_text" if isinstance(reply, str) else "tool_calls"
                if isinstance(reply, tuple):
                    event["requested"] = [{"name": c.name, "arguments": c.arguments} for c in reply]
                return reply
            except Exception as exc:
                event["error"] = type(exc).__name__
                raise
            finally:
                event["usage"] = self.last_usage
                event["elapsed_ms"] = round((perf_counter() - started) * 1000, 2)

    async def observed(registry, name, arguments, *, remaining_seconds):
        # 在注册表校验前记录真实尝试；即使参数非法也能区分选错工具和传错参数。
        calls = row["calls"]
        calls.append({"name": name, "arguments": dict(arguments)})
        if len(calls) > agent.MAX_STEPS:
            raise ValueError("超出共同工具调用预算")
        return await invoke(registry, name, arguments, remaining_seconds=remaining_seconds)

    # 此命令在独立进程内逐题串行发请求，观察范围仅覆盖当前模型运行。
    with patch.object(agentcore_tasks, "ChatCompletionsAdapter", MeasuredChat), patch.object(
        ToolRegistry, "invoke_async", observed
    ):
        yield


def skipped(case, reason):
    return {"id": case["id"], "status": "not_executed", "reason": reason, "calls": [], "state": {}}


def paired(case, settings):
    with ExitStack() as stack:
        try:
            clients = business.prepare(stack)
        except Exception as exc:
            reason = f"共同环境准备失败：{type(exc).__name__}"
            return skipped(case, reason), skipped(case, reason)
        # 两次请求复用相同登录会话与同一批任务，比较中只有规划器变化。
        rules = business.collect(case, clients)
        if not settings.rag_chat_model or not settings.rag_chat_url:
            model = skipped(case, "缺少聊天模型配置")
        else:
            model = business.collect(case, clients, planner="agentcore", observe_model=observe_model)
        return rules, model


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")


def compare(output_dir):
    settings = Settings()
    dataset, source_digest = load_cases(business.DATA.read_bytes())
    if dataset["fixture"] != "two-orgs-bound-owner-v1":
        raise ValueError("未知测试数据版本")
    comparison_id = uuid4().hex
    destination = output_dir / comparison_id
    destination.mkdir(parents=True)
    configuration = {
        "comparison_id": comparison_id, "started_at": datetime.now(timezone.utc).isoformat(),
        "fixture": dataset["fixture"], "source_sha256": source_digest, "database": "isolated MySQL",
        "readonly_tools": ["my_tasks", "task_stats"], "actor": "owner",
        "timeout_seconds": agent.TIMEOUT_SECONDS, "max_tool_calls": agent.MAX_STEPS,
        "chat_model": settings.rag_chat_model or None, "model_timeout_seconds": settings.rag_chat_timeout,
        "token_price": None,
    }
    save(destination / "config.json", configuration)
    groups = {}
    for group in ("readonly", "write"):
        snapshot = {**dataset, "cases": [c for c in dataset["cases"] if c["group"] == group]}
        path = destination / f"{group}-dataset.json"
        save(path, snapshot)
        groups[group] = load_cases(path.read_bytes())

    # 两份快照均已写入并计算指纹；后续失败或跳过的场景仍保留在原分母中。
    rows = {"rules": [], "agentcore": [], "proposals": []}
    for case in groups["readonly"][0]["cases"]:
        rules, model = paired(case, settings)
        rows["rules"].append(rules)
        rows["agentcore"].append(model)
    rows["proposals"] = [business.collect(case) for case in groups["write"][0]["cases"]]

    summary = {"readonly": {}, "write": {}}
    for target, cases in rows.items():
        group = "write" if target == "proposals" else "readonly"
        run_path = destination / f"{target}-run.json"
        save(run_path, {"schema_version": 1, "run_id": f"{comparison_id}-{target}",
                        "dataset_sha256": groups[group][1], "target": target, "cases": cases})
        score = score_business(destination / f"{group}-dataset.json", run_path)
        save(destination / f"{target}-score.json", score)
        summary[group][target] = score["groups"][group]
    save(destination / "comparison.json", summary)
    return destination, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    destination, summary = compare(parser.parse_args().output_dir)
    print(destination)
    return int(any(row["passed"] != row["applicable"] for group in summary.values() for row in group.values()))


if __name__ == "__main__":
    raise SystemExit(main())
