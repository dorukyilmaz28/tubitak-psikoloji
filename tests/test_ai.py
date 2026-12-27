"""Yapay zekâ kişiselleştirmesini sahte bir API sunucusuyla test eder (gerçek istek atılmaz)."""

import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

try:
    import anthropic  # noqa: F401
    HAS_SDK = True
except ImportError:
    HAS_SDK = False

from server import ai

GOOD = {"yap": ["Önce dinleyin.", "Tek bir öncelik seçin."], "kacin": ["Kıyaslamayın."], "cumle": "Bugün nasılsın?",
        "ogrenci": "Bugün yorucu geçmiş olabilir; kısa bir mola hak ediyorsun."}


class FakeApi(BaseHTTPRequestHandler):
    reply = GOOD
    stop_reason = "end_turn"
    status = 200
    bodies = []

    def log_message(self, *a):
        pass

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        FakeApi.bodies.append(json.loads(self.rfile.read(length)))
        if FakeApi.status != 200:
            data = json.dumps({"type": "error", "error": {"type": "invalid_request_error", "message": "x"}}).encode()
        else:
            data = json.dumps({
                "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-6",
                "content": [{"type": "text", "text": json.dumps(FakeApi.reply, ensure_ascii=False)}],
                "stop_reason": FakeApi.stop_reason, "stop_sequence": None,
                "usage": {"input_tokens": 1, "output_tokens": 1},
            }).encode()
        self.send_response(FakeApi.status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@unittest.skipUnless(HAS_SDK, "anthropic paketi kurulu değil")
class AiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = HTTPServer(("127.0.0.1", 0), FakeApi)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.env = mock.patch.dict(os.environ, {
            "ANTHROPIC_API_KEY": "test-key",
            "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{cls.srv.server_address[1]}",
        })
        cls.env.start()

    @classmethod
    def tearDownClass(cls):
        cls.env.stop()
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self):
        FakeApi.reply, FakeApi.stop_reason, FakeApi.status = GOOD, "end_turn", 200
        FakeApi.bodies = []

    def draft(self):
        return {"yap": ["a"], "kacin": ["b"], "cumle": "c"}

    def test_success_and_payload_has_no_answers(self):
        rec = ai.personalize("orta", ["sınav"], "normal", self.draft())
        self.assertEqual(rec["kaynak"], "ai")
        self.assertEqual(rec["yap"], GOOD["yap"])
        self.assertEqual(rec["ogrenci"], GOOD["ogrenci"])
        body = FakeApi.bodies[0]
        self.assertEqual(body["model"], ai.MODEL)
        self.assertEqual(body["output_config"]["format"]["type"], "json_schema")
        text = json.dumps(body, ensure_ascii=False)
        for forbidden in ("mood", "hope", "family_yesterday", "@"):
            self.assertNotIn(forbidden, text)

    def test_invalid_shape_rejected(self):
        FakeApi.reply = {"yap": ["tek"], "kacin": [], "cumle": ""}
        self.assertIsNone(ai.personalize("orta", [], "normal", self.draft()))

    def test_refusal_ignored(self):
        FakeApi.stop_reason = "refusal"
        self.assertIsNone(ai.personalize("orta", [], "normal", self.draft()))

    def test_api_error_returns_none(self):
        FakeApi.status = 400
        self.assertIsNone(ai.personalize("orta", [], "normal", self.draft()))
        self.assertEqual(len(FakeApi.bodies), 2)  # yedek modelli + düz istek denendi

    def test_disabled_without_key(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": ""}):
            self.assertFalse(ai.is_enabled())
            self.assertIsNone(ai.personalize("orta", [], "normal", self.draft()))


if __name__ == "__main__":
    unittest.main()
