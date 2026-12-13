"""Environment-driven Flask configuration."""
import os
import re
import secrets
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")


class Development:
    SESSION_COOKIE_HTTPONLY = REMEMBER_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = REMEMBER_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)
    REMEMBER_COOKIE_DURATION = timedelta(days=14)
    SESSION_REFRESH_EACH_REQUEST = False
    MAX_CONTENT_LENGTH = 64 * 1024
    MAX_FORM_PARTS = 120
    CACHE_TTL = 3600
    RECOMMENDATION_LIMIT = 20
    DEFAULT_REGION = "IN"
    DEFAULT_LANGUAGE = "en-US"
    DATASET_PATH = ROOT / "data/processed/catalog.json"
    RATELIMIT_HEADERS_ENABLED = True
    TFIDF_MAX_FEATURES = 20000
    TFIDF_MIN_DF = 1
    TFIDF_NGRAM_MAX = 2
    TFIDF_STOP_WORDS = None
    RANK_WEIGHTS = dict(similarity=.45, genre=.25, language=.15, quality=.10,
                        popularity=.05, mood=.30, negative=.35)
    SIGNAL_WEIGHTS = dict(favourite=5, five=5, four=3, watched=1,
                          watchlist=1, viewed=.25, dislike=2)


class Testing(Development):
    TESTING = True
    RATELIMIT_ENABLED = False


class Production(Development):
    SESSION_COOKIE_SECURE = REMEMBER_COOKIE_SECURE = True
    DEBUG = False


def configure(app, overrides=None):
    mode = (overrides or {}).get("APP_ENV", os.getenv("APP_ENV", "development"))
    modes = {"development": Development, "testing": Testing, "production": Production}
    if mode not in modes:
        raise RuntimeError("APP_ENV must be development, testing or production.")
    app.config.from_object(modes[mode])
    app.config.update(
        APP_ENV=mode,
        DEMO_MODE=os.getenv("DEMO_MODE", "false").lower() == "true",
        SECRET_KEY=os.getenv("SECRET_KEY"),
        MONGO_URI=os.getenv("MONGO_URI", "mongodb://localhost:27017/"),
        MONGO_DB_NAME=os.getenv("MONGO_DB_NAME", "cinematch"),
        TMDB_API_KEY=os.getenv("TMDB_API_KEY", ""),
        TMDB_ACCESS_TOKEN=os.getenv("TMDB_ACCESS_TOKEN", ""),
        OPEN_LIBRARY_BASE_URL=os.getenv("OPEN_LIBRARY_BASE_URL", "https://openlibrary.org"),
        YOUTUBE_API_KEY=os.getenv("YOUTUBE_API_KEY", ""),
        YOUTUBE_BASE_URL=os.getenv("YOUTUBE_BASE_URL", "https://www.googleapis.com/youtube/v3"),
        TMDB_BASE_URL=os.getenv("TMDB_BASE_URL", "https://api.themoviedb.org/3"),
        RATELIMIT_STORAGE_URI=os.getenv("RATELIMIT_STORAGE_URI", "memory://"),
    )
    for key in ("DEFAULT_REGION", "DEFAULT_LANGUAGE"):
        app.config[key] = os.getenv(key, app.config[key])
    for key in ("CACHE_TTL", "RECOMMENDATION_LIMIT", "TFIDF_MAX_FEATURES",
                "TFIDF_MIN_DF", "TFIDF_NGRAM_MAX"):
        app.config[key] = int(os.getenv(key, app.config[key]))
        if app.config[key] < 1:
            raise RuntimeError(f"{key} must be positive.")
    app.config.update(overrides or {})
    cfg = app.config
    if not re.fullmatch(r"[A-Z]{2}", cfg["DEFAULT_REGION"]):
        raise RuntimeError("DEFAULT_REGION must be a two-letter uppercase country code.")
    if mode == "production":
        cfg["DEBUG"] = False
        if cfg["DEMO_MODE"]:
            raise RuntimeError("Temporary demo storage is for local development only.")
    if cfg["DEMO_MODE"] and not cfg["SECRET_KEY"]:
        cfg["SECRET_KEY"] = secrets.token_urlsafe(48)
    if not cfg["SECRET_KEY"] or len(cfg["SECRET_KEY"]) < 32:
        raise RuntimeError("Set SECRET_KEY to a random value of at least 32 characters.")
    if cfg["TMDB_BASE_URL"] != "https://api.themoviedb.org/3":
        raise RuntimeError("TMDB_BASE_URL must use the official HTTPS API.")
