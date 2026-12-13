"""Optional real MongoDB integration. TMDB calls are stubbed separately."""
import os
from uuid import uuid4

import pytest
from pymongo import MongoClient

from app import create_app
from app.services.tmdb import TMDB
from conftest import csrf, register


@pytest.mark.skipif(not os.getenv("TEST_MONGO_URI"), reason="TEST_MONGO_URI not configured")
def test_live_storage_across_application_instances(monkeypatch):
    uri = os.environ["TEST_MONGO_URI"]
    database = f"cinematch_test_{uuid4().hex}"
    overrides = dict(APP_ENV="testing", DEMO_MODE=False, MONGO_URI=uri, MONGO_DB_NAME=database,
                     TMDB_ACCESS_TOKEN="test-non-live-token", SECRET_KEY="test-" * 10)

    def fake_detail(self, kind, ident):
        return self.normalize({"id": ident, "title": "Database test title"}, kind, full=True)

    monkeypatch.setattr(TMDB, "detail", fake_detail)
    try:
        app = create_app(overrides)
        client = app.test_client()
        assert client.get("/health").json == {"status": "ok", "mode": "live"}
        assert register(client).status_code == 302
        for _ in range(2):
            response = client.post("/api/watchlist", json={"content_type": "movie", "tmdb_id": 1},
                                   headers={"X-CSRFToken": csrf(client, "/profile")})
            assert response.status_code == 200
        assert create_app(overrides).extensions["repo"].db.watchlist.count_documents({}) == 1
        assert app.extensions["repo"].db.content_cache.find_one()["full"]
    finally:
        with MongoClient(uri) as client:
            client.drop_database(database)
