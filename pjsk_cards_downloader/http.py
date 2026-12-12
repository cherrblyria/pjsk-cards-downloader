"""Small keep-alive HTTP client with redirect handling and retries."""

import email.utils
import http.client
import json
import random
import threading
import time
import urllib.parse
from datetime import datetime, timezone

from .config import (
    BASE_RETRY_DELAY,
    MAX_ATTEMPTS,
    MAX_REDIRECTS,
    REQUEST_TIMEOUT,
    USER_AGENT,
)
from .util import log


class FetchError(Exception):
    """A transient HTTP/transport failure that can be retried."""

    def __init__(self, message, retry_after=None):
        super().__init__(message)
        self.retry_after = retry_after


def _retry_after(response):
    value = response.getheader("Retry-After")
    if not value:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    try:
        when = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if when is None:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return max(0.0, (when - datetime.now(timezone.utc)).total_seconds())


class HttpClient:
    """Small HTTP client that reuses one keep-alive connection per host/thread."""

    def __init__(self):
        self._local = threading.local()
        self._connections = []
        self._lock = threading.Lock()

    def _connection(self, parts, timeout):
        key = (parts.hostname, parts.port or 443)
        conns = getattr(self._local, "connections", None)
        if conns is None:
            conns = self._local.connections = {}
        conn = conns.get(key)
        if conn is None or conn.sock is None:
            conn = http.client.HTTPSConnection(parts.hostname, key[1], timeout=timeout)
            conns[key] = conn
            with self._lock:
                self._connections.append(conn)
        else:
            conn.timeout = timeout
        return conn, key

    def _drop_connection(self, key):
        conns = getattr(self._local, "connections", None)
        if conns is not None:
            conns.pop(key, None)

    def get(self, url, timeout=REQUEST_TIMEOUT):
        """Return response bytes, None on 404, or raise FetchError."""
        current = url
        for _ in range(MAX_REDIRECTS + 1):
            parts = urllib.parse.urlsplit(current)
            if parts.scheme != "https" or not parts.hostname:
                raise FetchError(f"unsupported URL: {current}")
            target = parts.path or "/"
            if parts.query:
                target += "?" + parts.query

            conn, key = self._connection(parts, timeout)
            try:
                conn.request("GET", target, headers={"User-Agent": USER_AGENT})
                response = conn.getresponse()
                body = response.read()
            except (OSError, http.client.HTTPException) as e:
                self._drop_connection(key)
                raise FetchError(f"{e} for {current}") from e

            if response.status in (301, 302, 303, 307, 308):
                location = response.getheader("Location")
                if not location:
                    raise FetchError(f"redirect without Location for {current}")
                current = urllib.parse.urljoin(current, location)
                continue
            if response.status == 404:
                return None
            if not 200 <= response.status < 300:
                raise FetchError(
                    f"HTTP {response.status} for {current}",
                    retry_after=_retry_after(response),
                )
            return body
        raise FetchError(f"too many redirects for {url}")

    def close_all(self):
        with self._lock:
            connections = self._connections[:]
            self._connections.clear()
        for conn in connections:
            try:
                conn.close()
            except OSError:
                pass


def fetch(client, url):
    for attempt in range(MAX_ATTEMPTS):
        try:
            return client.get(url)
        except FetchError as e:
            if attempt == MAX_ATTEMPTS - 1:
                raise
            delay = e.retry_after
            if delay is None:
                delay = min(BASE_RETRY_DELAY * 2**attempt, 30.0)
                delay += random.uniform(0, BASE_RETRY_DELAY * 0.5)
            else:
                delay = min(delay, 60.0)
            log(
                f"[RETRY] {e}, attempt {attempt + 1}/{MAX_ATTEMPTS - 1}, "
                f"wait {delay:.1f}s"
            )
            if delay:
                time.sleep(delay)
    raise AssertionError("unreachable")


def fetch_json(client, url):
    data = fetch(client, url)
    if data is None:
        raise RuntimeError(f"master data not found: {url}")
    return json.loads(data.decode("utf-8"))
