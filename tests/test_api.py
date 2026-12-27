"""Gerçek sunucuyu geçici bir veritabanıyla başlatıp uçtan uca API akışını test eder."""

import json
import os
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

from datetime import datetime

# GÜVENLİK: Testler tabloları siler. Gerçek veritabanına (DATABASE_URL) asla dokunmasınlar diye
# yalnızca açıkça verilen DENGE_TEST_DATABASE_URL kullanılır; o da yoksa geçici SQLite dosyası.
for _name in ("DATABASE_URL", "POSTGRES_URL"):
    os.environ.pop(_name, None)
if os.environ.get("DENGE_TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["DENGE_TEST_DATABASE_URL"]

from server import app as appmod  # noqa: E402
from server import db, push  # noqa: E402

def make_browser_keys():
    """Tarayıcının push aboneliğinde ürettiği gibi gerçek bir P-256 anahtarı + 16 baytlık auth sırrı."""
    import base64

    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    key = ec.generate_private_key(ec.SECP256R1())
    point = key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    auth = os.urandom(16)
    enc = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()  # noqa: E731
    return key, {"p256dh": enc(point), "auth": enc(auth)}, auth


BROWSER_KEY, BROWSER_KEYS, BROWSER_AUTH = make_browser_keys()

TABLES = ["rate_hits", "push_log", "push_subs", "reminders", "feedback", "recommendations", "checkins",
          "pairs", "sessions", "users"]


def reset_postgres(url):
    """PostgreSQL ile test ediliyorsa (DATABASE_URL) tabloları sıfırla."""
    import pg8000.dbapi

    conn = pg8000.dbapi.connect(**db.parse_pg_url(url))
    try:
        cur = conn.cursor()
        for t in TABLES:
            cur.execute(f"DROP TABLE IF EXISTS {t} CASCADE")
        conn.commit()
    finally:
        conn.close()

CALM = {"mood": 5, "exam": "yok", "workload": 1, "grades": 1, "self": 1, "family": 1,
        "sleep": "dinlenmis", "hope": "hic"}
STRESSED = {"mood": 2, "exam": "yarin", "workload": 4, "grades": 4, "self": 4, "family": 3,
            "sleep": "yorgun", "hope": "biraz", "family_yesterday": "baskili"}


class ApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        if db.database_url():
            reset_postgres(db.database_url())
        appmod.ADMIN_KEY = "test-admin"
        # Testler çok sayıda hesap açar; sınırlayıcıları gevşet
        appmod.register_limiter = appmod.RateLimiter(10_000, 1)
        appmod.login_limiter = appmod.RateLimiter(10_000, 1)
        cls.server = appmod.make_server("127.0.0.1", 0, os.path.join(cls.tmp, "t.db"))
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        db.close_all()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def call(self, path, method="GET", body=None, token=None, raw=False):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method)
        if data is not None:
            req.add_header("Content-Type", "application/json")
        if token:
            req.add_header("Authorization", f"Bearer {token}")
        try:
            with urllib.request.urlopen(req, timeout=10) as res:
                payload = res.read()
                return res.status, (payload if raw else json.loads(payload)), res.headers
        except urllib.error.HTTPError as e:
            payload = e.read()
            e.close()
            try:
                return e.code, json.loads(payload), e.headers
            except json.JSONDecodeError:
                return e.code, payload, e.headers

    _n = 0

    def register(self, role, name="Deniz"):
        ApiTest._n += 1
        email = f"{role}{ApiTest._n}@ornek.com"
        status, data, _ = self.call("/api/register", "POST",
                                    {"role": role, "name": name, "email": email, "password": "sifre1234"})
        self.assertEqual(status, 201, data)
        return data, email

    def pair(self):
        parent, _ = self.register("veli", "Ayşe")
        student, _ = self.register("ogrenci", "Deniz")
        code = parent["pair"]["code"]
        status, data, _ = self.call("/api/pair/join", "POST", {"code": code}, student["token"])
        self.assertEqual(status, 200, data)
        return parent["token"], student["token"]

    # ------------------------------------------------------------ testler

    def test_static_and_spa_fallback(self):
        status, body, headers = self.call("/", raw=True)
        self.assertEqual(status, 200)
        self.assertIn(b"denge", body)
        status, body, _ = self.call("/veli/gecmis", raw=True)
        self.assertEqual(status, 200)
        self.assertIn(b'<div id="app"', body)
        status, _, headers = self.call("/manifest.webmanifest", raw=True)
        self.assertEqual(status, 200)
        self.assertIn("manifest+json", headers["Content-Type"])
        status, _, headers = self.call("/sw.js", raw=True)
        self.assertEqual(status, 200)
        self.assertIn("javascript", headers["Content-Type"])
        status, _, _ = self.call("/yok.png", raw=True)
        self.assertEqual(status, 404)

    def test_path_traversal_blocked(self):
        status, _, _ = self.call("/../server/app.py", raw=True)
        self.assertIn(status, (400, 404))
        status, _, _ = self.call("/%2e%2e/server/app.py", raw=True)
        self.assertIn(status, (400, 404))

    def test_register_validation(self):
        s, d, _ = self.call("/api/register", "POST", {"role": "x", "name": "a", "email": "a@b.co", "password": "12345678"})
        self.assertEqual(s, 400)
        s, d, _ = self.call("/api/register", "POST", {"role": "veli", "name": "a", "email": "kotu", "password": "12345678"})
        self.assertEqual(s, 400)
        s, d, _ = self.call("/api/register", "POST", {"role": "veli", "name": "a", "email": "a@b.co", "password": "123"})
        self.assertEqual(s, 400)

    def test_duplicate_email_and_login(self):
        data, email = self.register("veli")
        s, d, _ = self.call("/api/register", "POST", {"role": "veli", "name": "x", "email": email.upper(), "password": "sifre1234"})
        self.assertEqual(s, 409)
        s, d, _ = self.call("/api/login", "POST", {"email": email, "password": "yanlis-sifre"})
        self.assertEqual(s, 401)
        s, d, _ = self.call("/api/login", "POST", {"email": email.upper(), "password": "sifre1234"})
        self.assertEqual(s, 200)
        self.assertEqual(d["user"]["role"], "veli")
        s, d, _ = self.call("/api/me", token=d["token"])
        self.assertEqual(s, 200)

    def test_auth_required_and_logout(self):
        s, d, _ = self.call("/api/me")
        self.assertEqual(s, 401)
        data, _ = self.register("ogrenci")
        tok = data["token"]
        s, d, _ = self.call("/api/logout", "POST", {}, tok)
        self.assertEqual(s, 200)
        s, d, _ = self.call("/api/me", token=tok)
        self.assertEqual(s, 401)

    def test_bad_json(self):
        req = urllib.request.Request(self.base + "/api/login", data=b"{bozuk", method="POST")
        req.add_header("Content-Type", "application/json")
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req, timeout=5)
        self.assertEqual(ctx.exception.code, 400)

    def test_unknown_route(self):
        s, d, _ = self.call("/api/yok")
        self.assertEqual(s, 404)
        s, d, _ = self.call("/api/checkin")  # GET yerine POST olmalı
        self.assertEqual(s, 405)

    def test_pairing_rules(self):
        parent, _ = self.register("veli")
        student, _ = self.register("ogrenci")
        s, d, _ = self.call("/api/pair/join", "POST", {"code": "000000" if parent["pair"]["code"] != "000000" else "111111"}, student["token"])
        self.assertEqual(s, 404)
        s, d, _ = self.call("/api/pair/join", "POST", {"code": parent["pair"]["code"]}, parent["token"])
        self.assertEqual(s, 403)  # veli katılamaz
        s, d, _ = self.call("/api/pair/join", "POST", {"code": parent["pair"]["code"]}, student["token"])
        self.assertEqual(s, 200)
        self.assertTrue(d["pair"]["paired"])
        self.assertEqual(d["pair"]["partnerName"], "Deniz")
        # İkinci öğrenci aynı kodu kullanamaz (kod artık geçersiz)
        other, _ = self.register("ogrenci")
        s, d, _ = self.call("/api/pair/join", "POST", {"code": parent["pair"]["code"]}, other["token"])
        self.assertEqual(s, 404)
        s, d, _ = self.call("/api/me", token=parent["token"])
        self.assertTrue(d["pair"]["paired"])
        self.assertIsNone(d["pair"]["code"])

    def test_checkin_flow_privacy_and_parent_view(self):
        ptok, stok = self.pair()
        s, d, _ = self.call("/api/parent/today", token=ptok)
        self.assertEqual(d["status"], "bekleniyor")
        # Hatırlatma
        s, d, _ = self.call("/api/parent/remind", "POST", {}, ptok)
        self.assertEqual(s, 200)
        s, d, _ = self.call("/api/student/today", token=stok)
        self.assertTrue(d["reminder"])
        self.assertFalse(d["done"])
        # Geçersiz check-in
        s, d, _ = self.call("/api/checkin", "POST", {"answers": {"mood": 3}}, stok)
        self.assertEqual(s, 400)
        # Veli check-in yapamaz
        s, d, _ = self.call("/api/checkin", "POST", {"answers": STRESSED}, ptok)
        self.assertEqual(s, 403)
        # Geçerli check-in
        s, d, _ = self.call("/api/checkin", "POST", {"answers": STRESSED}, stok)
        self.assertEqual(s, 200, d)
        self.assertIn(d["level"], ("yuksek", "cok_yuksek"))
        self.assertTrue(d["tip"])
        self.assertEqual(d["streak"], 1)
        s, d, _ = self.call("/api/student/today", token=stok)
        self.assertTrue(d["done"])
        self.assertFalse(d["reminder"])
        # Veli görünümü: cevaplar YOK
        s, d, _ = self.call("/api/parent/today", token=ptok)
        self.assertEqual(d["status"], "hazir")
        text = json.dumps(d, ensure_ascii=False)
        for secret in ("answers", "values", "baskili", "family_yesterday", "hope"):
            self.assertNotIn(secret, text)
        self.assertEqual(d["checkin"]["areas"][0], "ödev yükü")
        self.assertLessEqual(len(d["checkin"]["areas"]), 2)
        rec = d["recommendation"]
        self.assertTrue(rec["yap"] and rec["kacin"] and rec["cumle"])
        # Hatırlatma artık gönderilemez
        s, d, _ = self.call("/api/parent/remind", "POST", {}, ptok)
        self.assertEqual(s, 409)
        # Geri bildirim
        s, d, _ = self.call("/api/parent/feedback", "POST", {"value": "kismen"}, ptok)
        self.assertEqual(s, 200)
        s, d, _ = self.call("/api/parent/feedback", "POST", {"value": "belki"}, ptok)
        self.assertEqual(s, 400)
        s, d, _ = self.call("/api/parent/today", token=ptok)
        self.assertEqual(d["feedback"], "kismen")
        # Aynı gün tekrar check-in güncellenir
        s, d, _ = self.call("/api/checkin", "POST", {"answers": CALM}, stok)
        self.assertEqual(d["level"], "dusuk")
        s, d, _ = self.call("/api/parent/today", token=ptok)
        self.assertEqual(d["checkin"]["level"], "dusuk")
        # Geçmiş
        s, d, _ = self.call("/api/parent/history?days=30", token=ptok)
        self.assertEqual(len(d["items"]), 30)
        self.assertEqual(d["items"][-1]["level"], "dusuk")
        s, d, _ = self.call("/api/student/history?days=7", token=stok)
        self.assertEqual(len(d["items"]), 7)

    def test_risk_triggers_safety(self):
        ptok, stok = self.pair()
        s, d, _ = self.call("/api/checkin", "POST", {"answers": {**CALM, "hope": "cok"}}, stok)
        self.assertTrue(d["risk"])
        s, d, _ = self.call("/api/parent/today", token=ptok)
        self.assertTrue(d["checkin"]["risk"])
        self.assertEqual(d["recommendation"]["kaynak"], "guvenlik")

    def test_unlink_and_relink(self):
        ptok, stok = self.pair()
        s, d, _ = self.call("/api/pair/unlink", "POST", {}, stok)
        self.assertEqual(s, 200)
        s, d, _ = self.call("/api/checkin", "POST", {"answers": CALM}, stok)
        self.assertEqual(s, 409)  # eşleşmeden check-in yok
        s, d, _ = self.call("/api/me", token=ptok)
        self.assertFalse(d["pair"]["paired"])
        new_code = d["pair"]["code"]
        self.assertEqual(len(new_code), 6)
        s, d, _ = self.call("/api/parent/today", token=ptok)
        self.assertEqual(d["status"], "eslesmedi")
        s, d, _ = self.call("/api/pair/join", "POST", {"code": new_code}, stok)
        self.assertEqual(s, 200)

    def test_settings(self):
        data, _ = self.register("veli")
        tok = data["token"]
        s, d, _ = self.call("/api/settings", "POST", {"reminderTime": "20:30", "remindersOn": False}, tok)
        self.assertEqual(s, 200)
        self.assertEqual(d["user"]["reminderTime"], "20:30")
        self.assertFalse(d["user"]["remindersOn"])
        s, d, _ = self.call("/api/settings", "POST", {"reminderTime": "25:00"}, tok)
        self.assertEqual(s, 400)

    def test_role_guards(self):
        ptok, stok = self.pair()
        self.assertEqual(self.call("/api/student/today", token=ptok)[0], 403)
        self.assertEqual(self.call("/api/parent/today", token=stok)[0], 403)
        self.assertEqual(self.call("/api/pair/new-code", "POST", {}, stok)[0], 403)

    def test_admin_export(self):
        ptok, stok = self.pair()
        self.call("/api/checkin", "POST", {"answers": STRESSED}, stok)
        s, d, _ = self.call("/api/admin/export.csv?key=yanlis")
        self.assertEqual(s, 403)
        s, body, headers = self.call("/api/admin/export.csv?key=test-admin", raw=True)
        self.assertEqual(s, 200)
        text = body.decode("utf-8-sig")
        self.assertIn("ogrenci_kodu", text)
        self.assertNotIn("@ornek.com", text)  # e-posta yok
        self.assertNotIn("Deniz", text)       # ad yok

    def test_questions_public_without_weights(self):
        s, d, _ = self.call("/api/questions")
        self.assertEqual(s, 200)
        self.assertEqual(len(d["questions"]), 9)
        self.assertNotIn("weight", json.dumps(d))
        self.assertNotIn("stress", json.dumps(d))

    # ------------------------------------------------------------ Vercel / sınırlayıcı

    def test_vercel_rewrite_path(self):
        s, d, _ = self.call("/api/index?__p=questions")
        self.assertEqual(s, 200)
        self.assertEqual(len(d["questions"]), 9)
        ptok, _ = self.pair()
        s, d, _ = self.call("/api/index?__p=parent/history&days=30", token=ptok)
        self.assertEqual(s, 200)
        self.assertEqual(d["days"], 30)
        s, d, _ = self.call("/api/index?__p=yok")
        self.assertEqual(s, 404)

    def test_rate_limiter_db(self):
        lim = appmod.RateLimiter(2, 60, "test-sinir")
        self.assertTrue(lim.allow("x"))
        self.assertTrue(lim.allow("x"))
        self.assertFalse(lim.allow("x"))
        self.assertTrue(lim.allow("y"))

    # ------------------------------------------------------------ telefon bildirimleri

    def test_push_disabled_by_default(self):
        s, d, _ = self.call("/api/push/config")
        self.assertEqual(s, 200)
        self.assertFalse(d["enabled"])
        data, _ = self.register("ogrenci")
        s, d, _ = self.call("/api/push/subscribe", "POST", self.sub("x"), data["token"])
        self.assertEqual(s, 503)

    @staticmethod
    def sub(tag, host="fcm.googleapis.com"):
        return {"endpoint": f"https://{host}/fcm/send/{tag}", "keys": dict(BROWSER_KEYS)}

    def enable_fake_push(self):
        sent = []
        saved = (push.VAPID_PUBLIC_KEY, push.VAPID_PRIVATE_KEY, push._send_one, appmod.CRON_SECRET)

        def fake_send(sub, payload):
            sent.append((sub["endpoint"], payload))
            return "gone" if sub["endpoint"].endswith("/olu") else "ok"

        push.VAPID_PUBLIC_KEY, push.VAPID_PRIVATE_KEY = "BTestPublic", "test-private"
        push._send_one = fake_send
        appmod.CRON_SECRET = "cron-gizli-anahtar-123"

        def restore():
            push.VAPID_PUBLIC_KEY, push.VAPID_PRIVATE_KEY, push._send_one, appmod.CRON_SECRET = saved
        self.addCleanup(restore)
        return sent

    def test_push_flow(self):
        sent = self.enable_fake_push()
        ptok, stok = self.pair()
        s, d, _ = self.call("/api/push/config")
        self.assertTrue(d["enabled"])
        self.assertEqual(d["publicKey"], "BTestPublic")
        # Bilinmeyen sunucuya abonelik reddedilir (kötüye kullanım önlemi)
        s, d, _ = self.call("/api/push/subscribe", "POST", self.sub("k", "kotu.example.com"), stok)
        self.assertEqual(s, 400)
        s, d, _ = self.call("/api/push/subscribe", "POST", {"endpoint": self.sub("k")["endpoint"], "keys": {}}, stok)
        self.assertEqual(s, 400)
        bad = {"endpoint": self.sub("k")["endpoint"], "keys": {"p256dh": "B" * 87, "auth": "a" * 22}}
        s, d, _ = self.call("/api/push/subscribe", "POST", bad, stok)
        self.assertEqual(s, 400)  # geçerli bir eliptik eğri anahtarı değil
        s, d, _ = self.call("/api/push/subscribe", "POST", self.sub("ogr1"), stok)
        self.assertEqual((s, d["devices"]), (200, 1))
        s, d, _ = self.call("/api/push/subscribe", "POST", self.sub("veli1", "web.push.apple.com"), ptok)
        self.assertEqual(s, 200)

        # Veli hatırlatması -> öğrenciye bildirim (günde bir kez)
        s, d, _ = self.call("/api/parent/remind", "POST", {}, ptok)
        self.assertEqual((s, d["pushed"]), (200, 1))
        self.assertTrue(sent[-1][0].endswith("/ogr1"))
        self.assertEqual(sent[-1][1]["url"], "/ogrenci")
        s, d, _ = self.call("/api/parent/remind", "POST", {}, ptok)
        self.assertEqual(d["pushed"], 0)

        # Check-in kaydı bildirim göndermez (hızlı yanıt); ardından gelen finish isteği gönderir
        before = len(sent)
        s, d, _ = self.call("/api/checkin", "POST", {"answers": STRESSED}, stok)
        self.assertEqual(s, 200)
        self.assertTrue(2 <= len(d["tips"]) <= 3)
        self.assertEqual(len(sent), before)
        s, d, _ = self.call("/api/checkin/finish", "POST", {}, stok)
        self.assertEqual((s, d["pushed"], d["source"]), (200, 1, "kural"))
        self.assertEqual(len(sent), before + 1)
        endpoint, payload = sent[-1]
        self.assertIn("apple.com", endpoint)
        self.assertEqual(payload["url"], "/veli")
        text = json.dumps(payload, ensure_ascii=False).lower()
        for secret in ("yüksek", "puan", "baskı", "sınav"):  # kilit ekranında hassas bilgi yok
            self.assertNotIn(secret, text)
        self.call("/api/checkin", "POST", {"answers": CALM}, stok)
        self.call("/api/checkin/finish", "POST", {}, stok)
        self.assertEqual(len(sent), before + 1)  # aynı gün ikinci bildirim yok

        # Deneme bildirimi ve abonelikten çıkma
        s, d, _ = self.call("/api/push/test", "POST", {}, stok)
        self.assertEqual((s, d["sent"]), (200, 1))
        s, d, _ = self.call("/api/push/unsubscribe", "POST", {"endpoint": self.sub("ogr1")["endpoint"]}, stok)
        self.assertEqual(s, 200)
        s, d, _ = self.call("/api/push/test", "POST", {}, stok)
        self.assertEqual(s, 409)

    def test_push_same_device_moves_to_new_account(self):
        self.enable_fake_push()
        a, _ = self.register("ogrenci")
        b, _ = self.register("ogrenci")
        self.call("/api/push/subscribe", "POST", self.sub("ortak"), a["token"])
        self.call("/api/push/subscribe", "POST", self.sub("ortak"), b["token"])
        with db.connection() as conn:
            rows = conn.execute("SELECT user_id FROM push_subs WHERE endpoint = ?",
                                (self.sub("ortak")["endpoint"],)).fetchall()
        self.assertEqual([r["user_id"] for r in rows], [b["user"]["id"]])

    def test_evening_reminders(self):
        sent = self.enable_fake_push()
        ptok, stok = self.pair()
        s, d, _ = self.call("/api/me", token=stok)
        sid = d["user"]["id"]
        self.call("/api/settings", "POST", {"reminderTime": "19:00"}, stok)
        self.call("/api/push/subscribe", "POST", self.sub(f"aksam{sid}"), stok)
        self.call("/api/push/subscribe", "POST", self.sub("olu"), stok)
        mine = lambda: [x for x in sent if f"aksam{sid}" in x[0]]  # noqa: E731
        day = datetime.fromisoformat(appmod.today() + "T00:00")

        push.send_due_reminders(day.replace(hour=18, minute=59), appmod.now_iso())
        self.assertEqual(len(mine()), 0)  # saat gelmedi
        push.send_due_reminders(day.replace(hour=23, minute=30), appmod.now_iso())
        self.assertEqual(len(mine()), 0)  # çok geç (gece bildirimi yok)
        push.send_due_reminders(day.replace(hour=19, minute=5), appmod.now_iso())
        self.assertEqual(len(mine()), 1)
        self.assertEqual(mine()[0][1]["url"], "/checkin")
        push.send_due_reminders(day.replace(hour=19, minute=20), appmod.now_iso())
        self.assertEqual(len(mine()), 1)  # günde bir kez
        with db.connection() as conn:  # geçersiz abonelik silindi
            left = conn.execute("SELECT endpoint FROM push_subs WHERE user_id = ?", (sid,)).fetchall()
        self.assertEqual([r["endpoint"].rsplit("/", 1)[1] for r in left], [f"aksam{sid}"])

    def test_evening_reminder_skips_done_and_disabled(self):
        sent = self.enable_fake_push()
        _, stok = self.pair()
        _, stok2 = self.pair()
        ids = []
        for tok, tag in ((stok, "yapti"), (stok2, "kapali")):
            ids.append(self.call("/api/me", token=tok)[1]["user"]["id"])
            self.call("/api/settings", "POST", {"reminderTime": "19:00"}, tok)
            self.call("/api/push/subscribe", "POST", self.sub(f"{tag}{ids[-1]}"), tok)
        self.call("/api/checkin", "POST", {"answers": CALM}, stok)
        self.call("/api/settings", "POST", {"remindersOn": False}, stok2)
        day = datetime.fromisoformat(appmod.today() + "T19:10")
        push.send_due_reminders(day, appmod.now_iso())
        self.assertFalse([x for x in sent if x[0].endswith(f"yapti{ids[0]}") or x[0].endswith(f"kapali{ids[1]}")])

    def test_parent_without_device_keeps_notice_for_later(self):
        sent = self.enable_fake_push()
        ptok, stok = self.pair()
        self.call("/api/checkin", "POST", {"answers": CALM}, stok)
        s, d, _ = self.call("/api/checkin/finish", "POST", {}, stok)
        self.assertEqual(d["pushed"], 0)  # velinin cihazı yok: hak harcanmadı
        pid = self.call("/api/me", token=ptok)[1]["user"]["id"]
        self.call("/api/push/subscribe", "POST", self.sub(f"sonra{pid}"), ptok)
        # Zamanlayıcı yedeği: 2 dakikadan eski check-in'ler için gönderir
        with db.connection() as conn:
            conn.execute("UPDATE checkins SET created_at = ? WHERE student_id = (SELECT student_id FROM pairs "
                         "WHERE parent_id = ?)", ("2000-01-01T00:00:00+00:00", pid))
        self.assertGreaterEqual(appmod.send_pending_parent_notices(), 1)
        self.assertTrue(any(x[0].endswith(f"sonra{pid}") for x in sent))
        self.assertEqual(appmod.send_pending_parent_notices(), 0)  # ikinci kez yok

    def test_finish_runs_ai_once(self):
        calls = []
        saved = (appmod.ai.is_enabled, appmod.ai.personalize)
        appmod.ai.is_enabled = lambda: True

        def fake_personalize(level, areas, comparison, draft, tips=None):
            calls.append(level)
            return {"yap": ["a", "b"], "kacin": ["c"], "cumle": "d", "kaynak": "ai", "ogrenci": "Sana iyi gelecek küçük bir adım."}
        appmod.ai.personalize = fake_personalize
        self.addCleanup(lambda: setattr(appmod.ai, "is_enabled", saved[0]) or setattr(appmod.ai, "personalize", saved[1]))
        ptok, stok = self.pair()
        self.call("/api/checkin", "POST", {"answers": STRESSED}, stok)
        for _ in range(3):  # tekrar eden istekler yapay zekâyı yeniden çağırmaz
            s, d, _ = self.call("/api/checkin/finish", "POST", {}, stok)
            self.assertEqual(s, 200)
        self.assertEqual(len(calls), 1)
        self.assertEqual(d["source"], "ai")
        self.assertEqual(d["studentMessage"], "Sana iyi gelecek küçük bir adım.")
        s, t, _ = self.call("/api/student/today", token=stok)
        self.assertEqual(t["aiMessage"], "Sana iyi gelecek küçük bir adım.")
        for _ in range(3):  # veli sayfası yenilemeleri de çağırmaz
            s, d, _ = self.call("/api/parent/today", token=ptok)
        self.assertEqual(d["recommendation"]["kaynak"], "ai")
        self.assertNotIn("ogrenci", d["recommendation"])  # öğrenciye yazılan not veliye gitmez
        self.assertEqual(len(calls), 1)
        # Cevaplar güncellenirse yeni check-in için bir kez daha
        self.call("/api/checkin", "POST", {"answers": CALM}, stok)
        self.call("/api/checkin/finish", "POST", {}, stok)
        self.assertEqual(len(calls), 2)

    def test_student_today_tips(self):
        _, stok = self.pair()
        s, d, _ = self.call("/api/student/today", token=stok)
        self.assertEqual(len(d["tips"]), 1)  # check-in öncesi: günün önerisi
        self.call("/api/checkin", "POST", {"answers": STRESSED}, stok)
        s, d, _ = self.call("/api/student/today", token=stok)
        self.assertTrue(2 <= len(d["tips"]) <= 3)
        self.assertEqual(self.call("/api/checkin/finish", "POST", {}, self.register("ogrenci")[0]["token"])[0], 404)

    def test_cron_endpoint_auth(self):
        self.enable_fake_push()
        self.assertEqual(self.call("/api/cron/reminders")[0], 401)
        self.assertEqual(self.call("/api/cron/reminders", token="yanlis")[0], 401)
        s, d, _ = self.call("/api/cron/reminders", token="cron-gizli-anahtar-123")
        self.assertEqual(s, 200)
        self.assertTrue(d["enabled"])
        s, d, _ = self.call("/api/cron/reminders?key=cron-gizli-anahtar-123")
        self.assertEqual(s, 200)
        appmod.CRON_SECRET = ""
        self.assertEqual(self.call("/api/cron/reminders?key=")[0], 401)


if __name__ == "__main__":
    unittest.main()
