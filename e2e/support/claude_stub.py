"""E2E 用の Claude API 役。本物の API は呼ばない。

POST（どのパスでも）  少し待ってから、決まった本文のメッセージを返す。
                      指示文に E2E_FAIL が含まれていれば 500 を返す（失敗時の表示を確かめるため）
GET /health           起動確認
GET /requests         受け取ったリクエストの数（外部へ出ていないことの確認用）
"""

import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("CLAUDE_STUB_PORT", "8027"))
DELAY_SECONDS = 0.8
GENERATED_TEXT = "AIが清書したエピソードです。"
received = 0


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/health":
            return self._send(200, {"ok": True})
        if self.path == "/requests":
            return self._send(200, {"count": received})
        self.send_error(404)

    def do_POST(self) -> None:  # noqa: N802
        global received
        length = int(self.headers.get("content-length", "0"))
        body = self.rfile.read(length).decode("utf-8", errors="replace")
        received += 1
        time.sleep(DELAY_SECONDS)
        if "E2E_FAIL" in body:
            error = {"type": "api_error", "message": "stub failure"}
            return self._send(500, {"type": "error", "error": error})
        self._send(
            200,
            {
                "id": "msg_e2e",
                "type": "message",
                "role": "assistant",
                "model": "claude-opus-5-6",
                "content": [{"type": "text", "text": GENERATED_TEXT}],
                "stop_reason": "end_turn",
                "stop_sequence": None,
                "usage": {"input_tokens": 10, "output_tokens": 20},
            },
        )

    def _send(self, status: int, payload: object) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args: object) -> None:
        return


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
