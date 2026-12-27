"""denge — HTTP sunucusu.

Yerelde:  python run.py   (SQLite)
Vercel:   api/index.py bu dosyadaki Handler sınıfını kullanır (Neon PostgreSQL).
Ayrıntılar: README.md ve docs/05-yayinlama-vercel-neon.md
"""

from __future__ import annotations

import csv
import hashlib
import hmac
import io
import json
import logging
import mimetypes
import os
import re
import secrets
import threading
import time
from datetime import date, datetime, timedelta, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import ai, db, push, recommendations, scoring

log = logging.getLogger("denge")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB_DIR = os.path.join(ROOT, "web")
TZ_OFFSET_HOURS = float(os.environ.get("DENGE_TZ_OFFSET", "3"))  # Türkiye: UTC+3
BASELINE_DAYS = int(os.environ.get("DENGE_BASELINE_DAYS", "0"))
ADMIN_KEY = os.environ.get("DENGE_ADMIN_KEY", "")
CRON_SECRET = os.environ.get("CRON_SECRET", "")
# Vercel gibi sunucusuz ortamlarda yanıt gönderildikten sonra arka plan işi çalışmaz
SERVERLESS = bool(os.environ.get("VERCEL")) or os.environ.get("DENGE_SERVERLESS") == "1"
TRUST_PROXY = SERVERLESS or os.environ.get("DENGE_TRUST_PROXY") == "1"
MAX_BODY = 64 * 1024
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

mimetypes.add_type("application/manifest+json", ".webmanifest")
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("image/svg+xml", ".svg")


# ---------------------------------------------------------------- yardımcılar

class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def now_local() -> datetime:
    return datetime.now(timezone.utc) + timedelta(hours=TZ_OFFSET_HOURS)


def today() -> str:
    return now_local().date().isoformat()


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def local_time_hhmm(iso_utc: str) -> str:
    try:
        dt = datetime.fromisoformat(iso_utc) + timedelta(hours=TZ_OFFSET_HOURS)
        return dt.strftime("%H:%M")
    except ValueError:
        return ""


def hash_password(password: str, salt: bytes | None = None) -> tuple[str, str]:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return digest.hex(), salt.hex()


def check_password(password: str, pw_hash: str, pw_salt: str) -> bool:
    digest, _ = hash_password(password, bytes.fromhex(pw_salt))
    return hmac.compare_digest(digest, pw_hash)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class RateLimiter:
    """Veritabanında tutulan basit sınırlayıcı (kaba kuvvet denemelerine karşı).

    Veritabanında tutulur; böylece sunucusuz ortamda birden fazla örnek çalışsa da sınır geçerli olur.
    """

    def __init__(self, limit: int, window: float, name: str = "genel"):
        self.limit = limit
        self.window = window
        self.name = name

    def allow(self, key: str) -> bool:
        now = time.time()
        bucket = f"{self.name}|{key}"[:300]
        with db.connection() as conn:
            if secrets.randbelow(50) == 0:  # eski kayıtları ara sıra temizle
                conn.execute("DELETE FROM rate_hits WHERE ts < ?", (now - 6 * 3600,))
            count = conn.execute(
                "SELECT COUNT(*) AS n FROM rate_hits WHERE bucket = ? AND ts > ?", (bucket, now - self.window)
            ).fetchone()["n"]
            if count >= self.limit:
                return False
            conn.execute("INSERT INTO rate_hits (bucket, ts) VALUES (?, ?)", (bucket, now))
            return True


login_limiter = RateLimiter(10, 600, "giris")
register_limiter = RateLimiter(20, 3600, "kayit")
pair_limiter = RateLimiter(10, 600, "eslesme")
push_test_limiter = RateLimiter(5, 600, "bildirim-deneme")


def new_pair_code(conn) -> str:
    for _ in range(50):
        code = f"{secrets.randbelow(1_000_000):06d}"
        row = conn.execute("SELECT 1 FROM pairs WHERE code = ?", (code,)).fetchone()
        if not row:
            return code
    raise ApiError(500, "Kod üretilemedi, lütfen tekrar deneyin.")


def new_participant_code(conn) -> str:
    alphabet = "ABCDEFGHJKLMNPRSTUVYZ23456789"
    for _ in range(50):
        code = "K-" + "".join(secrets.choice(alphabet) for _ in range(5))
        if not conn.execute("SELECT 1 FROM users WHERE participant_code = ?", (code,)).fetchone():
            return code
    raise ApiError(500, "Katılımcı kodu üretilemedi.")


def public_user(row) -> dict:
    return {
        "id": row["id"],
        "role": row["role"],
        "name": row["name"],
        "email": row["email"],
        "participantCode": row["participant_code"],
        "reminderTime": row["reminder_time"],
        "remindersOn": bool(row["reminders_on"]),
    }


def get_pair_for(conn, user) -> dict | None:
    if user["role"] == "veli":
        return conn.execute("SELECT * FROM pairs WHERE parent_id = ?", (user["id"],)).fetchone()
    return conn.execute("SELECT * FROM pairs WHERE student_id = ?", (user["id"],)).fetchone()


