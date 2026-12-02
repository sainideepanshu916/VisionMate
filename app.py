"""
app.py - The VisionMate web server (Flask).

Start it with:   python start.py        (recommended - checks everything first)
           or:   python app.py          (hands over to start.py)

Web pages / API:
    GET  /                 the app (static/index.html)
    POST /api/analyze      photo + mode  ->  JSON result with the sentence to speak
    GET  /api/health       is the server working?
    GET  /api/info         addresses phones can use
    GET  /api/qr.svg       QR code for the phone address
"""

import logging

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException, RequestEntityTooLarge

from visionmate import __version__, assistant, config, network
from visionmate.imaging import ImageError
from visionmate.models import ModelError, check_model_files

log = logging.getLogger("visionmate")

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(self), microphone=(), geolocation=()",
    # Only our own files may run - no outside scripts, fonts or trackers.
    "Content-Security-Policy": ("default-src 'self'; img-src 'self' blob: data:; media-src 'self' blob:; "
                                "style-src 'self'; script-src 'self'; connect-src 'self'; "
                                "object-src 'none'; base-uri 'self'; form-action 'self'; "
                                "frame-ancestors 'none'"),
}


def create_app(lan_urls=None):
    """Build the Flask app. start.py passes the phone addresses in lan_urls."""
    app = Flask(__name__, static_folder=str(config.STATIC_DIR), static_url_path="/static")
    # A little extra room for the form fields around the photo
    app.config["MAX_CONTENT_LENGTH"] = (config.MAX_UPLOAD_MB + 1) * 1024 * 1024
    app.config["LAN_URLS"] = list(lan_urls or [])

    @app.after_request
    def add_headers(response):
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        if request.path.startswith("/api/") or request.path == "/":
            response.headers["Cache-Control"] = "no-store"
        return response

    # ------------------------------------------------------------------ pages
    @app.get("/")
    def index():
        return send_from_directory(config.STATIC_DIR, "index.html")

    @app.get("/manifest.webmanifest")
    def manifest():
        return send_from_directory(config.STATIC_DIR, "manifest.webmanifest",
                                   mimetype="application/manifest+json")

    # -------------------------------------------------------------------- API
    @app.get("/api/health")
    def health():
        problems = check_model_files(verify_checksums=False)
        return jsonify(status="ok" if not problems else "problem", version=__version__,
                       problems=problems), (200 if not problems else 503)

    @app.get("/api/info")
    def info():
        return jsonify(version=__version__, lan_urls=app.config["LAN_URLS"],
                       safety_note=assistant.SAFETY_NOTE)

    @app.get("/api/qr.svg")
    def qr():
        urls = app.config["LAN_URLS"]
        if not urls:
            return jsonify(error="Phone access is not switched on (start with: python start.py)."), 404
        return app.response_class(network.qr_svg(urls[0]), mimetype="image/svg+xml")

    @app.post("/api/analyze")
    def analyze():
        upload = request.files.get("image")
        if upload is None:
            return jsonify(error="No photo was received. Please take the photo again."), 400
        data = upload.read()
        try:
            result = assistant.analyze(data, request.form.get("mode", "describe"))
        except (ImageError, ValueError) as error:
            return jsonify(error=str(error)), 400
        except ModelError as error:
            log.error("Model problem: %s", error)
            return jsonify(error=f"VisionMate is not set up correctly: {error}"), 503
        return jsonify(result)

    # --------------------------------------------------------------- errors
    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_error):
        return jsonify(error=f"The photo is too large (max {config.MAX_UPLOAD_MB} MB)."), 413

    @app.errorhandler(HTTPException)
    def http_error(error):
        if request.path.startswith("/api/"):
            return jsonify(error=error.description or error.name), error.code
        return error

    @app.errorhandler(Exception)
    def unexpected(error):
        log.exception("Unexpected error while handling %s", request.path)
        return jsonify(error="Sorry, something went wrong while analysing the photo. Please try again."), 500

    return app


# Used by servers such as "waitress-serve app:app" (cloud hosting)
app = create_app()


if __name__ == "__main__":
    # "python app.py" (e.g. PyCharm's Run button) -> use the launcher, which checks everything
    import sys

    import start
    sys.exit(start.main())
