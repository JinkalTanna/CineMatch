"""Allow-listed request values shared by HTML and JSON endpoints."""
import re

from flask import abort, request

TYPES = ("movie", "tv", "book", "video")
GENRES = ("Action", "Adventure", "Animation", "Comedy", "Crime", "Documentary",
          "Drama", "Family", "Fantasy", "History", "Horror", "Mystery",
          "Romance", "Science Fiction", "Thriller", "War", "Western",
          "Music", "Reality", "Soap", "Talk", "News", "Kids")
LANGUAGES = dict(en="English", hi="Hindi", gu="Gujarati", ta="Tamil", te="Telugu",
                 ml="Malayalam", ko="Korean", ja="Japanese", es="Spanish", fr="French")
STATUSES = {"planned": "Plan to enjoy", "watching": "In progress", "watched": "Watched",
            "reading": "Reading", "read": "Read"}
ITEM_PATTERN = re.compile(r"(movie|tv|book|video):([1-9][0-9]{0,9})")


def item_ref(kind, ident):
    if kind not in TYPES or type(ident) is not int or not 0 < ident < 10**10:
        abort(400, description="Choose a valid catalog item.")
    return kind, ident


def region(value):
    if isinstance(value, str) and re.fullmatch(r"[A-Za-z]{2}", value):
        return value.upper()
    abort(400, description="Enter a two-letter country code.")


def integer(value, default, minimum, maximum):
    if value in ("", None):
        return default
    if type(value) is int or isinstance(value, str) and re.fullmatch(r"[0-9]{1,10}", value):
        result = int(value)
        if minimum <= result <= maximum:
            return result
    abort(400, description="A number is out of range.")


def query_text(value, maximum=100):
    if isinstance(value, str) and len(value) <= maximum:
        return " ".join(value.split())
    abort(400, description="Enter a shorter search term.")


def payload():
    if not request.is_json:
        return request.form
    body = request.get_json()
    if not isinstance(body, dict):
        abort(400, description="Provide a JSON object.")
    return body
