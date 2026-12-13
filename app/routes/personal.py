"""Onboarding, recommendation pages and account management."""
from bson import ObjectId
from flask import (Blueprint, abort, current_app, flash, jsonify, redirect,
                   render_template, request, session, url_for)
from flask_login import current_user, login_required, logout_user
from werkzeug.security import check_password_hash

from app.extensions import limiter
from app.ml.engine import MOODS
from app.routes.common import active_profile, active_profile_id, catalog, ok, preferences, public_item, ranker, repo
from app.routes.content import browse_filters
from app.routes.library import library_rows
from app.services.catalog import content_key, paginate
from app.services.repository import PERSONAL, now
from app.services.validation import GENRES, ITEM_PATTERN, LANGUAGES, TYPES, item_ref, payload, region

personal = Blueprint("personal", __name__)
PREF_FIELDS = {"favourite_genres": (GENRES, len(GENRES)), "preferred_languages": (tuple(LANGUAGES), 12),
               "preferred_content_types": (TYPES, len(TYPES)), "preferred_moods": (tuple(MOODS), 9),
               "selected_favourites": (None, 12)}


def require_profile():
    if not active_profile():
        return redirect(url_for("personal.choose_profile"))
    return None


@personal.get("/profiles")
@login_required
def choose_profile():
    return render_template("profiles.html", profiles=repo().profiles(current_user.uid))


@personal.post("/profiles/<ident>/select")
@login_required
def select_profile(ident):
    profile = repo().profile(current_user.uid, ident)
    if not profile:
        abort(404)
    session["profile_id"] = str(profile["_id"])
    return redirect(url_for("personal.dashboard"))


@personal.post("/profiles")
@login_required
def create_profile():
    name = " ".join(request.form.get("name", "").split())
    if not 1 <= len(name) <= 40:
        abort(400, description="Enter a profile name between 1 and 40 characters.")
    if len(repo().profiles(current_user.uid)) >= 8:
        abort(400, description="An account can have up to eight profiles.")
    try:
        profile = repo().db.profiles.insert_one({"user_id": current_user.uid, "name": name,
                                                  "is_default": False, "created_at": now(), "updated_at": now()})
    except Exception:
        abort(409, description="Choose a different profile name.")
    session["profile_id"] = str(profile.inserted_id)
    return redirect(url_for("personal.dashboard"))


@personal.post("/profiles/<ident>/rename")
@login_required
def rename_profile(ident):
    name = " ".join(request.form.get("name", "").split())
    if not 1 <= len(name) <= 40 or not repo().profile(current_user.uid, ident):
        abort(400, description="Enter a valid profile name.")
    repo().db.profiles.update_one({"_id": ObjectId(ident), "user_id": current_user.uid},
                                  {"$set": {"name": name, "updated_at": now()}})
    return redirect(url_for("personal.choose_profile"))


@personal.post("/profiles/<ident>/delete")
@login_required
def delete_profile(ident):
    profile = repo().profile(current_user.uid, ident)
    if not profile or profile.get("is_default") or len(repo().profiles(current_user.uid)) <= 1:
        abort(400, description="Keep the default profile and at least one profile.")
    for collection in PERSONAL:
        repo().db[collection].delete_many({"user_id": current_user.uid, "profile_id": profile["_id"]})
    repo().db.profiles.delete_one({"_id": profile["_id"], "user_id": current_user.uid})
    if session.get("profile_id") == ident:
        session.pop("profile_id", None)
    return redirect(url_for("personal.choose_profile"))


def validate_preferences(body, from_form=False):
    values = {}
    for field, (choices, maximum) in PREF_FIELDS.items():
        if from_form or field in body:
            items = body.getlist(field) if from_form else body[field]
            if (not isinstance(items, list) or len(items) > maximum
                    or any(not isinstance(x, str) or len(x) > 40 for x in items)):
                abort(400, description="One of your preference selections is invalid.")
            for value in items:
                if choices is not None:
                    valid = value in choices
                else:
                    match = ITEM_PATTERN.fullmatch(value)
                    valid = bool(match and catalog().detail(match[1], int(match[2])))
                if not valid:
                    abort(400, description="One of your preference selections is invalid.")
            values[field] = list(dict.fromkeys(items))
    if "preferred_region" in body:
        values["preferred_region"] = region(body["preferred_region"])
    if "theme" in body:
        if body["theme"] not in ("dark", "light", "system"):
            abort(400, description="Choose a valid theme.")
        values["theme"] = body["theme"]
    return values


