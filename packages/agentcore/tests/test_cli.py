"""本机 HTTP 验收夹具。直接运行本文件可查看 CLI 的固定响应轨迹。"""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
import unittest

import agentcore


class FixtureHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        messages = body["messages"]
        if self.path != "/v1/chat/completions" or body["tools"][0]["function"]["name"] != "text_length":
            self.send_error(400)
            return
        if len(messages) == 1 and messages[0]["role"] == "user":
            call = {"id": "fixture-12", "type": "function", "function": {
                "name": "text_length", "arguments": json.dumps({"text": "任务十二"}),
            }}
            choice = {"finish_reason": "tool_calls", "message": {"role": "assistant", "tool_calls": [call]}}
        elif ([message["role"] for message in messages] == ["user", "assistant", "tool"]
              and messages[1]["tool_calls"][0]["id"] == messages[2]["tool_call_id"] == "fixture-12"
              and json.loads(messages[2]["content"]) == {"length": 4}):
            choice = {"finish_reason": "stop", "message": {"role": "assistant", "content": "长度是 4。"}}
        else:
            self.send_error(400)
            return
        data = json.dumps({"choices": [choice]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def run_fixture(*options):
    with ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler) as server, TemporaryDirectory() as cwd:
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        try:
            env = {**os.environ, "RAG_CHAT_URL": f"http://127.0.0.1:{server.server_port}/v1/chat/completions",
                   "RAG_CHAT_MODEL": "fixture", "RAG_CHAT_KEY": "test-only", "RAG_CHAT_TIMEOUT": "5",
                   "NO_PROXY": "127.0.0.1", "PYTHONPATH": str(Path(agentcore.__file__).resolve().parents[1])}
            return subprocess.run(
                [sys.executable, "-X", "utf8", "-m", "agentcore.cli", "run", "统计任务十二的长度", *options],
                cwd=cwd, env=env, capture_output=True, encoding="utf-8", timeout=15,
            )
        finally:
            server.shutdown()
            server_thread.join()


class CliTests(unittest.TestCase):
    def test_cli_round_trip(self):
        process = run_fixture()
        self.assertEqual(process.returncode, 0, process.stderr)
        trace = json.loads(process.stdout)
        self.assertEqual((trace["state"], trace["answer"]), ("completed", "长度是 4。"))
        self.assertEqual([s["kind"] for s in trace["steps"]], ["model", "tool", "model"])
        self.assertEqual(trace["steps"][1]["call_id"], "fixture-12")
        self.assertNotIn("test-only", process.stdout + process.stderr)

    def test_cli_step_limit_exit_status(self):
        process = run_fixture("--max-steps", "1")
        self.assertEqual(process.returncode, 1, process.stderr)
        trace = json.loads(process.stdout)
        self.assertEqual((trace["reason"], len(trace["steps"])), ("max_steps", 1))


if __name__ == "__main__":
    result = run_fixture()
    print("本机固定响应，实际执行 text_length")
    print(result.stdout or result.stderr)
    raise SystemExit(result.returncode)
