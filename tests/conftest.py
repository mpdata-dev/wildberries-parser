"""A stand-in for the API: a test says what it answers and sees what it was asked."""

import json
import threading
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import pytest

PARAMS = {"query", "category_id", "brand_ids", "seller_ids", "limit", "cursor"}
"""What the program may ask with; the API refuses a parameter or a value it does not know."""


class Api:
    """Gives ``answers`` in turn, the last of them for ever, and keeps the paths in ``asked``. A
    function answers by the parameters."""

    def __init__(self):
        self.answers = deque()
        self.asked = []

    def will_answer(self, *bodies):
        self.answers = deque(bodies)

    def answer(self, path):
        url = urlsplit(path)
        params = {name: values[-1] for name, values in parse_qs(url.query).items()}
        self.asked.append((url.path, params))
        if wrong := params.keys() - PARAMS:
            return problem(422, "invalid_request", params=[{"param": one} for one in wrong])
        if callable(self.answers[0]):
            return self.answers[0](params)
        return self.answers.popleft() if len(self.answers) > 1 else self.answers[0]


@pytest.fixture
def api(tmp_path, monkeypatch):
    """The API of a test; the program runs in an empty folder and has a key."""
    api = Api()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            body = api.answer(self.path)
            data = json.dumps(body).encode()
            self.send_response(body.get("status", 200))
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(data)))
            if "retry_after_seconds" in body:
                self.send_header("retry-after", str(body["retry_after_seconds"]))
            self.end_headers()
            self.wfile.write(data)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    monkeypatch.setenv("MPDATA_BASE_URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setenv("MPDATA_API_KEY", "key")
    monkeypatch.chdir(tmp_path)
    yield api
    server.shutdown()


def listing(*products, reason=None, cursor=None, charged=1):
    """A page of a list."""
    return {
        "returned_count": len(products),
        "products": list(products),
        "products_complete": reason is None,
        "corrected_query": None,
        "next_cursor": cursor,
        "meta": {"credits_charged": charged, "credits_remaining": 900},
    } | ({"incomplete_reason": reason} if reason else {})


def cards(*products, missing=(), code="not_found"):
    """An answer about products by their ids."""
    return {
        "products": list(products),
        "errors": [{"id": one, "code": code} for one in missing],
        "not_read": [],
        "meta": {"credits_charged": 3 * len(products), "credits_remaining": 900},
    }


def problem(status, code, **extra):
    """An error of the API."""
    body = {"type": f"https://mpdata.dev/docs/errors#{code}", "status": status, "code": code}
    return body | {"detail": code, "credits_charged": 0} | extra