def interactions():
    profile_id = active_profile_id()
    return {name: repo().items(name, current_user.uid, 60 if name == "recent_activity" else 0,
                               profile_id=profile_id)
            for name in ("watchlist", "favourites", "ratings", "watch_history", "feedback", "recent_activity")}


@personal.post("/api/feedback/<kind>/<int:ident>")
@login_required
def feedback(kind, ident):
    if (redirect_to := require_profile()):
        return redirect_to
    item_ref(kind, ident)
    sentiment = payload().get("sentiment")
    if sentiment not in ("more", "less") or not catalog().detail(kind, ident):
        abort(400, description="Choose More like this or Less like this.")
    repo().upsert("feedback", {"user_id": current_user.uid, "profile_id": active_profile_id(),
                                "content_type": kind, "tmdb_id": ident}, {"sentiment": sentiment})
    if not request.is_json:
        flash("Recommendation feedback saved.", "success")
        return redirect(url_for("content.details", kind=kind, ident=ident))
    return ok(message="Feedback saved.")


def recommend(*, mood="", filters=None):
    model = ranker()
    prefs = preferences()
    history = interactions() if current_user.is_authenticated else {}
    if filters and filters.get("kind") and not mood:
        prefs["preferred_content_types"] = [filters["kind"]]
    positive, negative = model.signals(prefs, history)
    extra = catalog().related_metadata(sorted((set(positive) | set(negative)) - model.index.keys()))
    if filters and filters.get("provider"):
        # Availability discovery comes from TMDB, then intersect with the fitted catalog.
        provider_rows, _ = catalog().browse(dict(filters, sort="popularity"), 1)
        allowed = {content_key(row) for row in provider_rows}
    else:
        allowed = ({content_key(row) for row in catalog().local_browse(model.rows, filters)}
                   if filters else None)
    results = model.rank(prefs, history, extra=extra, mood=mood, allowed=allowed,
                         limit=current_app.config["RECOMMENDATION_LIMIT"],
                         diversity=not filters or filters["sort"] in ("match", "relevance"))
    if filters and filters["sort"] not in ("match", "relevance"):
        from app.services.catalog import sort_rows

        sort_rows(results, filters["sort"])
    return results


@personal.route("/onboarding", methods=["GET", "POST"])
@login_required
@limiter.limit("16 per minute", methods=["POST"])
def onboarding():
    if (redirect_to := require_profile()):
        return redirect_to
    if request.method == "POST":
        fields = {} if request.form.get("skip") == "yes" else validate_preferences(request.form, True)
        repo().update_preferences(current_user.uid, dict(fields, onboarding_completed=True), active_profile_id())
        flash("Your discovery preferences are ready.", "success")
        return redirect(url_for("personal.dashboard"))
    prefs = preferences()
    selected = catalog().related_metadata(prefs.get("selected_favourites", []))
    return render_template("onboarding.html", prefs=prefs, selected=selected,
                           genres=GENRES, moods=MOODS)


@personal.route("/api/preferences", methods=["GET", "PATCH"])
@login_required
@limiter.limit("40 per minute")
def api_preferences():
    if (redirect_to := require_profile()):
        return redirect_to
    if request.method == "PATCH":
        repo().update_preferences(current_user.uid, validate_preferences(payload()), active_profile_id())
    values = preferences()
    values.pop("created_at", None)
    return ok(values)


@personal.get("/dashboard")
@login_required
def dashboard():
    if (redirect_to := require_profile()):
        return redirect_to
    matches = recommend()
    selected = preferences().get("favourite_genres", [])
    activity = repo().items("recent_activity", current_user.uid, 30, active_profile_id())
    views = [content_key(row) for row in activity if row.get("activity_type") == "view"][:6]
    recent = catalog().related_metadata(views)
    movie_trending, _ = catalog().section("movie", "trending")
    movie_popular, _ = catalog().section("movie", "popular")
    shows, _ = catalog().section("tv", "popular")
    top, _ = catalog().section("movie", "top_rated")
    sections = [
        ("Because you liked", [r for r in matches if "Shares themes" in r["explanation"]][:6]),
        ("From your favourite genres", [r for r in matches if set(r.get("genres", [])) & set(selected)][:6]),
        ("Trending now", movie_trending[:6]), ("Popular movies", movie_popular[:6]),
        ("Popular TV shows", shows[:6]), ("Top rated", top[:6]),
        ("Your watchlist", library_rows("watchlist", 6)),
        ("Recently viewed", [recent[k] for k in views if k in recent]),
    ]
    return render_template("dashboard.html", matches=matches[:6], sections=sections, moods=MOODS)