def pair_info(conn, user) -> dict:
    pair = get_pair_for(conn, user)
    if not pair:
        return {"paired": False, "code": None, "partnerName": None}
    if user["role"] == "veli":
        partner = None
        if pair["student_id"]:
            partner = conn.execute("SELECT name FROM users WHERE id = ?", (pair["student_id"],)).fetchone()
        return {
            "paired": bool(pair["student_id"]),
            "code": pair["code"],
            "partnerName": partner["name"] if partner else None,
        }
    partner = conn.execute("SELECT name FROM users WHERE id = ?", (pair["parent_id"],)).fetchone()
    return {"paired": True, "code": None, "partnerName": partner["name"] if partner else None}


def previous_scores(conn, student_id: int, before_day: str) -> list[int]:
    rows = conn.execute(
        "SELECT score FROM checkins WHERE student_id = ? AND day < ? ORDER BY day DESC LIMIT 14",
        (student_id, before_day),
    ).fetchall()
    return [r["score"] for r in reversed(rows)]


def streak_for(conn, student_id: int) -> int:
    rows = conn.execute(
        "SELECT day FROM checkins WHERE student_id = ? ORDER BY day DESC LIMIT 400", (student_id,)
    ).fetchall()
    days = {r["day"] for r in rows}
    cursor = date.fromisoformat(today())
    if cursor.isoformat() not in days:
        cursor -= timedelta(days=1)
    count = 0
    while cursor.isoformat() in days:
        count += 1
        cursor -= timedelta(days=1)
    return count


def history_rows(conn, student_id: int, days: int) -> list[dict]:
    end = date.fromisoformat(today())
    start = end - timedelta(days=days - 1)
    rows = conn.execute(
        "SELECT day, score, level FROM checkins WHERE student_id = ? AND day >= ? AND day <= ?",
        (student_id, start.isoformat(), end.isoformat()),
    ).fetchall()
    by_day = {r["day"]: r for r in rows}
    out = []
    for i in range(days):
        d = (start + timedelta(days=i)).isoformat()
        r = by_day.get(d)
        out.append({
            "day": d,
            "score": r["score"] if r else None,
            "level": r["level"] if r else None,
        })
    return out


def area_labels(areas: list[str]) -> list[str]:
    return [scoring.AREA_LABELS[a] for a in areas if a in scoring.AREA_LABELS]


def save_recommendation(checkin_id: int, rec: dict) -> None:
    with db.connection() as conn:
        conn.execute(
            "INSERT INTO recommendations (checkin_id, rec_json, source, updated_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(checkin_id) DO UPDATE SET rec_json = excluded.rec_json, "
            "source = excluded.source, updated_at = excluded.updated_at",
            (checkin_id, json.dumps(rec, ensure_ascii=False), rec.get("kaynak", "kural"), now_iso()),
        )


# ---------------------------------------------------------------- API işleyicileri

def api_register(handler, user, body, query):
    ip = handler.client_ip()
    if not register_limiter.allow(ip):
        raise ApiError(429, "Çok fazla deneme yapıldı. Lütfen biraz sonra tekrar deneyin.")
    role = body.get("role")
    name = str(body.get("name", "")).strip()
    email = str(body.get("email", "")).strip().lower()
    password = str(body.get("password", ""))
    if role not in ("ogrenci", "veli"):
        raise ApiError(400, "Lütfen rolünü seç.")
    if not (1 <= len(name) <= 40):
        raise ApiError(400, "Lütfen adını yaz (en fazla 40 karakter).")
    if not EMAIL_RE.match(email) or len(email) > 120:
        raise ApiError(400, "Lütfen geçerli bir e-posta adresi yaz.")
    if len(password) < 8 or len(password) > 200:
        raise ApiError(400, "Şifre en az 8 karakter olmalı.")
    pw_hash, pw_salt = hash_password(password)
    with db.connection() as conn:
        if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            raise ApiError(409, "Bu e-posta ile zaten bir hesap var. Giriş yapmayı deneyebilirsin.")
        user_id = conn.execute(
            "INSERT INTO users (role, name, email, pw_hash, pw_salt, participant_code, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) RETURNING id",
            (role, name, email, pw_hash, pw_salt, new_participant_code(conn), now_iso()),
        ).fetchone()["id"]
        if role == "veli":
            conn.execute(
                "INSERT INTO pairs (parent_id, code, created_at) VALUES (?, ?, ?)",
                (user_id, new_pair_code(conn), now_iso()),
            )
        token = secrets.token_urlsafe(32)
        conn.execute(
            "INSERT INTO sessions (token_hash, user_id, created_at) VALUES (?, ?, ?)",
            (token_hash(token), user_id, now_iso()),
        )
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return 201, {"token": token, "user": public_user(row), "pair": pair_info(conn, row)}


def api_login(handler, user, body, query):
    email = str(body.get("email", "")).strip().lower()
    password = str(body.get("password", ""))
    key = handler.client_ip() + "|" + email
    if not login_limiter.allow(key):
        raise ApiError(429, "Çok fazla deneme yapıldı. Lütfen 10 dakika sonra tekrar deneyin.")
    with db.connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not row or not check_password(password, row["pw_hash"], row["pw_salt"]):
            raise ApiError(401, "E-posta veya şifre hatalı.")
        token = secrets.token_urlsafe(32)
        conn.execute(
            "INSERT INTO sessions (token_hash, user_id, created_at) VALUES (?, ?, ?)",
            (token_hash(token), row["id"], now_iso()),
        )
        return 200, {"token": token, "user": public_user(row), "pair": pair_info(conn, row)}


