"""Read-only delivery diagnostics. Run from backend with python -m scripts.operations."""
import argparse
import json
import sys
from collections import defaultdict

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import DatabaseSettings
from app.db.session import create_database_engine
from app.db.testing import TestDatabaseSafetyError, create_test_database_engine
from app.models import AgentRun, AgentStep, Proposal, RagRequest, Version


def database_report(session):
    def states(model):
        return dict(session.execute(select(model.state, func.count()).group_by(model.state)).all())

    usage = []
    for field in ("embedding_tokens", "prompt_tokens", "completion_tokens", "total_tokens"):
        value = RagRequest.usage[field].as_integer()
        usage.extend([func.sum(value).label(field), func.count(value).label(field + "_samples")])
    query = select(RagRequest.embedding_model, RagRequest.answer_model,
                   func.count().label("requests"), *usage).group_by(
                       RagRequest.embedding_model, RagRequest.answer_model)
    tools = select(AgentStep.tool, AgentStep.state, func.count().label("steps")).group_by(
        AgentStep.tool, AgentStep.state)
    return {"document_versions": states(Version), "agent_runs": states(AgentRun),
            "agent_proposals": states(Proposal), "rag_requests": states(RagRequest),
            "agent_tools": [dict(row) for row in session.execute(tools).mappings()],
            "rag_usage": [dict(row) for row in session.execute(query).mappings()]}


def http_report(lines):
    groups = defaultdict(lambda: dict(requests=0, client_errors=0, server_errors=0,
                                      incomplete=0, total_ms=0))
    for line in lines:
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if not isinstance(record, dict) or record.get("event") != "http_request":
            continue
        group = groups[(record["method"], record["route"] or "<unmatched>")]
        group["requests"] += 1
        status = record["status"]
        group["incomplete"] += status is None
        group["client_errors"] += status is not None and 400 <= status < 500
        group["server_errors"] += status is not None and status >= 500
        group["total_ms"] += record["elapsed_ms"]
    rows = []
    for (method, route), group in sorted(groups.items()):
        group["mean_ms"] = round(group.pop("total_ms") / group["requests"], 2)
        group["server_error_rate"] = round(group["server_errors"] / group["requests"], 4)
        rows.append(dict(method=method, route=route, **group))
    return rows


def main():
    parser = argparse.ArgumentParser(description="运维汇总（所有组织，仅供运维账号使用）")
    subcommands = parser.add_subparsers(dest="command", required=True)
    subcommands.add_parser("http", help="从标准输入读取 JSON 请求日志")
    db = subcommands.add_parser("database", help="按当前一致性读视图汇总数据库记录")
    db.add_argument("--target", choices=("test", "dev"), required=True)
    args = parser.parse_args()
    if args.command == "http":
        report = http_report(sys.stdin)
    else:
        try:
            engine = create_test_database_engine() if args.target == "test" else create_database_engine(DatabaseSettings())
            try:
                with Session(engine) as session:
                    report = database_report(session)
            finally:
                engine.dispose()
        except (ValidationError, TestDatabaseSafetyError, SQLAlchemyError):
            parser.exit(1, "无法读取目标库，请检查配置、权限及迁移状态。\n")
    print(json.dumps(report, ensure_ascii=False, indent=2, default=int))


if __name__ == "__main__":
    main()
