"""Server-side TMDB calls, normalization and availability."""
import re
import time
from email.utils import parsedate_to_datetime
from threading import RLock
from urllib.parse import urlsplit

import requests
from cachetools import TTLCache

from app.services.repository import now

IMAGE_PATH = re.compile(r"/[a-zA-Z0-9_.-]+")
TMDB_GENRES = {
    "movie": {28: "Action", 12: "Adventure", 16: "Animation", 35: "Comedy",
              80: "Crime", 99: "Documentary", 18: "Drama", 10751: "Family",
              14: "Fantasy", 36: "History", 27: "Horror", 10402: "Music",
              9648: "Mystery", 10749: "Romance", 878: "Science Fiction",
              53: "Thriller", 10752: "War", 37: "Western"},
    "tv": {10759: "Action & Adventure", 16: "Animation", 35: "Comedy", 80: "Crime",
           99: "Documentary", 18: "Drama", 10751: "Family", 10762: "Kids",
           9648: "Mystery", 10763: "News", 10764: "Reality",
           10765: "Sci-Fi & Fantasy", 10766: "Soap", 10767: "Talk",
           10768: "War & Politics", 37: "Western"},
}
GENRE_ALIASES = {"Action & Adventure": ["Action", "Adventure"],
                 "Sci-Fi & Fantasy": ["Science Fiction", "Fantasy"],
                 "War & Politics": ["War"]}


class UpstreamError(Exception):
    def __init__(self, status=503):
        self.status = status
        super().__init__("The TMDB catalog is temporarily unavailable.")


def retry_delay(value, fallback):
    if not value:
        return fallback
    try:
        return max(0, float(value))
    except ValueError:
        try:
            return max(0, (parsedate_to_datetime(value) - now()).total_seconds())
        except (ValueError, TypeError):
            return fallback


class TMDB:
    def __init__(self, config):
        self.base = config["TMDB_BASE_URL"]
        self.language = config["DEFAULT_LANGUAGE"]
        self.token = config["TMDB_ACCESS_TOKEN"]
        self.api_key = config["TMDB_API_KEY"]
        self.cache = TTLCache(maxsize=1024, ttl=config["CACHE_TTL"])
        self.lock = RLock()

    def get(self, path, **params):
        query = {"language": self.language, **params}
        key = (path, tuple(sorted(query.items())))
        with self.lock:
            if (cached := self.cache.get(key)) is not None:
                return cached
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        else:
            query["api_key"] = self.api_key
        for attempt in range(3):
            delay = .3 * (2 ** attempt)
            try:
                response = requests.get(f"{self.base}/{path}", params=query, headers=headers,
                                        timeout=(2, 4), allow_redirects=False)
                if response.ok and response.status_code == 200:
                    data = response.json()
                    if not isinstance(data, dict):
                        raise UpstreamError()
                    with self.lock:
                        self.cache[key] = data
                    return data
                if response.status_code == 404:
                    raise UpstreamError(404)
                if response.status_code == 429:
                    delay = retry_delay(response.headers.get("Retry-After"), delay)
                elif response.status_code not in (500, 502, 503, 504):
                    raise UpstreamError()
            except (requests.ConnectionError, requests.Timeout):
                pass
            except (ValueError, requests.RequestException):
                raise UpstreamError() from None
            if attempt < 2 and delay <= 2:
                time.sleep(delay)
            else:
                break
        raise UpstreamError()

    def genre_map(self, kind):
        data = self.get(f"genre/{kind}/list")
        return {**TMDB_GENRES[kind], **{row["id"]: row["name"] for row in data.get("genres", [])}}

    def normalize(self, value, kind, *, full=False, mapping=None):
        title = value.get("title") if kind == "movie" else value.get("name")
        date = (value.get("release_date") if kind == "movie" else value.get("first_air_date")) or ""
        genres = [row["name"] for row in value.get("genres", []) if row.get("name")]
        if not genres:
            mapping = mapping or TMDB_GENRES[kind]
            genres = [mapping[ident] for ident in value.get("genre_ids", []) if ident in mapping]
        genres = list(dict.fromkeys(part for genre in genres
                                    for part in GENRE_ALIASES.get(genre, [genre])))
        credits = value.get("credits") or {}
        keywords = value.get("keywords") or {}
        video = next((row["key"] for row in (value.get("videos") or {}).get("results", [])
                      if row.get("site") == "YouTube" and row.get("type") == "Trailer"
                      and row.get("official") and re.fullmatch(r"[\w-]{11}", row.get("key", ""))), "")
        creators = (value.get("created_by") or []) if kind == "tv" else [
            row for row in credits.get("crew", []) if row.get("job") == "Director"]
        return dict(
            tmdb_id=value["id"], source="tmdb", source_id=str(value["id"]),
            content_type=kind, title=title or "Untitled",
            overview=value.get("overview") or "", release_date=date, genres=genres,
            original_language=value.get("original_language") or "",
            vote_average=value.get("vote_average") or 0, vote_count=value.get("vote_count") or 0,
            popularity=value.get("popularity") or 0, poster_path=value.get("poster_path"),
            backdrop_path=value.get("backdrop_path"), tagline=value.get("tagline") or "",
            cast=[row["name"] for row in credits.get("cast", [])[:8] if row.get("name")],
            keywords=[row["name"] for row in keywords.get("keywords", keywords.get("results", []))
                      if row.get("name")],
            creators=[row["name"] for row in creators if row.get("name")],
            production=[row["name"] for row in value.get("production_companies", [])
                        if row.get("name")],
            runtime=value.get("runtime"), seasons=value.get("number_of_seasons"),
            episodes=value.get("number_of_episodes"), trailer=video, full=full,
            availability=(value.get("watch/providers") or {}).get("results", {}),
        )

    def listing(self, path, kind, **params):
        data = self.get(path, **params)
        mapping = self.genre_map(kind)
        rows = [self.normalize(row, kind, mapping=mapping) for row in data.get("results", [])
                if isinstance(row, dict) and type(row.get("id")) is int and not row.get("adult")]
        return rows, min(data.get("total_pages") or 1, 500)

    def detail(self, kind, ident):
        data = self.get(f"{kind}/{ident}", append_to_response="credits,keywords,videos,watch/providers")
        if data.get("adult"):
            raise UpstreamError(404)
        if data.get("id") != ident:
            raise UpstreamError()
        return self.normalize(data, kind, full=True)

    def providers(self, kind, region):
        data = self.get(f"watch/providers/{kind}", watch_region=region)
        return sorted((row for row in data.get("results", []) if row.get("provider_name")
                       and type(row.get("provider_id")) is int), key=lambda row: row["provider_name"].casefold())

    def image(self, path, size, field):
        if not isinstance(path, str) or not IMAGE_PATH.fullmatch(path):
            return ""
        images = self.get("configuration").get("images", {})
        base = images.get("secure_base_url", "")
        if base != "https://image.tmdb.org/t/p/":
            return ""
        sizes = images.get(field, [])
        size = size if size in sizes else "original" if "original" in sizes else ""
        return f"{base}{size}{path}" if size else ""


def provider_link(value):
    try:
        url = urlsplit(value or "")
        if (url.scheme == "https" and url.netloc == "www.themoviedb.org"
                and re.fullmatch(r"/(?:movie|tv)/[a-zA-Z0-9-]+/watch/?", url.path)):
            return value
    except ValueError:
        pass
    return ""
