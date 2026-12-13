"""Sparse TF-IDF, preference scoring and transparent recommendations."""
import re
import unicodedata
from collections import Counter
from threading import RLock

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.services.catalog import content_key

MOODS = {
    "Happy": (("Comedy", "Animation", "Family"), ("friendship", "celebration")),
    "Emotional": (("Drama", "Romance"), ("grief", "reconciliation")),
    "Relaxed": (("Comedy", "Family"), ("small town", "cooking")),
    "Excited": (("Action", "Thriller"), ("heist", "chase")),
    "Adventurous": (("Adventure", "Action", "Fantasy"), ("expedition", "exploration")),
    "Romantic": (("Romance",), ("second chance", "romantic comedy")),
    "Inspired": (("History", "Drama", "Documentary"), ("biography", "resilience")),
    "Curious": (("Mystery", "Documentary", "Science Fiction"), ("investigation", "discovery")),
    "Nostalgic": (("Family", "History", "Drama"), ("coming of age", "hometown")),
}


def normalized(value):
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", str(value)).casefold()))


def phrase(value, prefix):
    clean = normalized(value)
    return f"{prefix}_{clean.replace(' ', '_')}" if clean else ""


def features(row):
    genres = [phrase(x, "genre") for x in row.get("genres") or []]
    keywords = [phrase(x, "topic") for x in (row.get("keywords") or [])[:15]]
    people = [phrase(x, "person") for x in (row.get("cast") or [])[:4]]
    creators = [phrase(x, "creator") for x in (row.get("creators") or [])[:2]]
    overview = normalized(row.get("overview") or "")
    return " ".join(filter(None, [overview, *genres, *genres, *keywords, *people, *creators]))


