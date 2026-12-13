from app.ml.engine import Ranker
from app.services.catalog import content_key
from config import Development
from conftest import csrf, write


def test_preference_matching_score_and_cold_start(app):
    model = app.extensions["ranker"].get()
    general = model.rank()
    assert all(row["match"] is None for row in general)
    comedy = model.rank({"favourite_genres": ["Comedy"]}, diversity=False)
    scifi = model.rank({"favourite_genres": ["Science Fiction"]}, diversity=False)
    assert "Comedy" in comedy[0]["genres"]
    assert "Science Fiction" in scifi[0]["genres"]
    assert comedy[0]["tmdb_id"] != scifi[0]["tmdb_id"] or comedy[0]["content_type"] != scifi[0]["content_type"]
    assert comedy[0]["match"] == round(100 * comedy[0]["score"])
    assert "Comedy" in comedy[0]["explanation"]
    assert len({content_key(row) for row in comedy}) == len(comedy)


def test_negative_similarity_penalty_and_exclusions(app):
    model = app.extensions["ranker"].get()
    seed = {"content_type": "movie", "tmdb_id": 1}
    watched = {"content_type": "tv", "tmdb_id": 1}
    positive = model.rank(interactions={"ratings": [{**seed, "rating": 5}]}, limit=40)
    negative = model.rank(interactions={"ratings": [{**seed, "rating": 1}],
                                        "watch_history": [watched]}, limit=40)
    scores = {content_key(row): row["score"] for row in positive}
    negative_scores = {content_key(row): row["score"] for row in negative}
    assert scores["movie:2"] > negative_scores["movie:2"]
    assert "movie:1" not in negative_scores and "tv:1" not in negative_scores
    similar = model.rank(similar_to="movie:1")
    assert "movie:1" not in {content_key(row) for row in similar}
    assert "Shares themes" in similar[0]["explanation"]


def test_mood_and_format_filters(app):
    model = app.extensions["ranker"].get()
    rows = model.rank({"preferred_content_types": ["tv"]}, mood="Happy", diversity=False)
    assert all(row["content_type"] == "tv" for row in rows)
    assert "Comedy" in rows[0]["genres"]
    assert "happy" in rows[0]["explanation"]


def test_empty_and_duplicate_metadata():
    config = {k: getattr(Development, k) for k in dir(Development) if k.isupper()}
    tiny = {"tmdb_id": 1, "title": "Empty", "content_type": "movie", "genres": []}
    model = Ranker([tiny, tiny], config)
    assert model.matrix is None
    assert len(model.rank()) == 1
    assert model.rank()[0]["match"] is None
    assert Ranker([], config).rank() == []


def test_preferences_refresh_from_normal_routes(member):
    assert not member.get("/api/recommendations").json["data"][0]["personalized"]
    response = member.post("/onboarding", data={"csrf_token": csrf(member), "favourite_genres": "Comedy",
                                                "preferred_content_types": "tv", "selected_favourites": "tv:4"})
    assert response.location == "/dashboard"
    ranked = member.get("/api/recommendations").json["data"]
    assert ranked[0]["personalized"]
    assert all(row["content_type"] == "tv" for row in ranked)
    assert write(member, "PATCH", "/api/preferences", {"favourite_genres": {"$ne": None}}).status_code == 400
    assert write(member, "PATCH", "/api/preferences", {"favourite_genres": ["Science Fiction"],
                                                       "preferred_content_types": ["movie"]}).status_code == 200
    assert member.get("/api/recommendations").json["data"][0]["content_type"] == "movie"


def test_similar_ranking_on_controlled_text():
    config = {key: getattr(Development, key) for key in dir(Development) if key.isupper()}
    rows = [{"content_type": "movie", "tmdb_id": ident, "title": title, "overview": overview}
            for ident, title, overview in [
                (1, "Source", "orbital antenna radio"),
                (2, "Twin", "orbital antenna radio"),
                (3, "Contrast", "baking bread kitchen"),
            ]]
    result = Ranker(rows, config).rank(similar_to="movie:1")
    assert [row["title"] for row in result] == ["Twin", "Contrast"]
    assert result[0]["score"] > result[1]["score"]
