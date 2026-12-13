from conftest import csrf, register, select_default_profile, write

MOVIE = {"content_type": "movie", "tmdb_id": 1}
TV = {"content_type": "tv", "tmdb_id": 1}


def test_watchlist_idempotent_owner_scoped_and_typed(app, member):
    assert write(member, "POST", "/api/watchlist", MOVIE).status_code == 200
    assert write(member, "POST", "/api/watchlist", MOVIE).status_code == 200
    assert write(member, "POST", "/api/watchlist", TV).status_code == 200
    assert write(member, "PATCH", "/api/watchlist/movie/1", {"status": "watching"}).status_code == 200
    assert write(member, "POST", "/api/watchlist", MOVIE).status_code == 200
    rows = member.get("/api/watchlist").json["data"]["results"]
    assert {(row["content_type"], row["status"]) for row in rows} == {("movie", "watching"), ("tv", "planned")}
    other = app.test_client()
    register(other, "second@example.com")
    select_default_profile(other)
    assert other.get("/api/watchlist").json["data"]["results"] == []
    assert write(other, "PATCH", "/api/watchlist/movie/1", {"status": "watched"}).status_code == 404
    assert write(other, "DELETE", "/api/watchlist/movie/1").status_code == 200
    assert len(member.get("/api/watchlist").json["data"]["results"]) == 2


def test_ratings_create_update_delete(member):
    for score in (0, 6, True, {"$gt": 1}, 3.4):
        assert write(member, "POST", "/api/ratings", {**MOVIE, "rating": score}).status_code == 400
    for score in (5, 2):
        assert write(member, "POST", "/api/ratings", {**MOVIE, "rating": score}).status_code == 200
    assert member.get("/api/activity/stats").json["data"]["distribution"]["2"] == 1
    assert b"Your rating" in member.get("/content/movie/1").data
    assert write(member, "DELETE", "/api/ratings/movie/1").status_code == 200
    assert member.get("/api/activity/stats").json["data"]["ratings"] == 0


def test_watched_unrelated_to_views_and_favourite_counts(member):
    assert member.get("/content/movie/1").status_code == 200
    assert write(member, "POST", "/activity/view/movie/1").status_code == 204
    assert member.get("/api/activity/stats").json["data"]["movies"] == 0
    assert write(member, "POST", "/api/history", MOVIE).status_code == 200
    assert write(member, "POST", "/api/history", TV).status_code == 200
    assert write(member, "POST", "/api/favourites", TV).status_code == 200
    report = member.get("/api/activity/stats").json["data"]
    assert (report["movies"], report["shows"], report["favourites"]) == (1, 1, 1)
    assert report["genres"]
    assert member.get("/activity/export").json["watch_history"]
    assert member.post("/history/clear", data={"csrf_token": csrf(member), "confirm": "yes"}).status_code == 302
    assert member.get("/api/activity/stats").json["data"]["movies"] == 0


def test_search_history_writes_explicitly(app, member):
    repo = app.extensions["repo"]
    member.get("/search?q=orbit")
    assert repo.db.search_history.count_documents({}) == 0
    assert member.post("/search", data={"q": "orbit", "csrf_token": csrf(member)}).location.startswith("/search")
    assert b"Recent searches" in member.get("/search").data
    assert member.post("/search-history/clear", data={"csrf_token": csrf(member), "confirm": "yes"}).status_code == 302
    assert repo.db.search_history.count_documents({}) == 0


def test_reject_malformed_payloads_and_methods(member):
    assert write(member, "POST", "/api/watchlist", []).status_code == 400
    assert write(member, "POST", "/api/watchlist", {"content_type": "person", "tmdb_id": 1}).status_code == 400
    assert write(member, "POST", "/api/watchlist", {"content_type": "movie", "tmdb_id": 999}).status_code == 404
    assert write(member, "PATCH", "/api/ratings/movie/1", {"rating": 3}).status_code == 405
