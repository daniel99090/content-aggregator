"""Application factory. Importing this package starts no server or scheduler."""


def create_app(config=None):
    import logging
    import os
    from pathlib import Path

    from flask import Flask, jsonify, request
    from sqlalchemy.exc import IntegrityError
    from werkzeug.exceptions import HTTPException

    from .database import database_url, initialize_engine
    from .errors import AppError
    from .routes import api, pages

    instance = str(Path(os.getenv("INSTANCE_PATH", "instance")).resolve())
    app = Flask(__name__, instance_path=instance)
    app.config.update(DATABASE_URL=database_url(instance), MAX_CONTENT_LENGTH=16384,
                      POLL_INTERVAL_SECONDS=max(60, int(os.getenv("POLL_INTERVAL_SECONDS", "900"))),
                      TRUSTED_HOSTS=["localhost", "127.0.0.1", "[::1]"],
                      SEED_DEMO=os.getenv("SEED_DEMO", "true").lower() == "true")
    if config:
        app.config.update(config)
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    initialize_engine(app)
    app.register_blueprint(api, url_prefix="/api")
    app.register_blueprint(pages)

    @app.before_request
    def check_write_origin():
        if request.method in {"POST", "PATCH", "PUT", "DELETE"}:
            origin = request.headers.get("Origin")
            if origin and origin != request.host_url.rstrip("/"):
                return jsonify(code="origin_rejected", detail="Cross-origin writes are not allowed."), 403
            if not request.is_json:
                return jsonify(code="json_required", detail="Send Content-Type: application/json."), 415

    @app.after_request
    def response_headers(response):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(AppError)
    def expected_error(error):
        return jsonify(code=error.code, detail=str(error)), error.status

    @app.errorhandler(IntegrityError)
    def constraint_error(_error):
        return jsonify(code="duplicate_or_constraint", detail="A duplicate value or database constraint rejected the change."), 409

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(code=error.name.lower().replace(" ", "_"), detail=error.description), error.code

    @app.errorhandler(Exception)
    def unexpected_error(error):
        logging.getLogger(__name__).exception("Unhandled request failure", exc_info=error)
        return jsonify(code="internal_error", detail="Unexpected server error. Check local application logs."), 500

    return app
