import os
import unittest
from unittest.mock import patch

from public_app import create_public_app


class PublicChatTests(unittest.TestCase):
    origin = "https://ai.example.test"

    def setUp(self):
        with patch.dict(os.environ, {"ZABUM_PUBLIC_ORIGIN": self.origin}):
            self.client = create_public_app().test_client()

    def post(self, messages, origin=None):
        return self.client.post("/api/chat", base_url=self.origin,
                                headers={"Origin": origin or self.origin},
                                json={"messages": messages})

    def test_guest_routes_never_serve_private_resources(self):
        with self.client.get("/", base_url=self.origin) as response:
            self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/", base_url="https://wrong.test").status_code, 403)
        for path in ("/api/conversations", "/api/documents", "/api/memories", "/app.js", "/storage/zabum.db"):
            self.assertEqual(self.client.get(path, base_url=self.origin).status_code, 404)

    @patch("public_app.requests.post")
    def test_chat_uses_server_model_and_limits_requests(self, inference):
        inference.return_value.json.return_value = {"message": {"content": "A guest reply."}}
        message = [{"role": "user", "content": "Hi!"}]
        self.assertEqual(self.post(message, "https://foreign.test").status_code, 403)
        self.assertEqual(self.post([{"role": "system", "content": "Hi!"}]).status_code, 400)
        for _ in range(10):
            response = self.post(message)
            self.assertEqual(response.get_json()["reply"], "A guest reply.")
            self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual(self.post(message).status_code, 429)
        self.assertEqual(inference.call_count, 10)
        self.assertEqual(inference.call_args.kwargs["json"]["messages"][-1], message[0])
