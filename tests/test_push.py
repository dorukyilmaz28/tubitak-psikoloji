"""Gerçek Web Push şifrelemesi ve VAPID imzası: sahte bir push servisine gönderip çözerek doğrular."""

import base64
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from server import push
from tests.test_api import BROWSER_AUTH, BROWSER_KEY, BROWSER_KEYS


def b64d(value):
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


class FakePushService(BaseHTTPRequestHandler):
    received = []
    status = 201

    def do_POST(self):  # noqa: N802
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        FakePushService.received.append((dict(self.headers), body))
        self.send_response(FakePushService.status)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *args):
        pass


class WebPushTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ec

        cls.vapid = ec.generate_private_key(ec.SECP256R1())
        cls.vapid_public = cls.vapid.public_key().public_bytes(
            serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
        cls.saved = (push.VAPID_PUBLIC_KEY, push.VAPID_PRIVATE_KEY, push._vapid)
        push.VAPID_PRIVATE_KEY = base64.urlsafe_b64encode(
            cls.vapid.private_numbers().private_value.to_bytes(32, "big")).rstrip(b"=").decode()
        push.VAPID_PUBLIC_KEY = base64.urlsafe_b64encode(cls.vapid_public).rstrip(b"=").decode()
        push._vapid = None
        cls.server = HTTPServer(("127.0.0.1", 0), FakePushService)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.endpoint = f"http://127.0.0.1:{cls.server.server_address[1]}/push/abc"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        push.VAPID_PUBLIC_KEY, push.VAPID_PRIVATE_KEY, push._vapid = cls.saved

    def setUp(self):
        FakePushService.received.clear()
        FakePushService.status = 201

    def sub(self):
        return {"endpoint": self.endpoint, **BROWSER_KEYS}

    def test_encrypted_payload_and_vapid_header(self):
        import http_ece

        payload = {"title": "Bugün nasıl geçti?", "body": "Günlük check-in'in seni bekliyor.", "url": "/checkin",
                   "tag": "aksam"}
        self.assertEqual(push._send_one(self.sub(), payload), "ok")
        headers, body = FakePushService.received[-1]
        headers = {k.lower(): v for k, v in headers.items()}
        self.assertEqual(headers["content-encoding"], "aes128gcm")
        self.assertIn("ttl", headers)
        # VAPID: "vapid t=<jwt>, k=<sunucu açık anahtarı>"
        auth = headers["authorization"]
        self.assertTrue(auth.startswith("vapid t="))
        k = auth.split("k=")[1].strip()
        self.assertEqual(b64d(k), self.vapid_public)
        jwt = auth.split("t=")[1].split(",")[0]
        claims = json.loads(b64d(jwt.split(".")[1]))
        self.assertEqual(claims["aud"], "http://127.0.0.1:%d" % self.server.server_address[1])
        self.assertTrue(claims["sub"].startswith(("mailto:", "https://")))
        # Tarayıcı tarafında olduğu gibi çöz
        plain = http_ece.decrypt(body, private_key=BROWSER_KEY, auth_secret=BROWSER_AUTH, version="aes128gcm")
        self.assertEqual(json.loads(plain.decode("utf-8")), payload)

    def test_gone_subscription(self):
        FakePushService.status = 410
        self.assertEqual(push._send_one(self.sub(), {"title": "x"}), "gone")
        FakePushService.status = 500
        self.assertEqual(push._send_one(self.sub(), {"title": "x"}), "error")

    def test_bad_keys_marked_gone(self):
        bad = {"endpoint": self.endpoint, "p256dh": "B" * 87, "auth": "a" * 22}
        self.assertEqual(push._send_one(bad, {"title": "x"}), "gone")
        self.assertFalse(push.keys_valid("B" * 87, "a" * 22))
        self.assertTrue(push.keys_valid(BROWSER_KEYS["p256dh"], BROWSER_KEYS["auth"]))

    def test_endpoint_allowlist(self):
        ok = ["https://fcm.googleapis.com/fcm/send/x", "https://web.push.apple.com/abc",
              "https://updates.push.services.mozilla.com/wpush/v2/x", "https://wns2-par02p.notify.windows.com/w/?t=1"]
        bad = ["http://fcm.googleapis.com/x", "https://evil.com/fcm.googleapis.com", "https://fcm.googleapis.com.evil.com/x",
               "https://127.0.0.1/x", "javascript:alert(1)", ""]
        for u in ok:
            self.assertTrue(push.endpoint_allowed(u), u)
        for u in bad:
            self.assertFalse(push.endpoint_allowed(u), u)


if __name__ == "__main__":
    unittest.main()