def api_logout(handler, user, body, query):
    token = handler.bearer_token()
    with db.connection() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash(token),))
    return 200, {"ok": True}


def api_me(handler, user, body, query):
    with db.connection() as conn:
        return 200, {"user": public_user(user), "pair": pair_info(conn, user), "today": today()}


def api_questions(handler, user, body, query):
    return 200, {"questions": scoring.public_questions()}


def api_pair_join(handler, user, body, query):
    require_role(user, "ogrenci")
    if not pair_limiter.allow(str(user["id"])):
        raise ApiError(429, "Çok fazla deneme yapıldı. Lütfen 10 dakika sonra tekrar dene.")
    code = re.sub(r"\D", "", str(body.get("code", "")))
    if len(code) != 6:
        raise ApiError(400, "Kod 6 haneli olmalı.")
    with db.connection() as conn:
        if conn.execute("SELECT 1 FROM pairs WHERE student_id = ?", (user["id"],)).fetchone():
            raise ApiError(409, "Zaten bir veliyle eşleşmişsin. Önce Ayarlar'dan eşleşmeyi kaldırabilirsin.")
        pair = conn.execute("SELECT * FROM pairs WHERE code = ?", (code,)).fetchone()
        if not pair or pair["student_id"]:
            raise ApiError(404, "Bu kodla bekleyen bir veli bulunamadı. Kodu kontrol edip tekrar dene.")
        conn.execute(
            "UPDATE pairs SET student_id = ?, code = NULL, paired_at = ? WHERE id = ?",
            (user["id"], now_iso(), pair["id"]),
        )
        return 200, {"pair": pair_info(conn, user)}


def api_pair_new_code(handler, user, body, query):
    require_role(user, "veli")
    with db.connection() as conn:
        pair = conn.execute("SELECT * FROM pairs WHERE parent_id = ?", (user["id"],)).fetchone()
        if pair and pair["student_id"]:
            raise ApiError(409, "Hesabınız zaten bir öğrenciyle eşleşmiş.")
        code = new_pair_code(conn)
        if pair:
            conn.execute("UPDATE pairs SET code = ? WHERE id = ?", (code, pair["id"]))
        else:
            conn.execute("INSERT INTO pairs (parent_id, code, created_at) VALUES (?, ?, ?)",
                         (user["id"], code, now_iso()))
        return 200, {"pair": pair_info(conn, user)}


def api_pair_unlink(handler, user, body, query):
    with db.connection() as conn:
        pair = get_pair_for(conn, user)
        if not pair or not pair["student_id"]:
            raise ApiError(400, "Aktif bir eşleşme yok.")
        conn.execute(
            "UPDATE pairs SET student_id = NULL, paired_at = NULL, code = ? WHERE id = ?",
            (new_pair_code(conn), pair["id"]),
        )
        return 200, {"pair": pair_info(conn, user)}


