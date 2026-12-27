"""Telefon bildirimleri (Web Push, VAPID).

Gerekenler:
- `pywebpush` paketi (requirements.txt)
- VAPID_PUBLIC_KEY ve VAPID_PRIVATE_KEY ortam değişkenleri  ->  python tools/make_vapid.py
- VAPID_SUBJECT: "mailto:..." veya "https://..." (push servisleri sorun olursa bu adrese ulaşır)

Anahtarlar tanımlı değilse bildirimler kapalıdır; uygulamanın geri kalanı etkilenmez.
Bildirim metinleri kilit ekranında görünebileceği için baskı seviyesi veya cevap içermez.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timedelta
from urllib.parse import urlparse

from . import db

log = logging.getLogger("denge.push")

VAPID_PUBLIC_KEY = os.environ.get("VAPID_PUBLIC_KEY", "").strip()
VAPID_PRIVATE_KEY = os.environ.get("VAPID_PRIVATE_KEY", "").strip()
VAPID_SUBJECT = os.environ.get("VAPID_SUBJECT", "mailto:denge-bildirim@example.com").strip()
SEND_TIMEOUT = 8.0
# Hatırlatma saati geçtikten sonra en fazla bu kadar süre içinde gönderilir (gece yarısı bildirimi olmasın)
REMINDER_WINDOW_MINUTES = 180

# Yalnızca bilinen tarayıcı push servislerine istek gönderilir (kötüye kullanıma karşı)
ALLOWED_PUSH_HOSTS = (
    "fcm.googleapis.com",
    "android.googleapis.com",
    "push.apple.com",
    "push.services.mozilla.com",
    "notify.windows.com",
)

_vapid = None


def is_enabled() -> bool:
    if not (VAPID_PUBLIC_KEY and VAPID_PRIVATE_KEY):
        return False
    try:
        import pywebpush  # noqa: F401
    except ImportError:
        return False
    return True


def _vapid_key():
    global _vapid
    if _vapid is None:
        from py_vapid import Vapid02

        _vapid = Vapid02.from_string(VAPID_PRIVATE_KEY)
    return _vapid


def endpoint_allowed(endpoint: str) -> bool:
    try:
        u = urlparse(endpoint)
    except ValueError:
        return False
    host = (u.hostname or "").lower()
    if u.scheme != "https" or not host:
        return False
    return any(host == h or host.endswith("." + h) for h in ALLOWED_PUSH_HOSTS)


def _b64url_decode(value: str) -> bytes:
    import base64

    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def keys_valid(p256dh: str, auth: str) -> bool:
    """Tarayıcının verdiği şifreleme anahtarları geçerli mi? (geçersizse bildirim hiç gönderilemez)"""
    try:
        point = _b64url_decode(p256dh)
        secret = _b64url_decode(auth)
    except (ValueError, TypeError):
        return False
    if len(point) != 65 or point[0] != 4 or len(secret) != 16:
        return False
    try:
        from cryptography.hazmat.primitives.asymmetric import ec

        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), point)
    except ImportError:
        pass  # paket yoksa bildirim zaten kapalıdır
    except ValueError:
        return False
    return True


def _send_one(sub: dict, payload: dict) -> str:
    """'ok', 'gone' (abonelik geçersiz, silinmeli) veya 'error' döner."""
    from pywebpush import WebPushException, webpush

    try:
        webpush(
            subscription_info={"endpoint": sub["endpoint"], "keys": {"p256dh": sub["p256dh"], "auth": sub["auth"]}},
            data=json.dumps(payload, ensure_ascii=False),
            vapid_private_key=_vapid_key(),
            vapid_claims={"sub": VAPID_SUBJECT},
            ttl=12 * 3600,
            timeout=SEND_TIMEOUT,
            headers={"Urgency": "normal"},
        )
        return "ok"
    except WebPushException as exc:
        status = getattr(exc.response, "status_code", None)
        if status in (404, 410):
            return "gone"
        log.warning("Bildirim gönderilemedi (%s): %s", status, exc)
        return "error"
    except ValueError:  # abonelikteki anahtar bozuk: bu abonelik hiçbir zaman çalışmaz
        log.warning("Geçersiz bildirim aboneliği siliniyor")
        return "gone"
    except Exception:  # noqa: BLE001 - ağ hatası vb.; uygulama akışını bozmasın
        log.exception("Bildirim gönderilirken beklenmeyen hata")
        return "error"


def send_to_user(user_id: int, title: str, body: str, url: str = "/", tag: str = "denge") -> int:
    """Kullanıcının tüm cihazlarına bildirim gönderir; başarılı gönderim sayısını döner."""
    if not is_enabled():
        return 0
    with db.connection() as conn:
        subs = conn.execute(
            "SELECT id, endpoint, p256dh, auth FROM push_subs WHERE user_id = ?", (user_id,)
        ).fetchall()
    payload = {"title": title, "body": body, "url": url, "tag": tag}
    sent, gone = 0, []
    for sub in subs:
        result = _send_one(sub, payload)
        if result == "ok":
            sent += 1
        elif result == "gone":
            gone.append(sub["id"])
    if gone:
        with db.connection() as conn:
            for sub_id in gone:
                conn.execute("DELETE FROM push_subs WHERE id = ?", (sub_id,))
    return sent


def has_subscriptions(user_id: int) -> bool:
    with db.connection() as conn:
        return conn.execute("SELECT 1 FROM push_subs WHERE user_id = ? LIMIT 1", (user_id,)).fetchone() is not None


def claim(user_id: int, day: str, kind: str, created_at: str) -> bool:
    """Aynı bildirimin aynı gün iki kez gitmesini önler (eşzamanlı çalışmalarda da)."""
    with db.connection() as conn:
        row = conn.execute(
            "INSERT INTO push_log (user_id, day, kind, created_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT (user_id, day, kind) DO NOTHING RETURNING user_id",
            (user_id, day, kind, created_at),
        ).fetchone()
    return row is not None


def _minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def send_due_reminders(now_local: datetime, created_at: str) -> dict:
    """Hatırlatma saati gelmiş ve bugün check-in yapmamış öğrencilere akşam bildirimi gönderir."""
    if not is_enabled():
        return {"enabled": False, "checked": 0, "sent": 0}
    day = now_local.date().isoformat()
    now_min = now_local.hour * 60 + now_local.minute
    with db.connection() as conn:
        rows = conn.execute(
            "SELECT u.id, u.reminder_time FROM users u JOIN pairs p ON p.student_id = u.id "
            "WHERE u.role = 'ogrenci' AND u.reminders_on = 1 "
            "AND EXISTS (SELECT 1 FROM push_subs s WHERE s.user_id = u.id) "
            "AND NOT EXISTS (SELECT 1 FROM checkins c WHERE c.student_id = u.id AND c.day = ?) "
            "AND NOT EXISTS (SELECT 1 FROM push_log l WHERE l.user_id = u.id AND l.day = ? AND l.kind = 'aksam')",
            (day, day),
        ).fetchall()
    sent = 0
    checked = 0
    for row in rows:
        try:
            due = _minutes(row["reminder_time"])
        except (ValueError, AttributeError):
            continue
        if not (due <= now_min <= due + REMINDER_WINDOW_MINUTES):
            continue
        checked += 1
        if not claim(row["id"], day, "aksam", created_at):
            continue
        sent += send_to_user(
            row["id"],
            "Bugün nasıl geçti?",
            "Günlük değerlendirmen seni bekliyor. 1 dakikanı alır.",
            url="/checkin",
            tag="aksam",
        )
    return {"enabled": True, "checked": checked, "sent": sent}


def next_check_after(now_local: datetime) -> float:
    """Yerel zamanlayıcı için: bir sonraki dakikanın başına kalan saniye."""
    nxt = (now_local + timedelta(minutes=1)).replace(second=0, microsecond=0)
    return max(1.0, (nxt - now_local).total_seconds())
