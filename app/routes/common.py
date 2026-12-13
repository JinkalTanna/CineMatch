"""Request context and response helpers."""
from flask import current_app, jsonify, session
from flask_login import current_user


def repo():
    return current_app.extensions["repo"]


def catalog():
    return current_app.extensions["catalog"]


def ranker():
    return current_app.extensions["ranker"].get()


def preferences():
    return (repo().preferences(current_user.uid, active_profile_id())
            if current_user.is_authenticated and active_profile_id() else {})


def active_profile():
    if not current_user.is_authenticated:
        return None
    profile = repo().profile(current_user.uid, session.get("profile_id"))
    return profile


def active_profile_id():
    profile = active_profile()
    return profile["_id"] if profile else None


def ok(data=None, message="OK", status=200):
    return jsonify(success=True, message=message, data=data if data is not None else {}), status


def public_item(row):
    exclude = {"availability", "full", "_id"}
    return {k: v for k, v in row.items() if k not in exclude}