class Ranker:
    def __init__(self, rows, config):
        self.weights = config["RANK_WEIGHTS"]
        self.signal = config["SIGNAL_WEIGHTS"]
        self.vectorizer = TfidfVectorizer(
            max_features=config["TFIDF_MAX_FEATURES"], min_df=config["TFIDF_MIN_DF"],
            ngram_range=(1, config["TFIDF_NGRAM_MAX"]), stop_words=config["TFIDF_STOP_WORDS"],
            sublinear_tf=True, token_pattern=r"(?u)\b\w+\b",
        )
        frame = pd.DataFrame(rows)
        if not frame.empty:
            frame = frame.dropna(subset=["content_type", "tmdb_id"]).drop_duplicates(
                ["content_type", "tmdb_id"], keep="last")
            frame = frame.astype(object).where(pd.notna(frame), None)
        self.rows = sorted(frame.to_dict("records"), key=content_key)
        self.index = {content_key(row): index for index, row in enumerate(self.rows)}
        try:
            self.matrix = self.vectorizer.fit_transform([features(row) for row in self.rows])
        except ValueError:
            self.matrix = None
        self.max_pop = max((row.get("popularity") or 0 for row in self.rows), default=1) or 1

    def vector(self, key, extra):
        if self.matrix is None:
            return None
        if key in self.index:
            return self.matrix[self.index[key]]
        if key in extra:
            return self.vectorizer.transform([features(extra[key])])
        return None

    def signals(self, prefs, interactions):
        positive = {}
        negative = {}
        signal = self.signal
        groups = [
            (prefs.get("selected_favourites", []), signal["favourite"]),
            ([content_key(x) for x in interactions.get("favourites", [])], signal["favourite"]),
            ([content_key(x) for x in interactions.get("watch_history", [])], signal["watched"]),
            ([content_key(x) for x in interactions.get("watchlist", [])], signal["watchlist"]),
            ([content_key(x) for x in interactions.get("recent_activity", [])
              if x["activity_type"] == "view"], signal["viewed"]),
        ]
        for keys, weight in groups:
            for key in keys:
                positive[key] = max(weight, positive.get(key, 0))
        for row in interactions.get("ratings", []):
            key, rating = content_key(row), row["rating"]
            if rating <= 2:
                negative[key] = signal["dislike"] * (3 - rating)
                positive.pop(key, None)
            elif rating >= 4:
                positive[key] = max(positive.get(key, 0), signal["five" if rating == 5 else "four"])
        for row in interactions.get("feedback", []):
            key = content_key(row)
            if row.get("sentiment") == "less":
                negative[key] = max(negative.get(key, 0), signal["dislike"] * 2)
                positive.pop(key, None)
            elif row.get("sentiment") == "more":
                positive[key] = max(positive.get(key, 0), signal["favourite"])
        return positive, negative

    def profile(self, weights, extra):
        vectors = [(key, v, weight) for key, weight in weights.items()
                   if (v := self.vector(key, extra)) is not None and v.nnz]
        if not vectors:
            return None, []
        aggregate = sparse.csr_matrix((1, self.matrix.shape[1]))
        for _, vector, weight in vectors:
            aggregate = aggregate + vector * weight
        return aggregate, vectors

    def rank(self, prefs=None, interactions=None, *, extra=None, mood="", allowed=None,
             similar_to=None, limit=20, diversity=True):
        prefs, interactions, extra = prefs or {}, interactions or {}, extra or {}
        positive, negative = self.signals(prefs, interactions)
        if similar_to:
            positive[similar_to] = 5
        profile, _ = self.profile(positive, extra)
        disliked, _ = self.profile(negative, extra)
        genres = set(prefs.get("favourite_genres", []))
        languages = set(prefs.get("preferred_languages", []))
        types = set(prefs.get("preferred_content_types", []))
        watched = {content_key(row) for row in interactions.get("watch_history", [])}
        watched.update(content_key(row) for row in interactions.get("watchlist", [])
                       if row.get("status") == "watched")
        similarity = cosine_similarity(self.matrix, profile).ravel() if profile is not None else None
        penalty = cosine_similarity(self.matrix, disliked).ravel() if disliked is not None else None
        moods = [mood] if mood in MOODS else prefs.get("preferred_moods", [])
        mood_genres = {genre for value in moods if value in MOODS for genre in MOODS[value][0]}
        mood_topics = {topic for value in moods if value in MOODS for topic in MOODS[value][1]}
        personalized = bool(genres or languages or profile is not None or penalty is not None
                            or mood_genres or (types and len(types) == 1))
        results = []
        for index, row in enumerate(self.rows):
            key = content_key(row)
            if (key in watched or key in negative or key == similar_to
                    or key in prefs.get("selected_favourites", [])
                    or (types and row["content_type"] not in types)
                    or (allowed is not None and key not in allowed)):
                continue
            row_genres = set(row.get("genres") or [])
            genre_hits = row_genres & genres
            mood_hits = row_genres & mood_genres
            topics = {normalized(topic) for topic in row.get("keywords") or []}
            language_hit = row.get("original_language") in languages
            votes = max(0, row.get("vote_count") or 0)
            quality = (votes * (row.get("vote_average") or 0) / 10 + 50 * .60) / (votes + 50)
            popularity = np.log1p(max(0, row.get("popularity") or 0)) / np.log1p(self.max_pop)
            values = {"quality": quality, "popularity": popularity}
            if similarity is not None:
                values["similarity"] = similarity[index]
            if genres:
                values["genre"] = min(1, len(genre_hits) / min(2, len(genres)))
            if languages:
                values["language"] = float(language_hit)
            if mood_genres:
                values["mood"] = min(1, .5 * len(mood_hits) + .5 * len(topics & mood_topics))
            score = sum(self.weights[name] * value for name, value in values.items())
            score /= sum(self.weights[name] for name in values)
            if penalty is not None:
                score -= self.weights["negative"] * penalty[index]
            reasons = []
            if genre_hits:
                reasons.append("Matches your interest in " + ", ".join(sorted(genre_hits)))
            if language_hit:
                reasons.append("In one of your preferred languages")
            if values.get("mood"):
                reasons.append("Matches " + ", ".join(moods).lower() + " through its genres or themes")
            if values.get("similarity", 0) > .015:
                if similar_to:
                    reasons.append("Shares themes or credits with this title")
                else:
                    reasons.append("Shares themes or credits with titles you selected or interacted with")
            if types and len(types) == 1 and not reasons:
                reasons.append("Matches your preferred format")
            if not reasons:
                reasons.append("Ranked using community rating and popularity")
            results.append(dict(row, score=float(np.clip(score, 0, 1)),
                                explanation=". ".join(reasons) + ".", personalized=personalized))
        results.sort(key=lambda row: (-row["score"], content_key(row)))
        if diversity:
            results = diversify(results, limit)
        return [dict(row, match=round(100 * row["score"]) if personalized else None)
                for row in results[:limit]]


def diversify(rows, limit):
    """Break up near-ties using primary genre and format."""
    remaining = rows.copy()
    selected = []
    groups = Counter()
    while remaining and len(selected) < limit:
        close = [row for row in remaining[:20] if row["score"] >= remaining[0]["score"] - .035]

        def key(row):
            return ((row.get("genres") or [""])[0], row["content_type"])

        chosen = max(close, key=lambda row: row["score"] - .012 * groups[key(row)])
        groups[key(chosen)] += 1
        selected.append(chosen)
        remaining.remove(chosen)
    return selected


class Engine:
    def __init__(self, catalog, config):
        self.catalog = catalog
        self.config = config
        self.model = None
        self.signature = None
        self.lock = RLock()

    def get(self):
        rows = self.catalog.candidates()
        signature = tuple((content_key(row), features(row), row.get("vote_average"),
                           row.get("vote_count"), row.get("popularity"),
                           row.get("original_language"), row.get("release_date"), row.get("title"))
                          for row in rows)
        with self.lock:
            if signature != self.signature:
                self.model = Ranker(rows, self.config)
                self.signature = signature
            return self.model