def api_settings(handler, user, body, query):
    updates, params = [], []
    if "reminderTime" in body:
        value = str(body["reminderTime"])
        if not TIME_RE.match(value):
            raise ApiError(400, "Saat SS:DD biçiminde olmalı.")
        updates.append("reminder_time = ?")
        params.append(value)
    if "remindersOn" in body:
        updates.append("reminders_on = ?")
        params.append(1 if body["remindersOn"] else 0)
    if "name" in body:
        name = str(body["name"]).strip()
        if not (1 <= len(name) <= 40):
            raise ApiError(400, "Ad en fazla 40 karakter olmalı.")
        updates.append("name = ?")
        params.append(name)
    if not updates:
        raise ApiError(400, "Değiştirilecek bir ayar yok.")
    with db.connection() as conn:
        conn.execute(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", (*params, user["id"]))
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
        return 200, {"user": public_user(row)}


def api_checkin(handler, user, body, query):
    """Cevapları kaydeder ve hemen yanıt verir.

    Yapay zekâ kişiselleştirmesi ve veliye bildirim, istemcinin hemen ardından çağırdığı
    /api/checkin/finish isteğinde yapılır; böylece öğrenci kaydetme sırasında beklemez.
    (İstemci bu isteği gönderemezse veli bildirimi zamanlayıcıdaki kontrolde gider.)
    """
    require_role(user, "ogrenci")
    try:
        answers = scoring.validate_answers(body.get("answers"))
    except scoring.AnswerError as exc:
        raise ApiError(400, str(exc)) from exc
    day = today()
    created = now_iso()
    seed = f"{user['id']}:{day}"
    with db.connection() as conn:
        if not conn.execute("SELECT 1 FROM pairs WHERE student_id = ?", (user["id"],)).fetchone():
            raise ApiError(409, "Değerlendirme yapabilmek için önce velinle eşleşmelisin.")
        prev = previous_scores(conn, user["id"], day)
        result = scoring.score_answers(answers, prev)
        checkin_id = conn.execute(
            "INSERT INTO checkins (student_id, day, answers_json, values_json, score, level, areas_json, "
            "comparison, risk, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(student_id, day) DO UPDATE SET answers_json = excluded.answers_json, "
            "values_json = excluded.values_json, score = excluded.score, level = excluded.level, "
            "areas_json = excluded.areas_json, comparison = excluded.comparison, risk = excluded.risk, "
            "created_at = excluded.created_at RETURNING id",
            (
                user["id"], day, json.dumps(answers, ensure_ascii=False), json.dumps(result["values"]),
                result["score"], result["level"], json.dumps(result["areas"]),
                result["comparison"]["status"], int(result["risk"]), created,
            ),
        ).fetchone()["id"]
        draft = recommendations.build_recommendation(result["level"], result["areas"], result["risk"], seed)
        conn.execute(
            "INSERT INTO recommendations (checkin_id, rec_json, source, updated_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(checkin_id) DO UPDATE SET rec_json = excluded.rec_json, "
            "source = excluded.source, updated_at = excluded.updated_at",
            (checkin_id, json.dumps(draft, ensure_ascii=False), draft.get("kaynak", "kural"), created),
        )
        conn.execute("UPDATE reminders SET seen = 1 WHERE student_id = ? AND day = ?", (user["id"], day))
        streak = streak_for(conn, user["id"])

    tips = recommendations.student_tips(result["level"], result["areas"], seed)
    return 200, {
        "day": day,
        "score": result["score"],
        "level": result["level"],
        "levelLabel": result["level_label"],
        "risk": result["risk"],
        "tip": tips[0],
        "tips": tips,
        "streak": streak,
    }


def notify_parent_of_checkin(student_id: int, student_name: str, parent_id: int, day: str) -> int:
    """Veliye "check-in yapıldı" bildirimi (günde bir kez; velinin kayıtlı cihazı yoksa hak harcanmaz)."""
    if not push.is_enabled() or not push.has_subscriptions(parent_id):
        return 0
    if not push.claim(parent_id, day, "oneri", now_iso()):
        return 0
    return push.send_to_user(
        parent_id, f"{first_name(student_name)} bugünkü değerlendirmesini yaptı",
        "Bugün için öneriniz hazır.", url="/veli", tag="oneri",
    )


def api_checkin_finish(handler, user, body, query):
    """Check-in sonrası: öneriyi yapay zekâ ile kişiselleştirir, sonra veliye bildirim gönderir."""
    require_role(user, "ogrenci")
    day = today()
    with db.connection() as conn:
        row = conn.execute(
            "SELECT c.id, c.level, c.areas_json, c.answers_json, c.comparison, c.risk, c.created_at, p.parent_id, "
            "r.rec_json, "
            "r.source FROM checkins c JOIN pairs p ON p.student_id = c.student_id "
            "LEFT JOIN recommendations r ON r.checkin_id = c.id WHERE c.student_id = ? AND c.day = ?",
            (user["id"], day),
        ).fetchone()
    if not row:
        raise ApiError(404, "Bugün için değerlendirme bulunamadı.")
    source = row["source"] or "kural"
    student_message = None
    if source == "ai" and row["rec_json"]:
        student_message = json.loads(row["rec_json"]).get("ogrenci")
    if ai.is_enabled() and not row["risk"] and source == "kural" and row["rec_json"]:
        # Aynı check-in için yapay zekâ yalnızca bir kez çağrılır (çift istekte boşa maliyet olmasın)
        version = hashlib.sha256((row["created_at"] + row["answers_json"]).encode("utf-8")).hexdigest()[:16]
        if push.claim(user["id"], day, "ai@" + version, now_iso()):
            areas = json.loads(row["areas_json"])
            tips = recommendations.student_tips(row["level"], areas, f"{user['id']}:{day}")
            rec = ai.personalize(row["level"], area_labels(areas), row["comparison"],
                                 json.loads(row["rec_json"]), tips)
            if rec:
                with db.connection() as conn:
                    current = conn.execute("SELECT created_at FROM checkins WHERE id = ?", (row["id"],)).fetchone()
                if current and current["created_at"] == row["created_at"]:  # bu arada güncellenmediyse
                    save_recommendation(row["id"], rec)
                    source = "ai"
                    student_message = rec.get("ogrenci")
    pushed = 0
    try:
        pushed = notify_parent_of_checkin(user["id"], user["name"], row["parent_id"], day)
    except Exception:  # noqa: BLE001
        log.exception("Veli bildirimi gönderilemedi")
    return 200, {"ok": True, "source": source, "pushed": pushed, "studentMessage": student_message}


def send_pending_parent_notices() -> int:
    """Zamanlayıcı yedeği: bugün check-in yapılmış ama velisine bildirim gitmemişse gönderir."""
    if not push.is_enabled():
        return 0
    day = today()
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=2)).replace(microsecond=0).isoformat()
    with db.connection() as conn:
        rows = conn.execute(
            "SELECT c.student_id, u.name, p.parent_id FROM checkins c JOIN pairs p ON p.student_id = c.student_id "
            "JOIN users u ON u.id = c.student_id WHERE c.day = ? AND c.created_at < ? "
            "AND EXISTS (SELECT 1 FROM push_subs s WHERE s.user_id = p.parent_id) "
            "AND NOT EXISTS (SELECT 1 FROM push_log l WHERE l.user_id = p.parent_id AND l.day = ? AND l.kind = 'oneri')",
            (day, cutoff, day),
        ).fetchall()
    sent = 0
    for r in rows:
        sent += notify_parent_of_checkin(r["student_id"], r["name"], r["parent_id"], day)
    return sent


