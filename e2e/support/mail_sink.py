"""E2E 用のメール受け取り役。SMTP で受けたメールを覚えておき、HTTP で読めるようにする。

GET /health            起動確認
GET /messages?to=宛先   その宛先に届いたメールを、届いた順に JSON で返す
"""

import json
import os
import threading
from email import message_from_bytes, policy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from aiosmtpd.controller import Controller

# ポートは e2e/ports.ts で決め、playwright.config.ts が環境変数で渡す
SMTP_PORT = int(os.environ["MAIL_SINK_SMTP_PORT"])
HTTP_PORT = int(os.environ["MAIL_SINK_HTTP_PORT"])

messages: list[dict] = []
lock = threading.Lock()


class Collector:
    async def handle_DATA(self, server, session, envelope) -> str:
        parsed = message_from_bytes(envelope.content, policy=policy.default)
        text_part = parsed.get_body(preferencelist=("plain",))
        html_part = parsed.get_body(preferencelist=("html",))
        with lock:
            messages.append(
                {
                    "to": list(envelope.rcpt_tos),
                    "from": str(parsed["from"]),
                    "reply_to": str(parsed["reply-to"]) if parsed["reply-to"] else None,
                    "subject": str(parsed["subject"]),
                    "text": text_part.get_content() if text_part else "",
                    "html": html_part.get_content() if html_part else "",
                }
            )
        return "250 OK"


class Api(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        url = urlsplit(self.path)
        if url.path == "/health":
            return self._send({"ok": True})
        if url.path == "/messages":
            to = parse_qs(url.query).get("to", [""])[0]
            with lock:
                found = [message for message in messages if not to or to in message["to"]]
            return self._send(found)
        self.send_error(404)

    def _send(self, payload: object) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json; charset=utf-8")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args: object) -> None:
        return


if __name__ == "__main__":
    controller = Controller(Collector(), hostname="127.0.0.1", port=SMTP_PORT)
    controller.start()
    try:
        ThreadingHTTPServer(("127.0.0.1", HTTP_PORT), Api).serve_forever()
    finally:
        controller.stop()
