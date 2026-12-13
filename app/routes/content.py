"""Public discovery, details, search and provider routes."""
from flask import Blueprint, abort, current_app, redirect, render_template, request, url_for
from flask_login import current_user

from app.extensions import limiter
from app.routes.common import active_profile_id, catalog, ok, preferences, public_item, ranker, repo
from app.routes.library import COLLECTIONS
from app.services.catalog import SECTIONS, SORTS, content_key
from app.services.tmdb import provider_link
from app.services.validation import GENRES, TYPES, integer, item_ref, query_text, region

content = Blueprint("content", __name__)
SECTION_LABELS = {"trending": "Trending", "popular": "Popular", "top_rated": "Top rated",
                  "upcoming": "Upcoming", "now_playing": "Now playing",
                  "airing_today": "Airing today", "on_the_air": "On the air"}
PROVIDER_MODES = {"flatrate": "Subscription", "rent": "Rental", "buy": "Purchase",
                  "free": "Free", "ads": "Ad-supported"}


def current_region(value=None):
    return region(value or preferences().get("preferred_region") or current_app.config["DEFAULT_REGION"])


def browse_filters(kind=""):
    q = query_text(request.args.get("q", ""))
    keyword = query_text(request.args.get("keyword", ""), maximum=60)
    kind = kind or request.args.get("kind", "")
    genre = request.args.get("genre", "")
    language = request.args.get("language", "")
    order = request.args.get("sort", "relevance" if q else "popularity")
    time_filter = request.args.get("time", "")
    if (kind and kind not in TYPES or genre and genre not in GENRES
            or language and (len(language) not in (2, 3) or not language.isascii()
                             or not language.isalpha()) or order not in (*SORTS, "match")
            or time_filter not in ("", "quick", "movie_night", "read")):
        abort(400, description="One of the selected filters is invalid.")
    return dict(kind=kind, genre=genre, language=language, sort=order, q=q, keyword=keyword,
                year=integer(request.args.get("year"), None, 1870, 2100),
                rating=integer(request.args.get("rating"), 0, 0, 10),
                provider=integer(request.args.get("provider"), None, 1, 10**10 - 1),
                time=time_filter,
                region=current_region(request.args.get("region")))


@content.get("/")
def home():
    if current_user.is_authenticated:
        return redirect(url_for("personal.dashboard"))
    return redirect(url_for("auth.login_page"))


@content.get("/explore", endpoint="explore")
@content.get("/movies", defaults={"kind": "movie"})
@content.get("/tv", defaults={"kind": "tv"})
@content.get("/books", defaults={"kind": "book"})
@content.get("/videos", defaults={"kind": "video"})
@content.get("/search", endpoint="search")
def browse(kind=""):
    route = request.path
    title = {"/explore": "Explore", "/movies": "Movies", "/tv": "TV series",
             "/books": "Books & novels", "/videos": "YouTube videos", "/search": "Search"}.get(route, "Explore")
    filters = browse_filters(kind)
    page = integer(request.args.get("page"), 1, 1, 500)
    section = request.args.get("section", "")
    if filters["sort"] == "match":
        abort(400, description="Match sorting is available under For you.")
    if section:
        if kind not in TYPES:
            abort(400, description="Select a catalog format first.")
        rows, pages = catalog().section(kind, section, page)
    elif route == "/search" and not (filters["q"] or filters["keyword"]):
        rows, pages = [], 1
    else:
        rows, pages = catalog().browse(filters, page)
    recent = (repo().items("search_history", current_user.uid, 10, active_profile_id())
              if current_user.is_authenticated and route == "/search" else [])
    return render_template(
        "catalog.html", title=title, rows=rows, filters=filters, genres=GENRES,
        sorts=SORTS, page=page, pages=pages, section=section,
        sections={k: SECTION_LABELS[k] for k in SECTIONS.get(kind, ())}, recent=recent,
        fixed_kind=bool(kind), search_page=route == "/search",
    )


@content.post("/search")
@limiter.limit("45 per minute")
def record_search():
    q = query_text(request.form.get("q", ""))
    if q and current_user.is_authenticated:
        profile_id = active_profile_id()
        if profile_id:
            repo().touch("search_history", dict(user_id=current_user.uid, profile_id=profile_id, query=q), 20)
    return redirect(url_for("content.search", q=q, _anchor="results"))


