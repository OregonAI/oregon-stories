"""The fetch layer's token rule: a GitHub token goes ONLY to api.github.com."""
import io
import urllib.error

import pytest

import data_sources


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _capture(monkeypatch):
    seen = []

    def fake(req, timeout=None):
        seen.append(req)
        return _Resp(b"ok")

    monkeypatch.setattr(data_sources.urllib.request, "urlopen", fake)
    monkeypatch.setattr(data_sources, "FETCHED", [])
    return seen


@pytest.fixture(autouse=True)
def _no_tokens(monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GH_TOKEN", raising=False)


def test_token_sent_to_api_github_com(monkeypatch):
    seen = _capture(monkeypatch)
    monkeypatch.setenv("GITHUB_TOKEN", "tok123")
    data_sources.fetch("https://api.github.com/repos/OregonAI/x/contents/y", "l")
    assert seen[0].get_header("Authorization") == "Bearer tok123"


def test_gh_token_used_when_github_token_absent(monkeypatch):
    seen = _capture(monkeypatch)
    monkeypatch.setenv("GH_TOKEN", "ghtok")
    data_sources.fetch("https://api.github.com/x", "l")
    assert seen[0].get_header("Authorization") == "Bearer ghtok"


@pytest.mark.parametrize("url", [
    "https://raw.githubusercontent.com/OregonAI/x/main/a.md",
    "https://oregonai.github.io/page",
    "https://api.github.com.evil.example/x",
    "https://evil-api.github.com/x",
    "https://example.com/api.github.com/x",
    "https://api.github.com@evil.example/x",
    "http://api.github.com/x",
])
def test_token_never_sent_elsewhere(monkeypatch, url):
    seen = _capture(monkeypatch)
    monkeypatch.setenv("GITHUB_TOKEN", "tok123")
    monkeypatch.setenv("GH_TOKEN", "tok456")
    data_sources.fetch(url, "l")
    assert seen[0].get_header("Authorization") is None


def test_no_token_means_no_header(monkeypatch):
    seen = _capture(monkeypatch)
    data_sources.fetch("https://api.github.com/x", "l")
    assert seen[0].get_header("Authorization") is None


def _raise_403(monkeypatch, body):
    def fake(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, io.BytesIO(body))

    monkeypatch.setattr(data_sources.urllib.request, "urlopen", fake)


def test_rate_limit_403_says_rate_limit_and_still_fails(monkeypatch):
    _raise_403(monkeypatch, b'{"message":"API rate limit exceeded for 1.2.3.4"}')
    with pytest.raises(data_sources.FetchError, match="rate limit"):
        data_sources.fetch("https://api.github.com/x", "l")


def test_other_403_is_plain_failure(monkeypatch):
    _raise_403(monkeypatch, b"nope")
    with pytest.raises(data_sources.FetchError) as e:
        data_sources.fetch("https://api.github.com/x", "l")
    assert "403" in str(e.value) and "rate limit" not in str(e.value)
