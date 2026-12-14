import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


FALLBACK_MARKER = "FALLBACK_MARKER=fallback-deployment-v1"


class MockProviderServer(ThreadingHTTPServer):
    def __init__(self, server_address):
        super().__init__(server_address, MockProviderHandler)
        self.call_counts = {"primary": 0, "fallback": 0}
        self.call_counts_lock = threading.Lock()

    def record_call(self, model):
        with self.call_counts_lock:
            self.call_counts[model] += 1

    def snapshot_calls(self):
        with self.call_counts_lock:
            return dict(self.call_counts)


class MockProviderHandler(BaseHTTPRequestHandler):
    server_version = "FallbackRoutingMock/1.0"

    def log_message(self, _format, *_args):
        return

    def _send_json(self, status, payload):
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self._send_json(200, {"status": "ok"})
            return
        if self.path == "/debug/calls":
            self._send_json(200, self.server.snapshot_calls())
            return
        self._send_json(404, {"error": {"message": "not found"}})

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self._send_json(404, {"error": {"message": "not found"}})
            return

        content_length = int(self.headers.get("Content-Length", "0"))
        request = json.loads(self.rfile.read(content_length))
        model = request.get("model")

        if model == "primary":
            self.server.record_call("primary")
            self._send_json(
                503,
                {
                    "error": {
                        "message": "deterministic primary hard failure",
                        "type": "server_error",
                        "code": "primary_503",
                    }
                },
            )
            return

        if model == "fallback":
            self.server.record_call("fallback")
            self._send_json(
                200,
                {
                    "id": "chatcmpl-fallback-deterministic",
                    "object": "chat.completion",
                    "created": 1700000000,
                    "model": "fallback",
                    "choices": [
                        {
                            "index": 0,
                            "finish_reason": "stop",
                            "message": {
                                "role": "assistant",
                                "content": FALLBACK_MARKER,
                            },
                        }
                    ],
                    "usage": {
                        "prompt_tokens": 3,
                        "completion_tokens": 1,
                        "total_tokens": 4,
                    },
                },
            )
            return

        self._send_json(
            400,
            {"error": {"message": "unknown model", "type": "invalid_request_error"}},
        )


def create_server(host="127.0.0.1", port=0):
    return MockProviderServer((host, port))


def main():
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))
    server = create_server(host=host, port=port)
    server.serve_forever()


if __name__ == "__main__":
    main()