@content.get("/content/<kind>/<int:ident>")
def details(kind, ident):
    item_ref(kind, ident)
    row = catalog().detail(kind, ident)
    if not row:
        abort(404, description="That title could not be found.")
    region_code = current_region(request.args.get("region"))
    availability = row.get("availability", {}).get(region_code, {})
    user_items = {}
    recommended = []
    key = content_key(row)
    model = ranker()
    if current_user.is_authenticated:
        from app.routes.personal import interactions

        user_items = {name: repo().item(col, current_user.uid, kind, ident, active_profile_id())
                      for name, col in COLLECTIONS.items()}
        recommended = model.rank(preferences(), interactions(), limit=7)
        recommended = [item for item in recommended if content_key(item) != key
                       and item["personalized"]][:6]
    similar = model.rank(similar_to=key, extra={key: row}, limit=6)
    return render_template("detail.html", row=row, region_code=region_code,
                           availability=availability, provider_modes=PROVIDER_MODES,
                           provider_url=provider_link(availability.get("link")),
                           similar=similar, recommended=recommended, user_items=user_items)


@content.post("/activity/view/<kind>/<int:ident>")
@limiter.limit("60 per minute")
def record_view(kind, ident):
    item_ref(kind, ident)
    if not current_user.is_authenticated:
        abort(401)
    if not catalog().detail(kind, ident):
        abort(404)
    from app.routes.library import add_activity

    add_activity(kind, ident, "view")
    return "", 204


@content.get("/providers")
def providers():
    if catalog().demo or not catalog().tmdb:
        return render_template("providers_unavailable.html")
    filters = browse_filters()
    page = integer(request.args.get("page"), 1, 1, 500)
    available = {}
    if not catalog().demo and catalog().tmdb:
        for kind in ([filters["kind"]] if filters["kind"] else ("movie", "tv")):
            if kind not in ("movie", "tv"):
                continue
            available.update({row["provider_id"]: row["provider_name"]
                              for row in catalog().tmdb.providers(kind, filters["region"])})
    rows, pages = catalog().browse(filters, page) if available else ([], 1)
    return render_template("catalog.html", title="Where to watch", rows=rows,
                           filters=filters, genres=GENRES, sorts=SORTS, provider_page=True,
                           providers=sorted(available.items(), key=lambda pair: pair[1].casefold()),
                           page=page, pages=pages)


@content.get("/<any(about,privacy,terms):name>")
def information(name):
    return render_template("info.html", name=name)


@content.get("/api/search")
@limiter.limit("50 per minute")
def api_search():
    filters = browse_filters()
    page = integer(request.args.get("page"), 1, 1, 500)
    if len(filters["q"]) < 2 and len(filters["keyword"]) < 2:
        return ok(dict(results=[], page=page, pages=1))
    rows, pages = catalog().browse(filters, page)
    if request.args.get("suggest") == "1":
        rows = rows[:7]
    return ok(dict(results=[dict(public_item(row), url=url_for("content.details",
                   kind=row["content_type"], ident=row["tmdb_id"])) for row in rows],
                   page=page, pages=pages))


@content.get("/api/trending")
@limiter.limit("60 per minute")
def api_trending():
    kind = request.args.get("kind", "")
    if kind and kind not in TYPES:
        abort(400)
    page = integer(request.args.get("page"), 1, 1, 500)
    if not catalog().tmdb:
        return ok(dict(results=[], page=page, pages=1))
    results = [catalog().section(value, "trending", page)
               for value in ([kind] if kind else ("movie", "tv")) if value in ("movie", "tv")]
    return ok(dict(results=[public_item(row) for rows, _ in results for row in rows],
                   page=page, pages=max(pages for _, pages in results)))


@content.get("/api/genres")
@limiter.limit("60 per minute")
def api_genres():
    data = ({kind: catalog().tmdb.genre_map(kind) for kind in ("movie", "tv")}
            if catalog().tmdb else {})
    return ok(dict(genres=GENRES, ids=data))


@content.get("/api/similar/<kind>/<int:ident>")
@limiter.limit("60 per minute")
def api_similar(kind, ident):
    item_ref(kind, ident)
    row = catalog().detail(kind, ident)
    if not row:
        abort(404)
    key = content_key(row)
    return ok([public_item(item) for item in ranker().rank(similar_to=key, extra={key: row}, limit=12)])
