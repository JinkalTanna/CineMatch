from types import SimpleNamespace

import pytest
import requests

from app.services import tmdb as service
from app.services.tmdb import TMDB, UpstreamError, provider_link


@pytest.fixture
def tmdb():
    return TMDB({"TMDB_BASE_URL": "https://api.themoviedb.org/3", "TMDB_ACCESS_TOKEN": "test-token",
                 "TMDB_API_KEY": "", "CACHE_TTL": 30, "DEFAULT_LANGUAGE": "en-US"})


def response(status, body, headers=None):
    return SimpleNamespace(status_code=status, ok=status == 200, headers=headers or {},
                           json=lambda: body)


def test_auth_retry_cache_and_timeout(monkeypatch, tmdb):
    calls = []
    answers = iter([response(429, {}, {"Retry-After": "1"}), response(200, {"results": []})])
    sleeps = []

    def fake_get(url, **kwargs):
        calls.append((url, kwargs))
        return next(answers)

    monkeypatch.setattr(service.requests, "get", fake_get)
    monkeypatch.setattr(service.time, "sleep", sleeps.append)
    assert tmdb.get("trending/movie/week", page=1) == {"results": []}
    tmdb.get("trending/movie/week", page=1)
    assert len(calls) == 2 and sleeps == [1]
    kwargs = calls[-1][1]
    assert kwargs["headers"]["Authorization"] == "Bearer test-token"
    assert kwargs["timeout"] == (2, 4) and kwargs["allow_redirects"] is False


@pytest.mark.parametrize("status", (401, 403, 404, 429, 503))
def test_upstream_status_handling(monkeypatch, tmdb, status):
    monkeypatch.setattr(service.requests, "get", lambda *a, **k: response(status, {}, {"Retry-After": "60"}))
    monkeypatch.setattr(service.time, "sleep", lambda _seconds: None)
    with pytest.raises(UpstreamError) as error:
        tmdb.get("movie/99")
    assert error.value.status == (404 if status == 404 else 503)


def test_timeout_bounded_and_malformed(monkeypatch, tmdb):
    counter = []

    def timeout(*args, **kwargs):
        counter.append(1)
        raise requests.Timeout()

    monkeypatch.setattr(service.requests, "get", timeout)
    monkeypatch.setattr(service.time, "sleep", lambda _: None)
    with pytest.raises(UpstreamError):
        tmdb.get("movie/99")
    assert len(counter) == 3
    monkeypatch.setattr(service.requests, "get", lambda *a, **k: response(200, []))
    with pytest.raises(UpstreamError):
        tmdb.get("movie/99")


def test_provider_link_and_tv_normalization(tmdb):
    assert provider_link("https://www.themoviedb.org/tv/123/watch?locale=IN")
    for invalid in ("javascript:tip", "https://www.themoviedb.org.example.com/tv/123/watch",
                    "https://www.themoviedb.org@external.example/tv/123/watch"):
        assert not provider_link(invalid)
    row = tmdb.normalize({"id": 10, "name": "Example", "genre_ids": [10759],
                          "number_of_seasons": 3}, "tv")
    assert row["genres"] == ["Action", "Adventure"] and row["seasons"] == 3
    assert row["overview"] == "" and row["vote_count"] == 0