def week_days() -> list[str]:
    t = date.fromisoformat(today())
    monday = t - timedelta(days=t.weekday())
    return [(monday + timedelta(days=i)).isoformat() for i in range(7)]


def api_student_today(handler, user, body, query):
    require_role(user, "ogrenci")
    day = today()
    with db.connection() as conn:
        row = conn.execute(
            "SELECT score, level, risk FROM checkins WHERE student_id = ? AND day = ?", (user["id"], day)
        ).fetchone()
        week = week_days()
        done_days = {
            r["day"] for r in conn.execute(
                "SELECT day FROM checkins WHERE student_id = ? AND day >= ? AND day <= ?",
                (user["id"], week[0], week[-1]),
            ).fetchall()
        }
        reminder = conn.execute(
            "SELECT id FROM reminders WHERE student_id = ? AND day = ? AND seen = 0", (user["id"], day)
        ).fetchone()
        areas_row = conn.execute(
            "SELECT c.areas_json, r.rec_json, r.source FROM checkins c "
            "LEFT JOIN recommendations r ON r.checkin_id = c.id WHERE c.student_id = ? AND c.day = ?",
            (user["id"], day),
        ).fetchone() if row else None
        ai_message = None
        if areas_row and areas_row["source"] == "ai" and areas_row["rec_json"]:
            ai_message = json.loads(areas_row["rec_json"]).get("ogrenci")
        seed = f"{user['id']}:{day}"
        tips = (recommendations.student_tips(row["level"], json.loads(areas_row["areas_json"]), seed)
                if row else [recommendations.daily_tip(seed)])
        return 200, {
            "day": day,
            "done": bool(row),
            "today": ({"score": row["score"], "level": row["level"],
                       "levelLabel": scoring.LEVEL_LABELS[row["level"]], "risk": bool(row["risk"])}
                      if row else None),
            "streak": streak_for(conn, user["id"]),
            "week": [{"day": d, "done": d in done_days, "future": d > day} for d in week],
            "reminder": bool(reminder),
            "tips": tips,
            "aiMessage": ai_message,
            "pair": pair_info(conn, user),
        }


def api_student_reminder_seen(handler, user, body, query):
    require_role(user, "ogrenci")
    with db.connection() as conn:
        conn.execute("UPDATE reminders SET seen = 1 WHERE student_id = ? AND day = ?", (user["id"], today()))
    return 200, {"ok": True}


def parse_days(query) -> int:
    try:
        days = int(query.get("days", ["7"])[0])
    except ValueError:
        days = 7
    return 30 if days > 7 else 7


def api_student_history(handler, user, body, query):
    require_role(user, "ogrenci")
    days = parse_days(query)
    with db.connection() as conn:
        return 200, {"days": days, "items": history_rows(conn, user["id"], days)}


def paired_student_id(conn, user) -> int | None:
    pair = conn.execute("SELECT * FROM pairs WHERE parent_id = ?", (user["id"],)).fetchone()
    return pair["student_id"] if pair and pair["student_id"] else None


def api_parent_today(handler, user, body, query):
    require_role(user, "veli")
    day = today()
    with db.connection() as conn:
        pair = conn.execute("SELECT * FROM pairs WHERE parent_id = ?", (user["id"],)).fetchone()
        info = pair_info(conn, user)
        if not pair or not pair["student_id"]:
            return 200, {"status": "eslesmedi", "day": day, "pair": info}
        row = conn.execute(
            "SELECT * FROM checkins WHERE student_id = ? AND day = ?", (pair["student_id"], day)
        ).fetchone()
        reminded = conn.execute(
            "SELECT 1 FROM reminders WHERE student_id = ? AND day = ?", (pair["student_id"], day)
        ).fetchone()
        fb = conn.execute("SELECT value FROM feedback WHERE parent_id = ? AND day = ?", (user["id"], day)).fetchone()
        base = {"day": day, "pair": info, "childName": info["partnerName"], "reminded": bool(reminded),
                "feedback": fb["value"] if fb else None}
        if not row:
            return 200, {**base, "status": "bekleniyor"}
        rec_row = conn.execute("SELECT rec_json FROM recommendations WHERE checkin_id = ?", (row["id"],)).fetchone()

    areas = json.loads(row["areas_json"])
    risk = bool(row["risk"])
    rec = json.loads(rec_row["rec_json"]) if rec_row else recommendations.build_recommendation(
        row["level"], areas, risk, f"{pair['student_id']}:{day}")
    rec.pop("ogrenci", None)  # öğrenciye yazılan not veliye gösterilmez

    measuring = False
    if BASELINE_DAYS > 0 and pair["paired_at"] and not risk:
        paired_day = (datetime.fromisoformat(pair["paired_at"]) + timedelta(hours=TZ_OFFSET_HOURS)).date()
        measuring = (date.fromisoformat(day) - paired_day).days < BASELINE_DAYS

    return 200, {
        **base,
        "status": "hazir",
        "checkin": {
            "score": row["score"],
            "level": row["level"],
            "levelLabel": scoring.LEVEL_LABELS[row["level"]],
            "areas": area_labels(areas),
            "comparison": row["comparison"],
            "time": local_time_hhmm(row["created_at"]),
            "risk": risk,
        },
        "measuring": measuring,
        "recommendation": None if measuring else rec,
    }


