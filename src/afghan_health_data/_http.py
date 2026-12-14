"""Download helper: retries, polite pauses and a disk cache."""
import hashlib
import json
import os
import time
from pathlib import Path

import requests

class DownloadError(RuntimeError):
    """Raised when a download fails for good."""

RETRY_STATUS = frozenset({429, 500, 502, 503, 504})

def default_cache_dir() -> Path:
    """Folder where downloads are saved (change with AFGHAN_HEALTH_CACHE)."""
    env = os.environ.get("AFGHAN_HEALTH_CACHE")
    return Path(env) if env else Path.home() /".cache" / "afghan_health_data"

def default_user_agent() -> str:
    """Text that tells websites who is downloading."""
    contact = os.environ.get("AFGHAN_HEALTH_CONTACT", "no contact given")
    return f"afghan-health-data/0.1 (academic coursework; {contact})"

class HttpClient:
    """Downloads with retries, a polite pause and a disk cache."""

    def __init__(
        self,
        cache_dir=None,
        *,
        refresh=False,
        pause=0.3,
        max_retries=4,
        backoff=1.0,
        timeout=60,
        session=None,
        sleep=time.sleep,
        user_agent=None,
    ):
        if cache_dir is False:
            self.cache_dir = None          
        else:
            self.cache_dir = Path(cache_dir) if cache_dir else default_cache_dir()
        self.refresh = refresh             # True = ignore saved files
        self.pause = pause                 # seconds to wait before each request
        self.max_retries = max_retries     # how many times to try again
        self.backoff = backoff             # first wait between retries (then doubles)
        self.timeout = timeout             # give up on one request after this many seconds
        self.session = session if session is not None else requests.Session()
        self.sleep = sleep
        self.headers = {"User-Agent": user_agent or default_user_agent()}
        self.n_requests = 0                

    def _key(self, url, params):
        """A short unique name for this url + parameters (used as the cache file name)."""
        raw = url + "?" + json.dumps(params or {}, sort_keys=True, default=str)
        return hashlib.sha256(raw.encode()).hexdigest()[:32]

    def _cache_path(self, url, params):
        if self.cache_dir is None:
            return None
        return self.cache_dir / f"{self._key(url, params)}.bin"    

    def get_bytes(self, url, params=None):
        """Download `url` and return the raw bytes (from the cache if saved before)."""
        path = self._cache_path(url, params)
        if path is not None and path.exists() and not self.refresh:
            return path.read_bytes()                 

        content = self._fetch(url, params)           

        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)                # save it for next time
            meta = {"url": url, "params": params, "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
            path.with_suffix(".json").write_text(json.dumps(meta, default=str))
        return content

    def get_json(self, url, params=None):
        """Download `url` and return it as Python data (dicts and lists)."""
        body = self.get_bytes(url, params)
        try:
            return json.loads(body)
        except json.JSONDecodeError as exc:
            raise DownloadError(f"Response from {url} is not valid JSON: {exc}") from exc

    def _fetch(self, url, params):
        """The real download, with retries."""
        last_problem = "unknown error"
        delay = self.backoff
        for attempt in range(self.max_retries + 1):
            if self.pause:
                self.sleep(self.pause)               # being polite
            self.n_requests += 1
            try:
                resp = self.session.get(url, params=params, headers=self.headers, timeout=self.timeout)
            except (requests.ConnectionError, requests.Timeout) as exc:
                last_problem = f"{type(exc).__name__}: {exc}"
            else:
                status = resp.status_code
                if status < 400:
                    return resp.content              # success
                if status not in RETRY_STATUS:
                    raise DownloadError(f"HTTP {status} for {url}")   # e.g. 404: retrying won't help
                last_problem = f"HTTP {status}"
                retry_after = resp.headers.get("Retry-After", "")
                if retry_after.isdigit():
                    delay = max(delay, float(retry_after))
            if attempt < self.max_retries:
                self.sleep(delay)
                delay *= 2                           # wait 1s, then 2s, 4s, 8s...
        raise DownloadError(f"Giving up on {url} after {self.max_retries + 1} tries ({last_problem})")