"""HTTP-Client mit Basis-URL, Cache, Höflichkeitspause und klaren Fehlern."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import requests

from . import __version__
from .errors import SourceError, UsageError
from .paths import cache_dir, ensure_private_dir, write_private_file
from .util import REPO_URL

DEFAULT_BASE_URL = "https://www.gelbeseiten.de"
CACHE_TTL = 600
MAX_REDIRECTS = 5
USER_AGENT = f"gelbeseiten-cli/{__version__} (+{REPO_URL})"


@dataclass
class Response:
    status: int
    content_type: str
    body: bytes
    url: str
    location: str = ""
    from_cache: bool = False

    @property
    def text(self) -> str:
        charset = "utf-8"
        for part in self.content_type.split(";")[1:]:
            key, _, value = part.strip().partition("=")
            if key.lower() == "charset" and value:
                charset = value.strip()
        try:
            return self.body.decode(charset, "replace")
        except LookupError:
            return self.body.decode("utf-8", "replace")

    @property
    def is_html(self) -> bool:
        return "text/html" in self.content_type.lower() or "application/xhtml" in self.content_type.lower()

    @property
    def is_json(self) -> bool:
        base = self.content_type.lower().split(";")[0].strip()
        return base in {"application/json", "text/json"} or base.endswith("+json")

    def json(self):
        return json.loads(self.text)


class Client:
    def __init__(
        self,
        base_url: str | None = None,
        *,
        timeout: float = 20.0,
        min_interval: float = 1.0,
        cache_root: Path | None = None,
    ):
        raw = (base_url or os.environ.get("GELBESEITEN_BASE_URL") or DEFAULT_BASE_URL).strip()
        if not raw.startswith(("http://", "https://")):
            raise UsageError(
                f"Ungültige Basis-URL: {raw!r}",
                "GELBESEITEN_BASE_URL auf eine http(s)-URL setzen.",
            )
        self.base_url = raw.rstrip("/")
        host = (urlsplit(self.base_url).hostname or "").lower()
        self._local = host in {"127.0.0.1", "localhost", "::1", "0.0.0.0"}
        self.timeout = timeout
        self.min_interval = min_interval
        self._last_request = 0.0
        self._cache_root = cache_root or cache_dir()
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
                "Accept-Language": "de-DE,de;q=0.9",
            }
        )

    def url_for(self, path: str) -> str:
        if path.startswith("http://") or path.startswith("https://"):
            return path
        if not path.startswith("/"):
            path = "/" + path
        return self.base_url + path

    def resolve(self, location: str, current_url: str) -> str:
        return urljoin(current_url, location)

    def _cache_path(self, url: str) -> Path:
        digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
        return self._cache_root / f"{digest}.json"

    def _load_cache(self, url: str) -> Response | None:
        path = self._cache_path(url)
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            if time.time() - float(payload.get("ts", 0)) > CACHE_TTL:
                return None
            body = base64.b64decode(payload.get("body", ""))
            return Response(
                status=int(payload.get("status", 200)),
                content_type=str(payload.get("content_type", "")),
                body=body,
                url=url,
                from_cache=True,
            )
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            return None

    def _store_cache(self, response: Response) -> None:
        if response.status != 200:
            return
        payload = {
            "ts": time.time(),
            "status": response.status,
            "content_type": response.content_type,
            "body": base64.b64encode(response.body).decode("ascii"),
        }
        try:
            ensure_private_dir(self._cache_root)
            write_private_file(
                self._cache_path(response.url),
                json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            )
        except OSError:
            pass

    def _throttle(self) -> None:
        if self._local:
            return
        elapsed = time.monotonic() - self._last_request
        if self._last_request and elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict | None = None,
        data: dict | None = None,
        use_cache: bool = True,
    ) -> Response:
        url = self.url_for(path)
        if method == "GET" and use_cache:
            cached = self._load_cache(url)
            if cached is not None:
                return cached
        self._throttle()
        try:
            result = self.session.request(
                method,
                url,
                params=params,
                data=data,
                timeout=self.timeout,
                allow_redirects=False,
            )
        except requests.Timeout as exc:
            raise SourceError(
                "Zeitüberschreitung beim Abruf von gelbeseiten.de.",
                "Später erneut versuchen.",
            ) from exc
        except requests.RequestException as exc:
            raise SourceError(
                f"Netzwerkfehler beim Abruf von gelbeseiten.de: {exc.__class__.__name__}.",
                "Internetverbindung prüfen und später erneut versuchen.",
            ) from exc
        finally:
            self._last_request = time.monotonic()

        response = Response(
            status=result.status_code,
            content_type=result.headers.get("Content-Type", ""),
            body=result.content or b"",
            url=url,
            location=result.headers.get("Location", ""),
        )
        if method == "GET" and use_cache and response.status == 200:
            self._store_cache(response)
        return response

    def get(self, path: str, *, use_cache: bool = True) -> Response:
        return self._request("GET", path, use_cache=use_cache)

    def post(self, path: str, data: dict) -> Response:
        return self._request("POST", path, data=data, use_cache=False)

    def follow_redirects(self, response: Response) -> Response:
        seen = 0
        current = response
        while current.status in {301, 302, 303, 307, 308} and seen < MAX_REDIRECTS:
            location = current.location
            if not location:
                return current
            target = self.resolve(location, current.url)
            path = urlsplit(target).path
            if urlsplit(target).query:
                path = f"{path}?{urlsplit(target).query}"
            current = self.get(path)
            seen += 1
        return current