@personal.get("/recommendations")
@login_required
def recommendations():
    if (redirect_to := require_profile()):
        return redirect_to
    filters = browse_filters()
    if "sort" not in request.args:
        filters["sort"] = "match"
    from app.services.catalog import SORTS

    page = request.args.get("page", 1, type=int)
    page = max(1, min(page, 500))
    rows, pages = paginate(recommend(filters=filters), page)
    return render_template("catalog.html", title="For you", rows=rows, filters=filters,
                           genres=GENRES, sorts={"match": "Best match", **SORTS},
                           page=page, pages=pages, recommendation_page=True)


@personal.get("/api/recommendations")
@login_required
@limiter.limit("45 per minute")
def api_recommendations():
    filters = browse_filters()
    if "sort" not in request.args:
        filters["sort"] = "match"
    return ok([public_item(row) for row in recommend(filters=filters)])


@personal.get("/mood")
def mood_page():
    mood = request.args.get("mood", "")
    if mood and mood not in MOODS:
        abort(400, description="Choose a mood from the list.")
    return render_template("mood.html", moods=MOODS, mood=mood, rows=recommend(mood=mood) if mood else [])


@personal.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        name = " ".join(request.form.get("full_name", "").split())
        if not name or len(name) > 80:
            abort(400, description="Enter a name between 1 and 80 characters.")
        repo().db.users.update_one({"_id": current_user.uid},
                                   {"$set": dict(full_name=name, updated_at=now())})
        flash("Profile updated.", "success")
        return redirect(url_for("personal.profile"))
    return render_template("profile.html", prefs=preferences(), settings=False)


@personal.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    if request.method == "POST":
        body = {"theme": request.form.get("theme"), "preferred_region": request.form.get("preferred_region")}
        repo().update_preferences(current_user.uid, validate_preferences(body))
        flash("Settings saved.", "success")
        response = redirect(url_for("personal.settings"))
        response.set_cookie("cm_theme", body["theme"], max_age=31536000, samesite="Lax",
                            secure=current_app.config["SESSION_COOKIE_SECURE"])
        return response
    return render_template("profile.html", prefs=preferences(), settings=True)


@personal.get("/activity/export")
@login_required
@limiter.limit("8 per minute")
def export():
    uid = current_user.uid
    data = {"account": {key: current_user.data.get(key)
                        for key in ("full_name", "email", "created_at")}}
    for name in PERSONAL:
        data[name] = [{k: v for k, v in row.items() if k != "_id"}
                      for row in repo().items(name, uid)]
    response = jsonify(data)
    response.headers["Content-Disposition"] = 'attachment; filename="cinematch-activity.json"'
    return response


@personal.post("/account/delete")
@login_required
@limiter.limit("5 per minute")
def delete_account():
    password = request.form.get("password", "")
    if (request.form.get("confirm") != "DELETE" or len(password) > 128
            or not check_password_hash(current_user.data["password_hash"], password)):
        abort(400, description="Enter your password and type DELETE to confirm.")
    if not repo().delete_account(current_user.uid, current_user.version):
        abort(409, description="Account changed. Sign in again before retrying.")
    session.clear()
    logout_user()
    session["_remember"] = "clear"
    flash("Your account was deleted.", "success")
    return redirect(url_for("auth.login_page"))


@personal.post("/search-history/clear")
@login_required
def clear_search():
    if request.form.get("confirm") != "yes":
        abort(400, description="Confirm before clearing search history.")
    repo().db.search_history.delete_many({"user_id": current_user.uid, "profile_id": active_profile_id()})
    flash("Search history cleared.", "success")
    return redirect(url_for("content.search"))


@personal.post("/search-history/<ident>/delete")
@login_required
def delete_search(ident):
    if not ObjectId.is_valid(ident):
        abort(404)
    repo().db.search_history.delete_one({"_id": ObjectId(ident), "user_id": current_user.uid,
                                         "profile_id": active_profile_id()})
    return redirect(url_for("content.search"))
