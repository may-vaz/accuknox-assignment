"""Small offline mock of the two REST APIs used by tasks 1 and 2.

* ``GET /search.json?q=..&limit=..&page=..`` mimics the Open Library Search API.
* ``GET /students/scores`` serves the assumed student-scores contract.

Standard library only. Binds to 127.0.0.1 by default, so it is never exposed on
the network by accident.

    python -m mock_api.server --port 8765
"""

from __future__ import annotations

import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class Handler(BaseHTTPRequestHandler):
    server_version = "MockAPI/1.0"

    def log_message(self, fmt, *args):  # keep test output quiet
        pass

    def _send(self, status: int, body: object) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):  # noqa: N802 (stdlib naming)
        url = urlparse(self.path)
        qs = parse_qs(url.query)

        if url.path == "/search.json":
            docs = _load("books.json")["docs"]
            q = qs.get("q", [""])[0].lower()
            if q and q != "*":
                terms = q.split()
                docs = [
                    d for d in docs
                    if any(t in json.dumps(d).lower() for t in terms)
                ] or docs  # fall back to all docs so demos always show data
            limit = max(1, min(int(qs.get("limit", ["100"])[0]), 100))
            page = max(1, int(qs.get("page", ["1"])[0]))
            start = (page - 1) * limit
            self._send(200, {"numFound": len(docs), "start": start, "docs": docs[start:start + limit]})
        elif url.path == "/students/scores":
            self._send(200, _load("scores.json"))
        elif url.path == "/health":
            self._send(200, {"status": "ok"})
        else:
            self._send(404, {"error": "not found"})


def start_in_thread(host: str = "127.0.0.1", port: int = 0) -> tuple[ThreadingHTTPServer, str]:
    """Start the server on a free port in a daemon thread (used by tests)."""
    server = ThreadingHTTPServer((host, port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://{host}:{server.server_address[1]}"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    print(f"Mock API on http://{a.host}:{a.port}  (Ctrl+C to stop)")
    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()