def api_parent_remind(handler, user, body, query):
    require_role(user, "veli")
    day = today()
    with db.connection() as conn:
        sid = paired_student_id(conn, user)
        if not sid:
            raise ApiError(400, "Önce bir öğrenciyle eşleşmelisiniz.")
        if conn.execute("SELECT 1 FROM checkins WHERE student_id = ? AND day = ?", (sid, day)).fetchone():
            raise ApiError(409, "Bugünkü değerlendirme zaten tamamlandı.")
        conn.execute(
            "INSERT INTO reminders (student_id, day, created_at) VALUES (?, ?, ?) "
            "ON CONFLICT(student_id, day) DO NOTHING",
            (sid, day, now_iso()),
        )
    pushed = 0
    if push.is_enabled() and push.has_subscriptions(sid) and push.claim(sid, day, "veli_hatirlatma", now_iso()):
        try:
            pushed = push.send_to_user(
                sid, "Nazik bir hatırlatma",
                f"{first_name(user['name'])} bugünkü değerlendirmeni hatırlattı. Hazır olduğunda yapabilirsin.",
                url="/ogrenci", tag="veli_hatirlatma",
            )
        except Exception:  # noqa: BLE001
            log.exception("Hatırlatma bildirimi gönderilemedi")
    return 200, {"ok": True, "pushed": pushed}


def api_parent_feedback(handler, user, body, query):
    require_role(user, "veli")
    value = body.get("value")
    if value not in ("evet", "kismen", "hayir"):
        raise ApiError(400, "Geçersiz seçim.")
    day = today()
    with db.connection() as conn:
        sid = paired_student_id(conn, user)
        if not sid or not conn.execute(
            "SELECT 1 FROM checkins WHERE student_id = ? AND day = ?", (sid, day)
        ).fetchone():
            raise ApiError(400, "Bugün için henüz bir öneri yok.")
        conn.execute(
            "INSERT INTO feedback (parent_id, day, value, created_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(parent_id, day) DO UPDATE SET value = excluded.value, created_at = excluded.created_at",
            (user["id"], day, value, now_iso()),
        )
    return 200, {"ok": True, "value": value}


def api_parent_history(handler, user, body, query):
    require_role(user, "veli")
    days = parse_days(query)
    with db.connection() as conn:
        sid = paired_student_id(conn, user)
        if not sid:
            return 200, {"days": days, "items": [], "paired": False}
        items = history_rows(conn, sid, days)
        return 200, {"days": days, "items": items, "paired": True}


def api_admin_export(handler, user, body, query):
    key = query.get("key", [""])[0]
    if not ADMIN_KEY or not hmac.compare_digest(key, ADMIN_KEY):
        raise ApiError(403, "Yetkisiz.")
    out = io.StringIO()
    writer = csv.writer(out)
    value_cols = scoring.SCORED_IDS
    writer.writerow(["ogrenci_kodu", "veli_kodu", "cift_no", "tarih", "puan", "seviye", "guvenlik",
                     *[f"deger_{c}" for c in value_cols], "dun_aile", "oneri_kaynagi", "veli_geri_bildirim"])
    with db.connection() as conn:
        rows = conn.execute(
            "SELECT c.*, s.participant_code AS s_code, p.id AS pair_id, pu.participant_code AS p_code, "
            "pu.id AS parent_uid, r.source AS rec_source "
            "FROM checkins c JOIN users s ON s.id = c.student_id "
            "LEFT JOIN pairs p ON p.student_id = c.student_id "
            "LEFT JOIN users pu ON pu.id = p.parent_id "
            "LEFT JOIN recommendations r ON r.checkin_id = c.id "
            "ORDER BY c.student_id, c.day"
        ).fetchall()
        for r in rows:
            values = json.loads(r["values_json"])
            answers = json.loads(r["answers_json"])
            fb = None
            if r["parent_uid"]:
                fb = conn.execute("SELECT value FROM feedback WHERE parent_id = ? AND day = ?",
                                  (r["parent_uid"], r["day"])).fetchone()
            writer.writerow([
                r["s_code"], r["p_code"] or "", r["pair_id"] or "", r["day"], r["score"], r["level"],
                r["risk"], *[values.get(c, "") for c in value_cols], answers.get("family_yesterday", ""),
                r["rec_source"] or "", fb["value"] if fb else "",
            ])
    data = ("\ufeff" + out.getvalue()).encode("utf-8")  # Excel için BOM
    return 200, ("text/csv; charset=utf-8", data, "denge-veri.csv")


