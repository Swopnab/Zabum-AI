"""A guest chat service with no imports from the private workspace or its database."""

import os
import time
from collections import deque
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit

import requests
from flask import Flask, jsonify, request, send_from_directory

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"


def create_public_app():
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 48 * 1024
    origin = os.getenv("ZABUM_PUBLIC_ORIGIN", "http://127.0.0.1:5002").rstrip("/")
    expected_host = urlsplit(origin).netloc
    model = os.getenv("OLLAMA_MODEL", "llama3.2")
    ollama_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    request_times = deque()
    inference = Lock()

    @app.before_request
    def check_origin():
        if request.host != expected_host:
            return jsonify(error="Unknown host."), 403
        if request.method == "POST" and request.headers.get("Origin") != origin:
            return jsonify(error="Open Zabum directly to send a message."), 403

    @app.after_request
    def protect_response(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self'; style-src 'self'; "
            "connect-src 'self'; img-src data:; base-uri 'none'; "
            "form-action 'self'; frame-ancestors 'none'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.get("/")
    @app.get("/app")
    def index():
        return send_from_directory(FRONTEND, "guest.html")

    @app.get("/styles.css")
    def styles():
        return send_from_directory(FRONTEND, "styles.css")

    @app.get("/guest.js")
    def script():
        return send_from_directory(FRONTEND, "guest.js")

    @app.post("/api/chat")
    def chat():
        data = request.get_json(silent=True)
        messages = data.get("messages") if isinstance(data, dict) else None
        if not isinstance(messages, list) or not 1 <= len(messages) <= 9 or len(messages) % 2 == 0:
            return jsonify(error="Send one message and up to four previous exchanges."), 400
        history = []
        for index, message in enumerate(messages):
            role = "assistant" if index % 2 else "user"
            content = message.get("content") if isinstance(message, dict) else None
            if (not isinstance(content, str) or not content.strip()
                    or len(content) > 3000 or message.get("role") != role):
                return jsonify(error="Messages must contain 1–3000 characters."), 400
            history.append({"role": role, "content": content})
        # Run as a single process so both limits cover every request.
        if not inference.acquire(blocking=False):
            return jsonify(error="Zabum is answering another request. Try again shortly."), 429
        try:
            now = time.monotonic()
            while request_times and now - request_times[0] >= 60:
                request_times.popleft()
            if len(request_times) >= 10:
                return jsonify(error="Zabum is busy. Try again in a minute."), 429
            request_times.append(now)
            result = requests.post(
                f"{ollama_url}/api/chat",
                json={
                    "model": model,
                    "messages": [{"role": "system", "content": "You are Zabum AI. Give clear, concise answers."}, *history],
                    "stream": False,
                    "options": {"num_predict": 600, "num_ctx": 4096},
                },
                timeout=(3, 75),
            )
            result.raise_for_status()
            reply = result.json()["message"]["content"]
            if not isinstance(reply, str) or not reply.strip():
                raise ValueError("Empty model reply")
            return jsonify(reply=reply)
        except (requests.RequestException, ValueError, KeyError, TypeError):
            return jsonify(error="The model is unavailable. Try again shortly."), 503
        finally:
            inference.release()

    @app.errorhandler(413)
    def request_too_large(_error):
        return jsonify(error="This conversation is too large to send."), 413

    return app


app = create_public_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5002, debug=False)
