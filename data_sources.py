"""The fetch layer: every story's data comes from published, public artifacts, at
BUILD time, and a failed fetch FAILS THE BUILD.

The rule is OregonAI.github.io#1's, learned the hard way on the landing page: only a
404 may degrade (and the caller must handle it explicitly); every other failure raises,
the build exits nonzero, and the previously published page stays live on Pages. A story
rendered from partial data understates the platform and looks intentional.

Every fetch records (url, sha256) so each page's footer can cite the exact bytes its
numbers came from.
"""
from __future__ import annotations

import hashlib
import os
import urllib.error
import urllib.parse
import urllib.request

RAW = "https://raw.githubusercontent.com/OregonAI"
PAGES = "https://oregonai.github.io"

FETCHED: list[dict] = []   # [{"label", "url", "sha256"}] in fetch order


class FetchError(RuntimeError):
    pass


def _github_token(url: str) -> str | None:
    """The token from the environment, but ONLY for requests to api.github.com itself.
    Exact host match over https: never raw.githubusercontent.com, sibling sites, or a
    look-alike such as api.github.com.evil.example."""
    p = urllib.parse.urlsplit(url)
    if p.scheme != "https" or p.hostname != "api.github.com":
        return None
    return os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or None


def fetch(url: str, label: str) -> bytes:
    headers = {"User-Agent": "oregon-stories-builder"}
    token = _github_token(url)
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            body = r.read()
    except urllib.error.HTTPError as e:
        note = ""
        if e.code in (403, 429):
            try:
                if b"rate limit" in e.read(4096).lower():
                    note = " (rate limit exceeded; send GITHUB_TOKEN to api.github.com)"
            except Exception:
                pass
        raise FetchError(f"{label}: {url} answered HTTP {e.code}{note}") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise FetchError(f"{label}: {url}: {e}") from e
    FETCHED.append({"label": label, "url": url,
                    "sha256": hashlib.sha256(body).hexdigest()})
    return body


def sources_for_footer() -> list[dict]:
    return list(FETCHED)