def first_name(name: str) -> str:
    return (name or "").strip().split(" ")[0] or "Öğrenci"


def api_push_config(handler, user, body, query):
    return 200, {"enabled": push.is_enabled(), "publicKey": push.VAPID_PUBLIC_KEY if push.is_enabled() else None}


def api_push_subscribe(handler, user, body, query):
    if not push.is_enabled():
        raise ApiError(503, "Bildirimler bu sunucuda henüz açılmadı.")
    endpoint = str(body.get("endpoint", ""))
    keys = body.get("keys") if isinstance(body.get("keys"), dict) else {}
    p256dh = str(keys.get("p256dh", ""))
    auth = str(keys.get("auth", ""))
    if len(endpoint) > 1000 or not push.endpoint_allowed(endpoint):
        raise ApiError(400, "Bu tarayıcının bildirim servisi desteklenmiyor.")
    if len(p256dh) > 200 or len(auth) > 100 or not push.keys_valid(p256dh, auth):
        raise ApiError(400, "Bildirim aboneliği okunamadı.")
    with db.connection() as conn:
        # Aynı cihaz başka hesapla kullanılmışsa abonelik yeni hesaba geçer
        conn.execute(
            "INSERT INTO push_subs (user_id, endpoint, p256dh, auth, created_at) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT (endpoint) DO UPDATE SET user_id = excluded.user_id, p256dh = excluded.p256dh, "
            "auth = excluded.auth, created_at = excluded.created_at",
            (user["id"], endpoint, p256dh, auth, now_iso()),
        )
        count = conn.execute("SELECT COUNT(*) AS n FROM push_subs WHERE user_id = ?", (user["id"],)).fetchone()["n"]
    return 200, {"ok": True, "devices": count}


def api_push_unsubscribe(handler, user, body, query):
    endpoint = str(body.get("endpoint", ""))
    with db.connection() as conn:
        conn.execute("DELETE FROM push_subs WHERE endpoint = ? AND user_id = ?", (endpoint, user["id"]))
    return 200, {"ok": True}


def api_push_test(handler, user, body, query):
    if not push.is_enabled():
        raise ApiError(503, "Bildirimler bu sunucuda henüz açılmadı.")
    if not push_test_limiter.allow(str(user["id"])):
        raise ApiError(429, "Çok fazla deneme bildirimi istendi. Lütfen biraz sonra tekrar dene.")
    sent = push.send_to_user(user["id"], "Deneme bildirimi", "Bildirimler çalışıyor. Hatırlatmalar bu şekilde gelecek.",
                             url="/", tag="deneme")
    if not sent:
        raise ApiError(409, "Bildirim gönderilemedi. Bildirim iznini kapatıp tekrar açmayı deneyin.")
    return 200, {"ok": True, "sent": sent}


def api_cron_reminders(handler, user, body, query):
    key = handler.bearer_token() or query.get("key", [""])[0]
    if not CRON_SECRET or not hmac.compare_digest(key, CRON_SECRET):
        raise ApiError(401, "Yetkisiz.")
    result = push.send_due_reminders(now_local(), now_iso())
    result["parentNotices"] = send_pending_parent_notices()
    return 200, result


def require_role(user, role: str) -> None:
    if user["role"] != role:
        raise ApiError(403, "Bu işlem için yetkin yok.")


# (yöntem, yol) -> (işleyici, giriş gerekli mi)
ROUTES = {
    ("POST", "/api/register"): (api_register, False),
    ("POST", "/api/login"): (api_login, False),
    ("POST", "/api/logout"): (api_logout, True),
    ("GET", "/api/me"): (api_me, True),
    ("GET", "/api/questions"): (api_questions, False),
    ("POST", "/api/pair/join"): (api_pair_join, True),
    ("POST", "/api/pair/new-code"): (api_pair_new_code, True),
    ("POST", "/api/pair/unlink"): (api_pair_unlink, True),
    ("POST", "/api/settings"): (api_settings, True),
    ("POST", "/api/checkin"): (api_checkin, True),
    ("POST", "/api/checkin/finish"): (api_checkin_finish, True),
    ("GET", "/api/student/today"): (api_student_today, True),
    ("POST", "/api/student/reminder-seen"): (api_student_reminder_seen, True),
    ("GET", "/api/student/history"): (api_student_history, True),
    ("GET", "/api/parent/today"): (api_parent_today, True),
    ("POST", "/api/parent/remind"): (api_parent_remind, True),
    ("POST", "/api/parent/feedback"): (api_parent_feedback, True),
    ("GET", "/api/parent/history"): (api_parent_history, True),
    ("GET", "/api/admin/export.csv"): (api_admin_export, False),
    ("GET", "/api/push/config"): (api_push_config, False),
    ("POST", "/api/push/subscribe"): (api_push_subscribe, True),
    ("POST", "/api/push/unsubscribe"): (api_push_unsubscribe, True),
    ("POST", "/api/push/test"): (api_push_test, True),
    ("GET", "/api/cron/reminders"): (api_cron_reminders, False),
}

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": (
        "default-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; "
        "manifest-src 'self'; worker-src 'self'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
    ),
}


