"""Account forms and revocable Flask-Login sessions."""
import re

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from flask_login import UserMixin, current_user, login_required, login_user, logout_user
from flask_wtf import FlaskForm
from werkzeug.security import check_password_hash, generate_password_hash
from wtforms import BooleanField, EmailField, PasswordField, StringField
from wtforms.validators import DataRequired, Email, EqualTo, Length

from app.extensions import limiter, login
from app.routes.common import repo
from app.services.repository import now

auth = Blueprint("auth", __name__)
DUMMY_HASH = generate_password_hash("account-lookup-timing-placeholder")


def strip(value):
    return (value or "").strip()


class Registration(FlaskForm):
    full_name = StringField("Full name", [DataRequired(), Length(max=80)], filters=[strip])
    email = EmailField("Email address", [DataRequired(), Email(), Length(max=254)], filters=[strip])
    password = PasswordField("Password", [DataRequired(), Length(min=12, max=128)])
    confirm = PasswordField("Confirm password", [DataRequired(), EqualTo("password")])


class SignIn(FlaskForm):
    email = EmailField("Email address", [DataRequired(), Email(), Length(max=254)], filters=[strip])
    password = PasswordField("Password", [DataRequired(), Length(max=128)])
    remember = BooleanField("Remember me")


class ChangePassword(FlaskForm):
    current = PasswordField("Current password", [DataRequired(), Length(max=128)])
    password = PasswordField("New password", [DataRequired(), Length(min=12, max=128)])
    confirm = PasswordField("Confirm new password", [DataRequired(), EqualTo("password")])


class User(UserMixin):
    def __init__(self, document):
        self.data = document
        self.uid = document["_id"]
        self.version = document["session_version"]
        self.full_name = document["full_name"]

    def get_id(self):
        return f"{self.uid}:{self.version}"


@login.user_loader
def load_user(identifier):
    if not re.fullmatch(r"[0-9a-f]{24}:[0-9]+", identifier):
        return None
    uid, version = identifier.split(":")
    document = repo().user(uid)
    return User(document) if document and str(document["session_version"]) == version else None


def begin_session(user, remember=False):
    session.clear()
    login_user(user, remember=remember)
    if not remember:
        session["_remember"] = "clear"
    session.permanent = True
    repo().ensure_default_profile(user.uid)


@auth.route("/register", methods=["GET", "POST"])
@limiter.limit("6 per minute", methods=["POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("personal.choose_profile"))
    form = Registration()
    if form.validate_on_submit():
        uid = repo().create_user(form.full_name.data, form.email.data.casefold(),
                                 generate_password_hash(form.password.data))
        if uid is not None:
            begin_session(User(repo().user(uid)))
            return redirect(url_for("personal.choose_profile"))
        form.email.errors.append("Unable to register with this email address.")
    return render_template("auth.html", title="Create your account", form=form, registration=True)


@auth.route("/login", methods=["GET", "POST"])
@limiter.limit("8 per minute;30 per hour", methods=["POST"])
def login_page():
    if current_user.is_authenticated:
        return redirect(url_for("personal.choose_profile"))
    form = SignIn()
    if form.validate_on_submit():
        doc = repo().db.users.find_one({"email": form.email.data.casefold(), "is_active": True})
        valid = check_password_hash(doc["password_hash"] if doc else DUMMY_HASH, form.password.data)
        if doc and valid:
            repo().db.users.update_one({"_id": doc["_id"]}, {"$set": {"last_login": now()}})
            begin_session(User(doc), form.remember.data)
            response = redirect(url_for("personal.choose_profile"))
            theme = repo().preferences(doc["_id"]).get("theme")
            if theme in ("dark", "light", "system"):
                response.set_cookie("cm_theme", theme, max_age=31536000, samesite="Lax",
                                    secure=current_app.config["SESSION_COOKIE_SECURE"])
            return response
        form.password.errors.append("Email or password is incorrect.")
    return render_template("auth.html", title="Welcome back", form=form)


@auth.post("/logout")
@login_required
def logout():
    session.clear()
    logout_user()
    session["_remember"] = "clear"
    return redirect(url_for("auth.login_page"))


@auth.route("/change-password", methods=["GET", "POST"])
@login_required
@limiter.limit("8 per minute", methods=["POST"])
def change_password():
    form = ChangePassword()
    if form.validate_on_submit():
        if check_password_hash(current_user.data["password_hash"], form.current.data):
            result = repo().db.users.update_one(
                {"_id": current_user.uid, "session_version": current_user.version},
                {"$set": {"password_hash": generate_password_hash(form.password.data),
                          "updated_at": now()}, "$inc": {"session_version": 1}},
            )
            if result.modified_count:
                session.clear()
                logout_user()
                session["_remember"] = "clear"
                flash("Password changed. Sign in with your new password.", "success")
                return redirect(url_for("auth.login_page"))
        form.current.errors.append("Unable to verify the current password.")
    return render_template("auth.html", title="Change password", form=form, changing=True)
