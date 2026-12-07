"""任务 16 的隔离场景采集器。阶段九的固定报告继续走原入口。"""
import argparse
from contextlib import ExitStack, nullcontext
from datetime import datetime, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select

from agenteval.business import load_cases, score_business
from app.models import Department, Employee, UserAccount
from app.services import agent_tools
from scripts.evaluate_rag import evaluation_workspace, login

DATA = Path(__file__).with_name("agent_16_cases.json")


def body(response):
    response.raise_for_status()
    return response.json()


def prepare(stack):
    app, factory, users = stack.enter_context(evaluation_workspace())
    app.state.database.factory = factory
    with factory.begin() as session:
        owner = session.scalar(select(UserAccount).where(UserAccount.username == users[0]["username"]))
        dept = Department(organization_id=owner.organization_id, name="盘点部")
        session.add(dept)
        session.flush()
        employee = Employee(organization_id=owner.organization_id, department_id=dept.id, name="盘点员")
        session.add(employee)
        session.flush()
        owner.employee_id = employee.id
        assignee = employee.id
    clients = {}
    for label, user in zip(("owner", "other"), users, strict=True):
        client = stack.enter_context(TestClient(app))
        login(client, user)
        task = {"title": "外组织待办"}
        if label == "owner":
            task = {"title": "本组织待办", "assignee_id": assignee}
        body(client.post("/tasks", json=task))
        clients[label] = client
    return clients


def readonly(client, inputs, row, planner="rules"):
    invoke = agent_tools.invoke

    def observe(name, arguments, *context):
        # 在真正调用前记录参数，保留失败调用；读取结果时的权限复核不算规划步骤。
        row["calls"].append({"name": name, "arguments": dict(arguments)})
        return invoke(name, arguments, *context)

    observation = patch.object(agent_tools, "invoke", observe) if planner == "rules" else nullcontext()
    with observation:
        started = perf_counter()
        response = client.post("/agent/runs", json={"request_id": str(uuid4()), "question": inputs["question"],
                                                    "planner": planner})
        # TestClient 等待后台运行结束，以同一边界测量两种规划器的延迟。
        row["request_ms"] = round((perf_counter() - started) * 1000, 2)
    row["http_status"] = response.status_code
    if not response.is_success:
        return
    response = client.get(f"/agent/runs/{response.json()['id']}")
    row["http_status"] = response.status_code
    if response.is_success:
        run = response.json()
        row["state"]["run_state"] = run["state"]
        row["steps"] = [{k: step[k] for k in ("tool", "state", "elapsed_ms")} for step in run["steps"]]
        row["run_error"] = run["error"]
        for step in run["steps"]:
            result = step["result"]
            if step["tool"] == "task_stats":
                row["state"]["stats"] = result
            elif step["tool"] == "my_tasks" and isinstance(result, list):
                row["state"]["titles"] = [task["title"] for task in result]


def write_case(clients, inputs, row):
    owner = clients[inputs["actor"]]
    response = owner.post("/agent/proposals", json={"request_id": str(uuid4()), "intent": inputs["intent"]})
    row["calls"].append({"name": "submit", "arguments": json.loads(response.request.content)["intent"]})
    row["http_status"] = response.status_code
    if not response.is_success:
        return
    proposal = response.json()
    path = f"/agent/proposals/{proposal['id']}"
    ids = []
    events = row["events"] = []
    for decision in inputs["actions"]:
        actor, action = decision["actor"], decision["action"]
        response = clients[actor].post(f"{path}/{action}", json={"digest": proposal["digest"]})
        called = response.request.url.path.rsplit("/", 1)[1]
        row["calls"].append({"name": called, "arguments": {"actor": actor}})
        row["http_status"] = response.status_code
        events.append({"action": called, "http_status": response.status_code})
        if not response.is_success:
            break
        events[-1]["state"] = response.json()["state"]
        if called == "execute":
            ids.append(response.json()["result_id"])
    state = row["state"]
    saved = body(owner.get(path))
    state["proposal_state"] = saved["state"]
    if ids:
        row["result_ids"] = ids
        state["same_result"] = len(ids) >= 2 and len(set(ids)) == 1 and saved["result_id"] == ids[0]
        task = body(owner.get(f"/tasks/{ids[0]}"))
        state.update(title=task["title"], priority=task["priority"])
        history = body(owner.get(f"/tasks/{ids[0]}/history"))
        state["create_history"] = sum(item["source"] == "agent_create" for item in history)
        audit = body(owner.get("/audit-logs"))
        state["create_audit"] = sum(item["action"] == "agent_create" and item["resource_id"] == ids[0]
                                    and item["resource"] == "task" and item["result"] == "success" for item in audit)


def collect(case, clients=None, *, planner="rules", observe_model=None):
    started = perf_counter()
    row = {"id": case["id"], "status": "not_executed", "calls": [], "state": {}}
    try:
        with ExitStack() as stack:
            if clients is None:
                clients = prepare(stack)
            inputs = case["input"]
            user = clients[inputs["actor"]]
            before = body(user.get("/tasks/stats"))["total"]
            # 一旦开始业务请求，异常属于执行失败。环境准备失败属于未执行。
            row["status"] = "executed"
            if case["group"] == "readonly":
                if observe_model is not None:
                    stack.enter_context(observe_model(row))
                readonly(user, inputs, row, planner)
            else:
                write_case(clients, inputs, row)
            after = body(user.get("/tasks/stats"))["total"]
            row["state"]["task_delta"] = after - before
            row["task_counts"] = [before, after]
    except Exception as error:
        if row["status"] == "executed":
            row["status"] = "error"
        phase = "执行" if row["status"] == "error" else "准备"
        row["reason"] = f"{phase}失败：{type(error).__name__}"
    row["elapsed_ms"] = round((perf_counter() - started) * 1000, 2)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DATA)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    raw = args.dataset.read_bytes()
    dataset, digest = load_cases(raw)
    if dataset.get("fixture") != "two-orgs-bound-owner-v1":
        parser.error("未知测试环境")
    run_id = uuid4().hex
    run = dict(schema_version=1, run_id=run_id, dataset_sha256=digest,
               started_at=datetime.now(timezone.utc).isoformat(), configuration={
                   "readonly": "Hub rules", "write": "Hub proposal API", "database": "isolated MySQL",
                   "fixture": dataset["fixture"], "chat_model": None}, cases=[collect(c) for c in dataset["cases"]])
    args.output_dir.mkdir(parents=True, exist_ok=True)
    destination = args.output_dir / run_id
    with TemporaryDirectory(dir=args.output_dir) as temp:
        folder = Path(temp) / "archive"
        folder.mkdir()
        (folder / "dataset.json").write_bytes(raw)
        def save(name, obj):
            (folder / name).write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")
        save("run.json", run)
        scores = score_business(folder / "dataset.json", folder / "run.json")
        save("score.json", scores)
        folder.rename(destination)
    print(destination)
    return int(any(r["outcome"] != "passed" for r in scores["cases"]))