class Handler(BaseHTTPRequestHandler):
    server_version = "denge"
    sys_version = ""

    def log_message(self, fmt, *args):  # noqa: N802
        log.info("%s %s", self.address_string(), fmt % args)

    # --- yanıt yardımcıları
    def send_json(self, status: int, payload) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for k, v in SECURITY_HEADERS.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def client_ip(self) -> str:
        if TRUST_PROXY:
            real = self.headers.get("X-Real-IP") or self.headers.get("X-Forwarded-For", "").split(",")[0]
            if real.strip():
                return real.strip()[:64]
        return self.client_address[0] if self.client_address else "?"

    def bearer_token(self) -> str:
        auth = self.headers.get("Authorization", "")
        return auth[7:].strip() if auth.startswith("Bearer ") else ""

    def current_user(self):
        token = self.bearer_token()
        if not token:
            return None
        with db.connection() as conn:
            return conn.execute(
                "SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash = ?",
                (token_hash(token),),
            ).fetchone()

    def read_json(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            raise ApiError(413, "İstek çok büyük.")
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ApiError(400, "İstek okunamadı.") from exc
        if not isinstance(data, dict):
            raise ApiError(400, "İstek okunamadı.")
        return data

    # --- yönlendirme
    def api_path(self):
        """Vercel yeniden yazmasında (/api/index?__p=...) asıl yolu geri kurar."""
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)
        if path in ("/api", "/api/index", "/api/index.py") and "__p" in query:
            path = "/api/" + query.pop("__p")[0].lstrip("/")
        return path, query

    def handle_api(self, method: str) -> None:
        path, query = self.api_path()
        route = ROUTES.get((method, path))
        try:
            ensure_db()
            if not route:
                if any(p == path for (_, p) in ROUTES):
                    raise ApiError(405, "Bu yöntem desteklenmiyor.")
                raise ApiError(404, "Bulunamadı.")
            func, needs_auth = route
            body = self.read_json() if method == "POST" else {}
            user = self.current_user()
            if needs_auth and not user:
                raise ApiError(401, "Oturumun sona ermiş. Lütfen tekrar giriş yap.")
            status, payload = func(self, user, body, query)
            if isinstance(payload, tuple):  # dosya indirme
                ctype, data, filename = payload
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
                return
            self.send_json(status, payload)
        except ApiError as exc:
            self.send_json(exc.status, {"error": exc.message})
        except Exception:  # noqa: BLE001
            log.exception("Beklenmeyen hata: %s %s", method, path)
            self.send_json(500, {"error": "Beklenmeyen bir hata oluştu. Lütfen tekrar deneyin."})

    def serve_static(self) -> None:
        parsed = urlparse(self.path)
        rel = parsed.path.lstrip("/") or "index.html"
        full = os.path.normpath(os.path.join(WEB_DIR, rel))
        if not full.startswith(os.path.normpath(WEB_DIR) + os.sep) and full != os.path.normpath(WEB_DIR):
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        if not os.path.isfile(full):
            # Uzantısız yollar tek sayfa uygulamaya düşer
            if "." in os.path.basename(rel):
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            full = os.path.join(WEB_DIR, "index.html")
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/manifest+json", "application/json", "image/svg+xml"):
            ctype += "; charset=utf-8"
        with open(full, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        name = os.path.basename(full)
        if full.endswith(".png"):
            self.send_header("Cache-Control", "public, max-age=86400")
        else:
            # Güncellemeler hemen görünsün; tarayıcı her seferinde sunucuya sorar
            self.send_header("Cache-Control", "no-cache")
        if name == "sw.js":
            self.send_header("Service-Worker-Allowed", "/")
        for k, v in SECURITY_HEADERS.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_GET(self):  # noqa: N802
        if self.path.startswith("/api/"):
            self.handle_api("GET")
        else:
            self.serve_static()

    def do_HEAD(self):  # noqa: N802
        if self.path.startswith("/api/"):
            self.send_json(405, {"error": "Bu yöntem desteklenmiyor."})
        else:
            self.serve_static()

    def do_POST(self):  # noqa: N802
        if self.path.startswith("/api/"):
            self.handle_api("POST")
        else:
            self.send_error(HTTPStatus.METHOD_NOT_ALLOWED)


def ensure_db() -> None:
    """Sunucusuz ortamda veritabanı ilk istekte hazırlanır (DATABASE_URL ile)."""
    if not db.is_ready():
        db.init(os.environ.get("DENGE_DB") or os.path.join("/tmp", "denge.db"))


def start_reminder_loop(stop: threading.Event | None = None) -> threading.Thread:
    """Yerel sunucu için: her dakika akşam hatırlatmalarını kontrol eder (Vercel'de cron yapar)."""
    stop = stop or threading.Event()

    def loop():
        while not stop.is_set():
            try:
                push.send_due_reminders(now_local(), now_iso())
                send_pending_parent_notices()
            except Exception:  # noqa: BLE001
                log.exception("Hatırlatma kontrolü başarısız")
            stop.wait(push.next_check_after(now_local()))

    t = threading.Thread(target=loop, daemon=True, name="hatirlatma")
    t.start()
    return t


def make_server(host: str, port: int, db_path: str | None) -> ThreadingHTTPServer:
    db.init(db_path)
    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    return server
