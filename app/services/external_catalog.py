"""Best-effort Open Library and YouTube adapters for the shared catalog."""
import hashlib
from math import ceil

import requests


def local_id(source, source_id):
    """Keep route IDs integer-compatible while retaining the provider item ID."""
    return int.from_bytes(hashlib.sha256(f"{source}:{source_id}".encode()).digest()[:5], "big") or 1


class OpenLibrary:
    def __init__(self, config):
        self.base = config["OPEN_LIBRARY_BASE_URL"].rstrip("/")

    def search(self, query, page=1, limit=20):
        if not query:
            return [], 1
        try:
            response = requests.get(
                f"{self.base}/search.json", params={"q": query, "page": page, "limit": limit},
                timeout=(2, 4),
            )
            response.raise_for_status()
            data = response.json()
        except (requests.RequestException, ValueError):
            return [], 1
        rows = []
        for doc in data.get("docs", []):
            source_id = doc.get("key", "").removeprefix("/works/")
            title = doc.get("title")
            if not source_id or not title:
                continue
            rows.append({"tmdb_id": local_id("openlibrary", source_id), "source": "openlibrary",
                         "source_id": source_id, "content_type": "book", "title": title,
                         "overview": " ".join((doc.get("first_sentence") or [])[:1]),
                         "keywords": (doc.get("subject") or [])[:15], "genres": [],
                         "creators": (doc.get("author_name") or [])[:3],
                         "original_language": (doc.get("language") or [""])[0],
                         "release_date": str(doc.get("first_publish_year") or ""), "runtime": None,
                         "vote_average": 0, "vote_count": 0,
                         "popularity": doc.get("edition_count") or 0,
                         "poster_path": None, "backdrop_path": None,
                         "cover_url": (f"https://covers.openlibrary.org/b/id/{doc['cover_i']}-L.jpg"
                                       if doc.get("cover_i") else ""), "full": False})
        pages = max(1, ceil(min(int(data.get("numFound") or 0), 10_000) / limit))
        return rows, pages


class YouTube:
    def __init__(self, config):
        self.base = config["YOUTUBE_BASE_URL"].rstrip("/")
        self.key = config["YOUTUBE_API_KEY"]

    def search(self, query, page=1, limit=20):
        if not query or not self.key:
            return [], 1
        token = ""
        data = {}
        try:
            for _ in range(page):
                params = {"part": "snippet", "type": "video", "q": query,
                          "maxResults": limit, "key": self.key}
                if token:
                    params["pageToken"] = token
                response = requests.get(f"{self.base}/search", params=params, timeout=(2, 4))
                response.raise_for_status()
                data = response.json()
                token = data.get("nextPageToken", "")
                if not token:
                    break
        except (requests.RequestException, ValueError):
            return [], 1
        rows = []
        for item in data.get("items", []):
            source_id = item.get("id", {}).get("videoId", "")
            snippet = item.get("snippet", {})
            if not source_id or not snippet.get("title"):
                continue
            rows.append({"tmdb_id": local_id("youtube", source_id), "source": "youtube",
                         "source_id": source_id, "content_type": "video", "title": snippet["title"],
                         "overview": snippet.get("description", ""), "keywords": [], "genres": [],
                         "creators": [snippet.get("channelTitle", "")], "original_language": "",
                         "release_date": snippet.get("publishedAt", "")[:10], "runtime": None,
                         "vote_average": 0, "vote_count": 0, "popularity": 0, "poster_path": None,
                         "backdrop_path": None,
                         "thumbnail_url": (snippet.get("thumbnails", {}).get("high", {}).get("url")
                                           or snippet.get("thumbnails", {}).get("medium", {}).get("url")
                                           or snippet.get("thumbnails", {}).get("default", {}).get("url", "")),
                         "external_url": f"https://www.youtube.com/watch?v={source_id}",
                         "full": False})
        return rows, page + 1 if token else page
