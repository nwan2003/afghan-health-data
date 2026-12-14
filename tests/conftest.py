"""Shared test helpers. No test uses the network."""
import json

from afghan_health_data._http import HttpClient


class FakeResponse:
    def __init__(self, status_code=200, content=b"", headers=None):
        self.status_code = status_code
        self.content = content
        self.headers = headers or {}


class Seq(list):
    """A list of answers handed out one per request (the last one repeats)."""


class FakeSession:
    """Stands in for the internet. `routes` is a list of (text-in-url, answer) pairs."""

    def __init__(self, routes):
        self.routes = routes
        self.calls = []

    def get(self, url, params=None, headers=None, timeout=None):
        self.calls.append((url, dict(params or {}), headers))
        for needle, handler in self.routes:
            if needle in url:
                if isinstance(handler, Seq):
                    handler = handler.pop(0) if len(handler) > 1 else handler[0]
                if callable(handler):
                    handler = handler(url, params or {})
                if isinstance(handler, Exception):
                    raise handler
                if isinstance(handler, FakeResponse):
                    return handler
                if isinstance(handler, (dict, list)):
                    handler = json.dumps(handler).encode()
                return FakeResponse(200, handler)
        return FakeResponse(404, b"not found")


def make_client(routes, tmp_path, **kwargs):
    session = FakeSession(routes)
    client = HttpClient(cache_dir=tmp_path / "cache", session=session,
                        pause=0, sleep=lambda s: None, **kwargs)
    return client, session
