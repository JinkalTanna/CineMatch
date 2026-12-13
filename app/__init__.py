"""CineMatch application factory."""
from flask import Flask, abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user
from pymongo.errors import PyMongoError
from werkzeug.exceptions import HTTPException

from app.extensions import csrf, limiter, login
from app.ml.engine import Engine
from app.services.catalog import Catalog
from app.services.repository import Repository
from app.services.tmdb import UpstreamError
from app.services.validation import LANGUAGES
from config import configure


def create_app(overrides=None):
    app = Flask(__name__)
    configure(app, overrides)
    try:
        repo = Repository.connect(app.config)
        repo.indexes()
    except PyMongoError:
        raise RuntimeError("MongoDB unavailable. Check MONGO_URI, database permissions and connectivity.") from None
    catalog = Catalog(app.config, repo)
    app.extensions.update(repo=repo, catalog=catalog, ranker=Engine(catalog, app.config))

    csrf.init_app(app)
    login.init_app(app)
    limiter.init_app(app)

    from app.routes.auth import auth
    from app.routes.content import content
    from app.routes.library import library
    from app.routes.personal import personal

    for blueprint in (auth, content, library, personal):
        app.register_blueprint(blueprint)

    @app.context_processor
    def common():
        return dict(demo=app.config["DEMO_MODE"], tmdb_available=bool(catalog.tmdb), image_url=catalog.image,
                    languages=LANGUAGES, default_region=app.config["DEFAULT_REGION"])

    @app.after_request
    def security(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; "
            "style-src 'self' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "img-src 'self' https://image.tmdb.org https://covers.openlibrary.org https://i.ytimg.com data:; "
            "object-src 'none'; frame-ancestors 'none'; form-action 'self'; base-uri 'self'"
        )
        if app.config["APP_ENV"] == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"
        return response

    @login.unauthorized_handler
    def unauthorized():
        if request.path.startswith("/api/"):
            abort(401, description="Sign in to continue.")
        flash("Sign in to continue.", "info")
        return redirect(url_for("auth.login_page", next=request.full_path.rstrip("?")))

    @app.errorhandler(HTTPException)
    def http_error(error):
        code = error.code
        message = error.description if code < 500 else "Something went wrong. Please try again."
        if request.path.startswith("/api/"):
            response = jsonify(success=False, message=message)
            response.status_code = code
        else:
            response = app.make_response((render_template("error.html", code=code, message=message), code))
        for header in ("Allow", "Retry-After", "WWW-Authenticate"):
            if header in error.get_response().headers:
                response.headers[header] = error.get_response().headers[header]
        return response

    @app.errorhandler(UpstreamError)
    def upstream(error):
        return http_error(HTTPExceptionAdapter(error.status, str(error)))

    @app.errorhandler(PyMongoError)
    def database_error(_error):
        app.logger.warning("Database operation failed.")
        return http_error(HTTPExceptionAdapter(503, "Storage is temporarily unavailable."))

    @app.get("/health")
    def health():
        repo.db.client.admin.command("ping")
        return {"status": "ok", "mode": "demo" if app.config["DEMO_MODE"] else "live"}

    return app


class HTTPExceptionAdapter(HTTPException):
    def __init__(self, code, description):
        self.code = code
        super().__init__(description)
