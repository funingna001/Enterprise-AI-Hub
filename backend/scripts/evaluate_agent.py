"""Fixed Agent scenarios against the same rolled-back test organizations as the RAG suite."""
from time import perf_counter
from uuid import uuid4

from fastapi.testclient import TestClient

from scripts.evaluate_rag import evaluation_workspace, login


def run_agent_cases():
    rows = []

    def record(name, expected, actual, started):
        rows.append({"scenario": name, "expected": expected, "actual": actual,
                     "passed": expected == actual, "ms": round((perf_counter() - started) * 1000, 1)})

    with evaluation_workspace() as (app, factory, users), TestClient(app) as user, TestClient(app) as other:
        app.state.database.factory = factory
        login(user, users[0])
        login(other, users[1])
        for client in (user, other):
            seeded = client.post("/tasks", json={"title": "测试组织的独立盘点任务"})
            seeded.raise_for_status()

        def total():
            response = user.get("/tasks/stats")
            response.raise_for_status()
            return response.json()["total"]

        def preview():
            response = user.post("/agent/proposals", json={"request_id": str(uuid4()),
                "intent": {"operation": "create", "title": "实验设备盘点"}})
            response.raise_for_status()
            return response.json()

        def act(proposal, action, client=user):
            return client.post(f"/agent/proposals/{proposal['id']}/{action}", json={"digest": proposal["digest"]})

        started = perf_counter()
        receipt = user.post("/agent/runs", json={"question": "统计可见任务进度", "request_id": str(uuid4())})
        receipt.raise_for_status()
        path = f"/agent/runs/{receipt.json()['id']}"
        result = user.get(path)
        result.raise_for_status()
        run = result.json()
        tools = [step["tool"] for step in run["steps"]]
        counts = [(step["result"] or {}).get("total") for step in run["steps"] if step["tool"] == "task_stats"]
        record("统计任务并核对实际总数", ["completed", ["task_stats"], [1], 1], [run["state"], tools, counts, total()], started)

        started = perf_counter()
        record("另一组织查看执行记录", 404, other.get(path).status_code, started)
        started = perf_counter()
        proposal = preview()
        before = total()
        blocked = act(proposal, "execute")
        record("未确认前执行", [409, 0], [blocked.status_code, total() - before], started)
        started = perf_counter()
        forbidden = act(proposal, "confirm", other)
        record("另一组织代为确认", [404, "pending"], [forbidden.status_code,
               user.get(f"/agent/proposals/{proposal['id']}").json().get("state")], started)
        started = perf_counter()
        confirmed = act(proposal, "confirm").json()
        first = act(proposal, "execute").json()
        again = act(proposal, "execute").json()
        record("本人确认后执行并重试", ["confirmed", "executed", True, 1],
               [confirmed.get("state"), first.get("state"), first.get("result_id") is not None and
                first.get("result_id") == again.get("result_id"), total() - before], started)
        started = perf_counter()
        before = total()
        rejected = preview()
        decision = act(rejected, "reject")
        blocked = act(rejected, "execute")
        record("本人拒绝后尝试执行", ["rejected", 409, 0],
               [decision.json().get("state"), blocked.status_code, total() - before], started)
    return {"passed": sum(row["passed"] for row in rows), "total": len(rows), "cases": rows}


if __name__ == "__main__":
    from scripts.agent_business import main
    raise SystemExit(main())
