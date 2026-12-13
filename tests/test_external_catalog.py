from types import SimpleNamespace

from app.services import external_catalog as service
from app.services.external_catalog import OpenLibrary, YouTube


def response(body):
    return SimpleNamespace(json=lambda: body, raise_for_status=lambda: None)


def test_open_library_keeps_cover_and_page_count(monkeypatch):
    calls = []

    def fake_get(url, **kwargs):
        calls.append((url, kwargs))
        return response({"numFound": 45, "docs": [{
            "key": "/works/OL123W", "title": "A Real Novel", "cover_i": 123,
            "author_name": ["Example Author"], "first_publish_year": 1999,
        }]})

    monkeypatch.setattr(service.requests, "get", fake_get)
    rows, pages = OpenLibrary({"OPEN_LIBRARY_BASE_URL": "https://openlibrary.org"}).search(
        "novel", page=2, limit=20
    )
    assert calls[0][1]["params"]["page"] == 2
    assert pages == 3
    assert rows[0]["source"] == "openlibrary"
    assert rows[0]["cover_url"].endswith("/123-L.jpg")


def test_youtube_keeps_thumbnail_link_and_next_page(monkeypatch):
    calls = []
    payloads = iter([
        {"nextPageToken": "next", "items": []},
        {"items": [{"id": {"videoId": "abcdefghijk"}, "snippet": {
            "title": "Example video", "channelTitle": "Example channel",
            "thumbnails": {"high": {"url": "https://i.ytimg.com/example.jpg"}},
        }}]},
    ])

    def fake_get(url, **kwargs):
        calls.append((url, kwargs))
        return response(next(payloads))

    monkeypatch.setattr(service.requests, "get", fake_get)
    rows, pages = YouTube({"YOUTUBE_BASE_URL": "https://www.googleapis.com/youtube/v3",
                           "YOUTUBE_API_KEY": "test-key"}).search("science", page=2)
    assert len(calls) == 2 and calls[1][1]["params"]["pageToken"] == "next"
    assert pages == 2
    assert rows[0]["external_url"].endswith("abcdefghijk")
    assert rows[0]["thumbnail_url"] == "https://i.ytimg.com/example.jpg"
