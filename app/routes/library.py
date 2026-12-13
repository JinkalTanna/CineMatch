"""Owner-scoped library mutations, collections and activity."""
from collections import Counter

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import limiter
from app.routes.common import active_profile_id, catalog, ok, public_item, repo
from app.services.catalog import content_key, paginate
from app.services.repository import now
from app.services.validation import STATUSES, TYPES, integer, item_ref, payload, query_text

library = Blueprint("library", __name__)
COLLECTIONS = {"watchlist": "watchlist", "favourites": "favourites",
               "ratings": "ratings", "history": "watch_history"}
LIBRARY_NAMES = {"watchlist": "Watchlist", "favourites": "Favourites",
                 "history": "Watch & reading history", "ratings": "My ratings"}


def add_activity(kind, ident, action):
    key = repo().item_key(current_user.uid, kind, ident, active_profile_id())
    repo().touch("recent_activity", dict(key, activity_type=action), 60)


def mutate(name, kind, ident, values, delete=False, patch=False):
    item_ref(kind, ident)
    collection = COLLECTIONS[name]
    uid = current_user.uid
    profile_id = active_profile_id()
    if not profile_id:
        abort(403, description="Choose a viewer profile first.")
    key = repo().item_key(uid, kind, ident, profile_id)
    if delete:
        repo().db[collection].delete_one(key)
        return "Removed from your " + LIBRARY_NAMES[name].lower() + "."
    else:
        fields = {}
        if name == "watchlist":
            status = values.get("status", "planned")
            if not isinstance(status, str) or status not in STATUSES:
                abort(400, description="Choose a valid watch status.")
            fields["status"] = status
        if name == "ratings":
            fields["rating"] = integer(values.get("rating"), None, 1, 5)
            if fields["rating"] is None:
                abort(400, description="Choose a rating from 1 to 5.")
        existing = repo().db[collection].find_one(key)
        if patch and not existing:
            abort(404, description="This title is not on your watchlist.")
        if not existing and catalog().detail(kind, ident) is None:
            abort(404, description="That title could not be found.")
        if name == "history":
            fields["watched_at"] = existing.get("watched_at", now()) if existing else now()
        if name == "watchlist" and not patch and existing and "status" not in values:
            return "Already on your watchlist."
        if patch:
            updated = repo().db[collection].update_one(key, {"$set": dict(fields, updated_at=now())})
            if not updated.matched_count:
                abort(404, description="This title is not on your watchlist.")
        else:
            repo().upsert(collection, key, fields)
        add_activity(kind, ident, name)
        label = "ratings" if name == "ratings" else LIBRARY_NAMES[name].lower()
        return "Saved to your " + label + "."


@library.route("/api/<any(watchlist,favourites,ratings,history):name>", methods=["GET", "POST"])
@login_required
@limiter.limit("90 per minute")
def api_collection(name):
    if request.method == "GET":
        rows = repo().items(COLLECTIONS[name], current_user.uid, profile_id=active_profile_id())
        page = integer(request.args.get("page"), 1, 1, 500)
        entries, pages = paginate(rows, page, size=30)
        return ok(dict(results=[{k: v for k, v in row.items() if k != "_id"} for row in entries],
                       page=page, pages=pages))
    body = payload()
    kind, ident = item_ref(body.get("content_type"), integer(body.get("tmdb_id"), None, 1, 10**10 - 1))
    return ok(message=mutate(name, kind, ident, body))


@library.route("/api/<any(watchlist,favourites,ratings,history):name>/<kind>/<int:ident>",
               methods=["PATCH", "DELETE"])
@login_required
@limiter.limit("90 per minute")
def api_item(name, kind, ident):
    if request.method == "PATCH" and name != "watchlist":
        abort(405)
    return ok(message=mutate(name, kind, ident, payload() if request.method == "PATCH" else {},
                             delete=request.method == "DELETE", patch=request.method == "PATCH"))


@library.post("/library/<any(watchlist,favourites,ratings,history):name>/<kind>/<int:ident>")
@login_required
@limiter.limit("90 per minute")
def item_form(name, kind, ident):
    action = request.form.get("action", "save")
    message = mutate(name, kind, ident, request.form, delete=action == "remove",
                     patch=action == "update")
    flash(message, "success")
    if request.form.get("return_to") == "collection":
        return redirect(url_for("library.collection", name=name))
    return redirect(url_for("content.details", kind=kind, ident=ident))


def library_rows(name, limit=0):
    entries = repo().items(COLLECTIONS[name], current_user.uid, limit, active_profile_id())
    metadata = catalog().related_metadata([content_key(row) for row in entries])
    return [dict(metadata.get(content_key(row), {
        "title": "Unavailable title", "genres": [], "vote_average": 0, "release_date": "",
        "content_type": row["content_type"], "tmdb_id": row["tmdb_id"],
    }), entry=row) for row in entries]


@library.get("/<any(watchlist,favourites,history,ratings):name>")
@login_required
def collection(name):
    rows = library_rows(name)
    kind = request.args.get("kind", "")
    q = query_text(request.args.get("q", ""))
    status = request.args.get("status", "")
    rows = [row for row in rows if (kind not in TYPES or row["content_type"] == kind)
            and q.casefold() in row["title"].casefold()
            and (status not in STATUSES or row["entry"].get("status") == status)]
    sort = request.args.get("sort", "recent")
    if sort == "title":
        rows.sort(key=lambda row: row["title"].casefold())
    if sort == "rating":
        rows.sort(key=lambda row: row.get("vote_average", 0), reverse=True)
    page = integer(request.args.get("page"), 1, 1, 500)
    rows, pages = paginate(rows, page)
    return render_template("catalog.html", title=LIBRARY_NAMES[name], rows=rows, collection=name,
                           statuses=STATUSES, page=page, pages=pages)


@library.post("/history/clear")
@login_required
def clear_history():
    if request.form.get("confirm") != "yes":
        abort(400, description="Confirm before clearing watch history.")
    profile_id = active_profile_id()
    repo().db.watch_history.delete_many({"user_id": current_user.uid, "profile_id": profile_id})
    repo().db.recent_activity.delete_many({"user_id": current_user.uid, "profile_id": profile_id,
                                           "activity_type": "history"})
    flash("Watch history cleared.", "success")
    return redirect(url_for("library.collection", name="history"))


def stats():
    uid = current_user.uid
    profile_id = active_profile_id()
    history = repo().items("watch_history", uid, profile_id=profile_id)
    history_counts = Counter(row["content_type"] for row in history)
    genres = Counter(genre for row in library_rows("history") for genre in row.get("genres", []))
    distribution = Counter(row["rating"] for row in repo().items("ratings", uid, profile_id=profile_id))
    counts = {key: repo().db[value].count_documents({"user_id": uid, "profile_id": profile_id})
              for key, value in COLLECTIONS.items() if key != "history"}
    entries = repo().items("recent_activity", uid, 10, profile_id)
    titles = catalog().related_metadata(list({content_key(row) for row in entries}))
    recent = [dict(title=titles.get(content_key(row), {}).get("title", "Title unavailable"),
                   when=row["updated_at"], action=row["activity_type"]) for row in entries]
    return dict(movies=history_counts["movie"], shows=history_counts["tv"], **counts,
                genres=genres.most_common(7), distribution={n: distribution[n] for n in range(1, 6)},
                recent=recent)


@library.get("/activity")
@login_required
def activity():
    return render_template("activity.html", stats=stats())


@library.get("/api/activity/stats")
@login_required
@limiter.limit("60 per minute")
def api_activity():
    return ok(stats())
