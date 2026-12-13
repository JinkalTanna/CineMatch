import re

import pytest
from flask import abort

from conftest import csrf


@pytest.mark.parametrize("path", ("/movies", "/tv", "/explore", "/content/movie/1", "/mood",
                                  "/mood?mood=Happy", "/providers", "/about", "/privacy", "/terms",
                                  "/login", "/register", "/health", "/search"))
def test_public_pages(client, path):
    assert client.get(path).status_code == 200


@pytest.mark.parametrize("path", ("/dashboard", "/recommendations", "/watchlist", "/favourites",
                                  "/history", "/activity", "/profile", "/settings", "/onboarding",
                                  "/change-password", "/ratings"))
def test_protected_pages(client, member, path, app):
    assert app.test_client().get(path).status_code == 302
    assert member.get(path).status_code == 200


def test_links_and_pagination(client):
    page = client.get("/explore").data
    assert re.search(rb'href="/explore"[^>]*>Explore', page)
    assert re.search(rb'href="/movies"[^>]*>Movies', page)
    assert re.search(rb'href="/tv"[^>]*>TV Shows', page)
    assert b'Next' in client.get("/explore").data
    assert b'Page 2 of 2' in client.get("/explore?page=2").data


def test_demo_books_videos_and_provider_unavailable_state(client):
    assert b"The Listening Planet" in client.get("/books").data
    assert b"How We Listen for Alien Signals" in client.get("/videos").data
    providers = client.get("/providers").data
    assert b"Demo titles do not invent providers" in providers
    assert b"Apply filters" not in providers


def test_root_redirects_by_authentication(app, member):
    signed_out = app.test_client().get("/")
    assert signed_out.status_code == 302
    assert signed_out.location == "/login"
    assert member.get("/").location == "/dashboard"


def test_combined_filters_and_keywords(client):
    data = client.get("/api/search?q=space&kind=movie&genre=Science+Fiction&year=2024&language=en").json["data"]
    assert [row["title"] for row in data["results"]] == ["The Last Signal"]
    page = client.get("/explore?keyword=hometown&genre=History&sort=oldest")
    assert b"Ashes of Summer" in page.data and b"Saffron Courtyard" not in page.data
    assert client.get("/api/search?q=a").json["data"]["results"] == []
    assert client.get("/explore?rating=999").status_code == 400


def test_csrf_unauthorized_and_headers(client):
    headers = client.get("/").headers
    assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert client.post("/login").status_code == 400
    assert client.get("/api/watchlist").status_code == 401
    result = client.post("/api/watchlist", json={}, headers={"X-CSRFToken": csrf(client)})
    assert result.status_code == 401 and not result.json["success"]


def test_403_404_and_500_templates(app):
    app.config["PROPAGATE_EXCEPTIONS"] = False

    @app.get("/test-forbidden")
    def forbidden():
        abort(403)

    @app.get("/test-error")
    def unhandled():
        raise RuntimeError("private details")

    client = app.test_client()
    assert b"Access denied" in client.get("/test-forbidden").data
    assert b"Page not found" in client.get("/content/movie/999").data
    error = client.get("/test-error")
    assert error.status_code == 500 and b"private details" not in error.data


def test_escaped_profile_name(client, app):
    from conftest import register

    register(client, name="<em>Example</em>")
    assert b"&lt;em&gt;Example" in client.get("/profile").data


def test_live_configuration_allows_non_tmdb_sources(monkeypatch):
    from flask import Flask

    from config import configure

    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    monkeypatch.delenv("TMDB_ACCESS_TOKEN", raising=False)
    app = Flask(__name__)
    configure(app, {"APP_ENV": "testing", "DEMO_MODE": False, "SECRET_KEY": "x" * 40})
    assert not app.config["TMDB_ACCESS_TOKEN"] and not app.config["TMDB_API_KEY"]
