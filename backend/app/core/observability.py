"""One JSON record per HTTP request. Never serialize request data or exception messages."""
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
import traceback
from uuid import uuid4

from starlette._utils import get_route_path
from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse


logger = logging.getLogger("enterprise_ai_hub.http")
if not logger.handlers:
    logger.addHandler(logging.StreamHandler())
logger.setLevel(logging.INFO)
logger.propagate = False

PRIVATE_ROUTES = {"auth", "accounts", "audit-logs", "departments", "employees", "tasks",
                  "documents", "rag", "agent", "ready"}


def error_location(error):
    frames = traceback.extract_tb(error.__traceback__)
    return {"type": type(error).__name__, "frames": [
        f"{Path(f.filename).name}:{f.name}:{f.lineno}" for f in frames[-5:]
    ]}


class RequestLogMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request_id = uuid4().hex
        started = perf_counter()
        status = None
        finished = None
        state = scope.setdefault("state", {})
        private = get_route_path(scope).lstrip("/").partition("/")[0] in PRIVATE_ROUTES

        async def send_response(message):
            nonlocal status, finished
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
                if private:
                    headers["Cache-Control"] = "no-store"
            await send(message)
            if message["type"] == "http.response.body" and not message.get("more_body"):
                finished = perf_counter()

        try:
            await self.app(scope, receive, send_response)
        except Exception as error:
            state["error_trace"] = error_location(error)
            if status is not None:
                # Headers are already on the wire. Let the server end an incomplete stream.
                raise RuntimeError(f"Request failed after response started ({request_id})") from None
            response = JSONResponse({"detail": "服务内部错误"}, status_code=500)
            await response(scope, receive, send_response)
        finally:
            route = getattr(scope.get("route"), "path", None)
            record = {"event": "http_request", "timestamp": datetime.now(timezone.utc).isoformat(),
                      "request_id": request_id, "route": route,
                      "method": scope["method"], "status": status,
                      "elapsed_ms": round(((finished or perf_counter()) - started) * 1000, 2)}
            if "error_trace" in state:
                record["error"] = state["error_trace"]
            logger.info(json.dumps(record))
