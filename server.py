"""HTTP server for the Alcovia assistant tool layer.

Run from the repository root:
    python server.py            # listens on http://127.0.0.1:8000
    PORT=9000 python server.py

Endpoints:
    GET  /tools              tool catalogue (name, description, JSON schema)
    POST /tools/<tool_name>  call a tool
    POST /reset              restore original data and clear actions_log.jsonl
"""

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

from endpoints import invoke_tool, list_tools, reset
from store import store


def _parse_tool_path(path):
    """Return tool name for /tools/<name>, or None."""
    parts = [p for p in path.split("/") if p != ""]
    if len(parts) == 2 and parts[0] == "tools":
        return unquote(parts[1])
    return None


class Handler(BaseHTTPRequestHandler):
    server_version = "AlcoviaTools/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # type: ignore
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length", "0") or "0")
        except ValueError:
            length = 0
        if length <= 0:
            return None, "Request body is required."
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8")), None
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None, "Request body must be valid JSON."

    def do_GET(self):
        path = urlsplit(self.path).path.rstrip("/") or "/"
        if path == "/tools":
            status, payload = list_tools()
            self._send_json(status, payload)
            return
        self._send_json(
            404,
            {"ok": False, "error": {"code": "not_found", "message": f"Unknown endpoint GET {path}."}},
        )

    def do_POST(self):
        path = urlsplit(self.path).path.rstrip("/") or "/"

        if path == "/reset":
            # Drain any body so keep-alive connections stay in sync.
            self._read_body()
            status, payload = reset(store)
            self._send_json(status, payload)
            return

        tool_name = _parse_tool_path(path)
        if tool_name is None:
            self._send_json(
                404,
                {"ok": False, "error": {"code": "not_found", "message": f"Unknown endpoint POST {path}."}},
            )
            return

        body, err = self._read_body()
        if err:
            self._send_json(
                200,
                {"ok": False, "error": {"code": "invalid_request", "message": err}},
            )
            return

        status, payload = invoke_tool(store, tool_name, body)
        self._send_json(status, payload)


def main():
    port = int(os.environ.get("PORT", "8000"))
    host = os.environ.get("HOST", "127.0.0.1")
    httpd = ThreadingHTTPServer((host, port), Handler)
    print(f"Alcovia tool layer listening on http://{host}:{port}", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
