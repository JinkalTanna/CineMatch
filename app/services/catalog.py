"""Shared catalog used by browsing, collections and the ranker."""
import json
from pathlib import Path
from datetime import timedelta
from threading import RLock

from flask import abort

from app.services.repository import now
from app.services.external_catalog import OpenLibrary, YouTube
from app.services.tmdb import GENRE_ALIASES, TMDB, UpstreamError
from app.services.validation import TYPES
from config import ROOT

SECTIONS = {"movie": ("trending", "popular", "top_rated", "upcoming", "now_playing"),
            "tv": ("trending", "popular", "top_rated", "airing_today", "on_the_air")}
SORTS = dict(popularity="Popularity", rating="Highest rated", latest="Latest release",
             oldest="Oldest release", relevance="Relevance")

# Deliberately fictional, reproducible cross-format records for local demos.
DEMO_EXTRA = [
    {"tmdb_id": 101, "source": "openlibrary", "source_id": "demo-first-contact-novel",
     "content_type": "book", "title": "The Listening Planet", "overview": "A young linguist deciphers a signal from a sleeping world and discovers a first-contact archive.",
     "keywords": ["first contact", "deep space", "discovery", "language"], "genres": ["Science Fiction", "Adventure"],
     "creators": ["Mira Vale"], "original_language": "en", "release_date": "2024-09-10", "runtime": None,
     "vote_average": 8.1, "vote_count": 120, "popularity": 72, "art": "orbit", "demo_label": "Fictional demo book"},
    {"tmdb_id": 102, "source": "youtube", "source_id": "demo-signal-explainer",
     "content_type": "video", "title": "How We Listen for Alien Signals", "overview": "A fictional science explainer follows radio astronomers as they test a possible first-contact transmission.",
     "keywords": ["first contact", "deep space", "discovery", "radio astronomy"], "genres": ["Science Fiction", "Documentary"],
     "creators": ["CineMatch Lab"], "original_language": "en", "release_date": "2025-02-01", "runtime": 14,
     "vote_average": 7.9, "vote_count": 90, "popularity": 68, "art": "horizon", "demo_label": "Fictional demo video",
     "external_url": "https://www.youtube.com/"},
    {"tmdb_id": 103, "source": "openlibrary", "source_id": "demo-tidal-gardens",
     "content_type": "book", "title": "Tidal Gardens", "overview": "A quiet coastal novel about rebuilding a community garden after a storm.",
     "keywords": ["community", "gardening", "rebuilding"], "genres": ["Drama"], "creators": ["Noor Sen"],
     "original_language": "en", "release_date": "2023-06-12", "runtime": None, "vote_average": 7.4,
     "vote_count": 50, "popularity": 35, "art": "kitchen", "demo_label": "Fictional demo book"},
    {"tmdb_id": 104, "source": "youtube", "source_id": "demo-repairing-orbits",
     "content_type": "video", "title": "Repairing Orbits: A Spacecraft Workshop", "overview": "A fictional quick-watch video about repairing instruments for a far-space mission.",
     "keywords": ["deep space", "expedition", "repair"], "genres": ["Science Fiction", "Documentary"],
     "creators": ["CineMatch Lab"], "original_language": "en", "release_date": "2025-03-04", "runtime": 9,
     "vote_average": 7.2, "vote_count": 44, "popularity": 38, "art": "parallel", "demo_label": "Fictional demo video",
     "external_url": "https://www.youtube.com/"},
]


def content_key(row):
    return f"{row['content_type']}:{row['tmdb_id']}"


