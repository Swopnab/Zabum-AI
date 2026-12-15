"""
Zabum AI - Personal AI Assistant Backend
Local-first, privacy-focused conversational AI with persistent memory and RAG knowledge retrieval.
"""

import os
from pathlib import Path
from flask import Flask, jsonify, send_from_directory, request

from config import UPLOAD_FOLDER, THUMBNAIL_FOLDER, MAX_CONTENT_LENGTH, DB_PATH
from models.database import init_db
from routes.chat import chat_bp
from routes.conversations import conversations_bp
from routes.memory import memory_bp
from routes.documents import documents_bp
from routes.status import status_bp

# Define frontend path
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

def create_app(test_config=None):
    """Application factory for Zabum AI Flask backend"""
    app = Flask(__name__, static_folder=str(FRONTEND_DIR), static_url_path="")

    @app.before_request
    def local_boundary():
        if request.host.split(':')[0] not in ('localhost', '127.0.0.1'):
            return jsonify({'error': 'This workspace is localhost-only'}), 403
        origin = request.headers.get("Origin")
        fetch_site = request.headers.get("Sec-Fetch-Site")
        if request.path.startswith("/api/") and (
            (origin and origin != request.host_url.rstrip("/"))
            or (fetch_site and fetch_site not in ("same-origin", "none"))
        ):
            return jsonify({"error": "Cross-origin access is disabled"}), 403
        if request.path.startswith("/api/") and request.method in ("POST", "PUT", "PATCH"):
            if request.endpoint == "documents.upload_document":
                if request.headers.get("X-Zabum-Upload") != "1":
                    return jsonify({"error": "Upload must come from the local workspace"}), 403
            elif not request.is_json or not isinstance(request.get_json(silent=True), dict):
                return jsonify({"error": "Send a valid JSON object"}), 400

    @app.after_request
    def privacy_headers(response):
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; base-uri 'none'; "
            "form-action 'self'; frame-ancestors 'none'; object-src 'none'"
        )
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        if not request.path.startswith("/showcase/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    # Configuration
    app.config["UPLOAD_FOLDER"] = str(UPLOAD_FOLDER)
    app.config["THUMBNAIL_FOLDER"] = str(THUMBNAIL_FOLDER)
    app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH

    # Initialize Database Schema
    app.config["DB_PATH"] = str(DB_PATH)
    if test_config:
        app.config.update(test_config)
    Path(app.config["UPLOAD_FOLDER"]).mkdir(mode=0o700, parents=True, exist_ok=True)
    with app.app_context():
        init_db()

    # Register Blueprints
    app.register_blueprint(status_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(conversations_bp)
    app.register_blueprint(memory_bp)
    app.register_blueprint(documents_bp)

    # Serve Frontend Single Page App
    @app.route("/app")
    @app.route("/chat")
    def serve_frontend():
        return send_from_directory(str(FRONTEND_DIR), "index.html")

    @app.route('/showcase/')
    def showcase():
        return send_from_directory(FRONTEND_DIR.parent / 'showcase', 'index.html')

    @app.route('/showcase/<path:filename>')
    def showcase_file(filename):
        return send_from_directory(FRONTEND_DIR.parent / 'showcase', filename)

    # Global Error Handlers
    @app.errorhandler(404)
    def not_found_error(e):
        return jsonify({"error": "Endpoint or resource not found", "status_code": 404}), 404

    @app.errorhandler(413)
    def file_too_large_error(e):
        return jsonify({"error": "File size exceeds the 32MB maximum limit", "status_code": 413}), 413

    @app.errorhandler(500)
    def internal_error(e):
        return jsonify({"error": "Internal server error occurred", "status_code": 500}), 500

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5001))
    print("=" * 60)
    print("🧠 Zabum AI - Personal AI Assistant Backend")
    print(f"🚀 Server running on http://localhost:{port}")
    print(f"🌐 Chat App available at http://localhost:{port}/app")
    print("=" * 60)
    app.run(debug=False, host="127.0.0.1", port=port)
