"""Lightweight standard-library HTTP client and text helpers for image connectors."""

from __future__ import annotations

import json
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Optional

USER_AGENT = "BibleStoryFinder/0.3 (SundaySchoolTeachingTool; Python urllib)"
_HIDDEN_DIV_RE = re.compile(r"<div[^>]*display:\s*none[^>]*>.*?</div>", re.IGNORECASE | re.DOTALL)
_HTML_TAG_RE = re.compile(r"<[^>]+>")


class ConnectorNetworkError(RuntimeError):
    """Raised when an external image source fails, times out, or returns invalid data."""


def strip_html(raw: Optional[str]) -> str:
    if not raw:
        return ""
    without_hidden = _HIDDEN_DIV_RE.sub(" ", raw)
    cleaned = _HTML_TAG_RE.sub(" ", without_hidden)
    return " ".join(cleaned.split()).strip()


def fetch_text(
    url: str,
    timeout: float = 8.0,
    headers: Optional[dict[str, str]] = None,
    max_bytes: int = 512_000,
) -> str:
    """Perform an HTTP GET request and return decoded text (used for Tier-2 license page checks)."""
    req_headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.8",
    }
    if headers:
        req_headers.update(headers)

    request = urllib.request.Request(url, headers=req_headers, method="GET")
    context = ssl.create_default_context()

    try:
        with urllib.request.urlopen(request, timeout=timeout, context=context) as resp:
            raw_bytes = resp.read(max_bytes)
            return raw_bytes.decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        raise ConnectorNetworkError(f"HTTP {exc.code} from {url}: {exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise ConnectorNetworkError(f"Network error contacting {url}: {exc.reason}") from exc
    except TimeoutError as exc:
        raise ConnectorNetworkError(f"Timeout contacting {url}") from exc


def fetch_json(
    url: str,
    params: Optional[dict[str, Any]] = None,
    timeout: float = 8.0,
    headers: Optional[dict[str, str]] = None,
) -> dict[str, Any]:
    """Perform an HTTP GET request and parse the JSON response."""
    full_url = url
    if params:
        query_string = urllib.parse.urlencode(
            {k: v for k, v in params.items() if v is not None}
        )
        sep = "&" if "?" in url else "?"
        full_url = f"{url}{sep}{query_string}"

    req_headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
    }
    if headers:
        req_headers.update(headers)

    request = urllib.request.Request(full_url, headers=req_headers, method="GET")
    context = ssl.create_default_context()

    try:
        with urllib.request.urlopen(request, timeout=timeout, context=context) as resp:
            raw_bytes = resp.read()
            text = raw_bytes.decode("utf-8", errors="replace")
            data = json.loads(text)
            if not isinstance(data, dict):
                raise ConnectorNetworkError(f"Expected JSON object from {url}")
            return data
    except urllib.error.HTTPError as exc:
        raise ConnectorNetworkError(f"HTTP {exc.code} from {url}: {exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise ConnectorNetworkError(f"Network error contacting {url}: {exc.reason}") from exc
    except TimeoutError as exc:
        raise ConnectorNetworkError(f"Timeout contacting {url}") from exc
    except json.JSONDecodeError as exc:
        raise ConnectorNetworkError(f"Invalid JSON returned by {url}") from exc