class Catalog:
    def __init__(self, config, repository):
        self.demo = config["DEMO_MODE"]
        self.path = ROOT / "data/demo/catalog.json" if self.demo else Path(config["DATASET_PATH"])
        self.repo = repository
        self.ttl = timedelta(seconds=config["CACHE_TTL"])
        self.tmdb = (None if self.demo or not (config["TMDB_API_KEY"] or config["TMDB_ACCESS_TOKEN"])
                     else TMDB(config))
        self.books = None if self.demo else OpenLibrary(config)
        self.videos = None if self.demo else YouTube(config)
        self.lock = RLock()
        self.file_stamp = None
        self.prepared = {}

    def prepared_rows(self):
        with self.lock:
            stamp = self.path.stat().st_mtime_ns if self.path.is_file() else None
            if self.file_stamp != stamp:
                rows = json.loads(self.path.read_text(encoding="utf-8")) if stamp else []
                rows = [dict(row, source=row.get("source", "tmdb"),
                             source_id=str(row.get("source_id", row["tmdb_id"]))) for row in rows]
                if self.demo:
                    rows.extend(DEMO_EXTRA)
                self.prepared = {content_key(row): row for row in rows}
                self.file_stamp = stamp
            return self.prepared

    def remember(self, rows, rich=False):
        for row in rows:
            key = dict(content_type=row["content_type"], tmdb_id=row["tmdb_id"])
            stamp = now()
            target = dict(row, expires_at=stamp + self.ttl, cached_at=stamp)
            if not rich:
                # Preserve still-fresh rich metadata when listing data arrives.
                self.repo.db.content_cache.update_one(
                    key, {"$setOnInsert": target}, upsert=True
                )
                self.repo.db.content_cache.update_one(
                    {**key, "$or": [{"full": False}, {"expires_at": {"$lte": stamp}}]},
                    {"$set": target},
                )
            else:
                self.repo.db.content_cache.update_one(key, {"$set": target}, upsert=True)

    def detail(self, kind, ident):
        if self.demo:
            return self.prepared_rows().get(f"{kind}:{ident}")
        if kind in ("book", "video"):
            return self.repo.db.content_cache.find_one(
                {"content_type": kind, "tmdb_id": ident, "expires_at": {"$gt": now()}},
                {"_id": 0, "expires_at": 0, "cached_at": 0},
            )
        if not self.tmdb:
            return None
        key = dict(content_type=kind, tmdb_id=ident, full=True, expires_at={"$gt": now()})
        stored = self.repo.db.content_cache.find_one(key, {"_id": 0, "expires_at": 0, "cached_at": 0})
        if stored:
            return stored
        try:
            row = self.tmdb.detail(kind, ident)
        except UpstreamError as exc:
            if exc.status == 404:
                return None
            raise
        self.remember([row], rich=True)
        return row

    def related_metadata(self, keys):
        prepared = self.prepared_rows()
        if self.demo:
            return {key: prepared[key] for key in keys if key in prepared}
        matches = {}
        if keys:
            identities = []
            for key in keys:
                kind, number = key.split(":")
                identities.append(dict(content_type=kind, tmdb_id=int(number)))
            for row in self.repo.db.content_cache.find(
                {"$or": identities, "expires_at": {"$gt": now()}},
                {"_id": 0, "expires_at": 0, "cached_at": 0},
            ):
                matches[content_key(row)] = row
            for key in keys:
                if key not in matches:
                    kind, number = key.split(":")
                    try:
                        row = self.detail(kind, int(number))
                    except UpstreamError:
                        row = None
                    if row:
                        matches[key] = row
                    elif key in prepared:
                        matches[key] = prepared[key]
        return matches

    def candidates(self):
        if self.demo:
            return list(self.prepared_rows().values())
        prepared = self.prepared_rows()
        rows = dict(prepared)
        if not rows:
            for kind in ("movie", "tv"):
                if not self.tmdb:
                    continue
                for section in ("popular", "trending"):
                    result, _ = self.section(kind, section)
                    rows.update({content_key(row): row for row in result})
        return list(rows.values())

    def section(self, kind, section, page=1):
        if section not in SECTIONS[kind]:
            abort(400, description="Unknown catalog section.")
        if self.demo:
            rows = [row for row in self.prepared_rows().values() if row["content_type"] == kind]
            if section in ("upcoming", "now_playing", "airing_today", "on_the_air"):
                rows = []
            sort_rows(rows, "rating" if section == "top_rated" else "popularity")
            return paginate(rows, page)
        if not self.tmdb:
            return [], 1
        path = f"trending/{kind}/week" if section == "trending" else f"{kind}/{section}"
        rows, pages = self.tmdb.listing(path, kind, page=page)
        self.remember(rows)
        return rows, pages

    def browse_kind(self, kind, filters, page):
        if self.demo:
            return paginate(self.local_browse(
                list(self.prepared_rows().values()), dict(filters, kind=kind)), page)
        if kind == "book":
            rows, pages = self.books.search(filters["q"] or filters["keyword"], page)
            self.remember(rows)
            return self.local_browse(rows, filters), pages
        if kind == "video":
            rows, pages = self.videos.search(filters["q"] or filters["keyword"], page)
            self.remember(rows)
            return self.local_browse(rows, filters), pages
        if not self.tmdb:
            return [], 1
        search = filters["q"]
        if search:
            rows, pages = self.tmdb.listing(f"search/{kind}", kind, query=search,
                                            include_adult="false", page=page)
            if filters["provider"] or filters["keyword"]:
                rows = [self.detail(kind, row["tmdb_id"]) for row in rows]
                rows = [row for row in rows if row]
            rows = self.local_browse(rows, filters, match_query=False)
        else:
            params = dict(include_adult="false", page=page, watch_region=filters["region"])
            if filters["genre"]:
                ids = [ident for ident, name in self.tmdb.genre_map(kind).items()
                       if filters["genre"] in GENRE_ALIASES.get(name, [name])]
                if not ids:
                    return [], 1
                params["with_genres"] = "|".join(map(str, ids))
            if filters["keyword"]:
                choices = self.tmdb.get("search/keyword", query=filters["keyword"]).get("results", [])
                keyword_ids = [str(choice["id"]) for choice in choices[:10]
                               if type(choice.get("id")) is int]
                if not keyword_ids:
                    return [], 1
                params["with_keywords"] = "|".join(keyword_ids)
            year = "primary_release_year" if kind == "movie" else "first_air_date_year"
            sorts = {"rating": "vote_average.desc", "latest": "primary_release_date.desc",
                     "oldest": "primary_release_date.asc"}
            if kind == "tv":
                sorts.update(latest="first_air_date.desc", oldest="first_air_date.asc")
            params["sort_by"] = sorts.get(filters["sort"], "popularity.desc")
            if filters["sort"] == "rating":
                params["vote_count.gte"] = 25
            for target, value in ((year, filters["year"]), ("vote_average.gte", filters["rating"]),
                                  ("with_original_language", filters["language"]),
                                  ("with_watch_providers", filters["provider"])):
                if value:
                    params[target] = value
            rows, pages = self.tmdb.listing(f"discover/{kind}", kind, **params)
        self.remember(rows)
        return rows, pages

    @staticmethod
    def local_browse(rows, filters, match_query=True):
        query = filters["q"].casefold()
        keyword = filters.get("keyword", "").casefold()
        found = [row for row in rows if
                 (not filters["kind"] or row["content_type"] == filters["kind"])
                 and (not filters["genre"] or filters["genre"] in row.get("genres", []))
                 and (not filters["year"] or row.get("release_date", "").startswith(str(filters["year"])))
                 and (not filters["language"] or filters["language"] == row.get("original_language"))
                 and row.get("vote_average", 0) >= filters["rating"]
                 and (not filters.get("time") or
                      (filters["time"] == "quick" and row.get("runtime") and row["runtime"] <= 30) or
                      (filters["time"] == "movie_night" and row["content_type"] == "movie") or
                      (filters["time"] == "read" and row["content_type"] == "book"))
                 and (not filters["provider"] or any(
                     p.get("provider_id") == filters["provider"]
                     for mode, providers in row.get("availability", {}).get(filters["region"], {}).items()
                     if mode != "link" for p in providers))
                 and (not keyword or any(keyword in term.casefold()
                                          for term in row.get("keywords", [])))
                 and (not query or not match_query or query in " ".join(
                      [row["title"], *row.get("genres", []), *row.get("keywords", [])]).casefold())]
        sort_rows(found, filters["sort"])
        if query and filters["sort"] == "relevance":
            found.sort(key=lambda row: (row["title"].casefold() != query,
                                       not row["title"].casefold().startswith(query)))
        return found

    def browse(self, filters, page):
        if self.demo:
            return paginate(self.local_browse(list(self.prepared_rows().values()), filters), page)
        if filters["kind"]:
            return self.browse_kind(filters["kind"], filters, page)
        movie, mp = self.browse_kind("movie", filters, page)
        tv, tp = self.browse_kind("tv", filters, page)
        book, bp = self.browse_kind("book", filters, page)
        video, vp = self.browse_kind("video", filters, page)
        combined = movie + tv + book + video
        sort_rows(combined, filters["sort"])
        if filters["q"] and filters["sort"] == "relevance":
            query = filters["q"].casefold()
            combined.sort(key=lambda row: (
                row["title"].casefold() != query, not row["title"].casefold().startswith(query)
            ))
        return combined, max(mp, tp, bp, vp)

    def image(self, row, mode):
        if self.demo:
            if mode == "backdrop" and content_key(row) == "movie:1":
                return "/static/images/quiet-orbit.webp"
            return ""
        if mode == "poster" and row.get("cover_url"):
            return row["cover_url"]
        if mode == "poster" and row.get("thumbnail_url"):
            return row["thumbnail_url"]
        if not self.tmdb:
            return ""
        size, field = ("w1280", "backdrop_sizes") if mode == "backdrop" else ("w342", "poster_sizes")
        try:
            return self.tmdb.image(row.get(f"{mode}_path"), size, field)
        except UpstreamError:
            return ""


def sort_rows(rows, order):
    if order == "oldest":
        rows.sort(key=lambda row: (row.get("release_date") or "9999", content_key(row)))
        return
    field = {"rating": "vote_average", "latest": "release_date"}.get(order, "popularity")
    rows.sort(key=lambda row: (row.get(field) or ("" if field == "release_date" else 0),
                               row.get("vote_count", 0), content_key(row)), reverse=True)


def paginate(rows, page, size=12):
    return rows[(page - 1) * size:page * size], max(1, (len(rows) + size - 1) // size)
