"""Veritabanı katmanı: yerelde SQLite, yayında PostgreSQL (Neon).

- DATABASE_URL (veya POSTGRES_URL) tanımlıysa PostgreSQL kullanılır (pg8000 sürücüsü).
- Tanımlı değilse verilen dosya yolundaki SQLite veritabanı kullanılır.

Uygulama kodu her iki durumda da aynı arayüzü kullanır:
    with db.connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (1,)).fetchone()
        row["name"]
Satırlar her zaman sözlük (dict) olarak döner; parametre işareti her zaman `?` dir.
"""

from __future__ import annotations

import os
import sqlite3
import ssl
import threading
import time
from contextlib import contextmanager
from urllib.parse import parse_qs, unquote, urlparse

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    role TEXT NOT NULL CHECK (role IN ('ogrenci', 'veli')),
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    pw_hash TEXT NOT NULL,
    pw_salt TEXT NOT NULL,
    participant_code TEXT NOT NULL UNIQUE,
    reminder_time TEXT NOT NULL DEFAULT '19:00',
    reminders_on INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pairs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    parent_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    student_id INTEGER UNIQUE REFERENCES users(id) ON DELETE SET NULL,
    code TEXT UNIQUE,
    created_at TEXT NOT NULL,
    paired_at TEXT
);

CREATE TABLE IF NOT EXISTS checkins (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    day TEXT NOT NULL,
    answers_json TEXT NOT NULL,
    values_json TEXT NOT NULL,
    score INTEGER NOT NULL,
    level TEXT NOT NULL,
    areas_json TEXT NOT NULL,
    comparison TEXT NOT NULL,
    risk INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    UNIQUE (student_id, day)
);

CREATE TABLE IF NOT EXISTS recommendations (
    checkin_id INTEGER PRIMARY KEY REFERENCES checkins(id) ON DELETE CASCADE,
    rec_json TEXT NOT NULL,
    source TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    parent_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    day TEXT NOT NULL,
    value TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (parent_id, day)
);

CREATE TABLE IF NOT EXISTS reminders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    day TEXT NOT NULL,
    seen INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    UNIQUE (student_id, day)
);

CREATE TABLE IF NOT EXISTS push_subs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    endpoint TEXT NOT NULL UNIQUE,
    p256dh TEXT NOT NULL,
    auth TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS push_log (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    day TEXT NOT NULL,
    kind TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (user_id, day, kind)
);

CREATE TABLE IF NOT EXISTS rate_hits (
    bucket TEXT NOT NULL,
    ts DOUBLE PRECISION NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_checkins_student_day ON checkins(student_id, day);
CREATE INDEX IF NOT EXISTS idx_push_subs_user ON push_subs(user_id);
CREATE INDEX IF NOT EXISTS idx_rate_hits ON rate_hits(bucket, ts);
"""

_init_lock = threading.Lock()
_sqlite_path: str | None = None
_pg_params: dict | None = None

# Bu süreden uzun boşta kalan PostgreSQL bağlantısı kullanılmadan önce yoklanır
PG_IDLE_CHECK_SECONDS = 30


def database_url() -> str:
    return os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL") or ""


def is_postgres() -> bool:
    return _pg_params is not None


def is_ready() -> bool:
    return _pg_params is not None or _sqlite_path is not None


# ---------------------------------------------------------------- SQL çevirisi

def pg_schema() -> list[str]:
    sql = SCHEMA.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")
    return [s.strip() for s in sql.split(";") if s.strip()]


def pg_sql(sql: str) -> str:
    # pg8000 "format" parametre stilini kullanır: ? -> %s, düz % -> %%
    return sql.replace("%", "%%").replace("?", "%s")


def parse_pg_url(url: str) -> dict:
    u = urlparse(url)
    if u.scheme not in ("postgres", "postgresql"):
        raise ValueError("DATABASE_URL postgres:// veya postgresql:// ile başlamalı.")
    query = parse_qs(u.query)
    sslmode = (query.get("sslmode") or ["require"])[0]
    params = {
        "user": unquote(u.username or ""),
        "password": unquote(u.password or ""),
        "host": u.hostname or "localhost",
        "port": u.port or 5432,
        "database": unquote((u.path or "/").lstrip("/")) or "postgres",
        "timeout": 15,
    }
    if sslmode != "disable":
        params["ssl_context"] = ssl.create_default_context()
    return params


# ---------------------------------------------------------------- bağlantılar

class Cursor:
    def __init__(self, raw, pg: bool):
        self.raw = raw
        self.pg = pg

    def _row(self, values):
        if values is None:
            return None
        if self.pg:
            names = [d[0] for d in self.raw.description]
            return dict(zip(names, values))
        return values  # sqlite: row_factory zaten dict üretir

    def fetchone(self):
        if self.raw.description is None:
            return None
        return self._row(self.raw.fetchone())

    def fetchall(self):
        if self.raw.description is None:
            return []
        return [self._row(v) for v in self.raw.fetchall()]

    @property
    def rowcount(self) -> int:
        return self.raw.rowcount


class Connection:
    def __init__(self, raw, pg: bool):
        self.raw = raw
        self.pg = pg

    def execute(self, sql: str, params=()):
        cur = self.raw.cursor()
        cur.execute(pg_sql(sql) if self.pg else sql, tuple(params))
        return Cursor(cur, self.pg)


def _dict_factory(cursor, row):
    return {d[0]: row[i] for i, d in enumerate(cursor.description)}


def _sqlite_connect() -> sqlite3.Connection:
    conn = sqlite3.connect(_sqlite_path, timeout=15)
    conn.row_factory = _dict_factory
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _pg_connect():
    import pg8000.dbapi  # yalnızca PostgreSQL kullanılırken gerekir

    return pg8000.dbapi.connect(**_pg_params)


def init(path: str | None = None, url: str | None = None) -> None:
    """Veritabanını hazırlar ve tabloları (yoksa) oluşturur."""
    global _sqlite_path, _pg_params
    url = url if url is not None else database_url()
    with _init_lock:
        close_all()
        if url:
            _pg_params = parse_pg_url(url)
            _sqlite_path = None
            conn = _pg_connect()
            try:
                cur = conn.cursor()
                # Aynı anda başlayan birden fazla sunucu örneği şemayı çakışmadan kursun
                cur.execute("SELECT pg_advisory_xact_lock(220404)")
                for stmt in pg_schema():
                    cur.execute(stmt)
                conn.commit()
            finally:
                conn.close()
            return
        if not path:
            raise RuntimeError("SQLite dosya yolu veya DATABASE_URL gerekli.")
        folder = os.path.dirname(os.path.abspath(path))
        os.makedirs(folder, exist_ok=True)
        _pg_params = None
        _sqlite_path = path
        conn = _sqlite_connect()
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript(SCHEMA)
            conn.commit()
        finally:
            conn.close()


_pool: list = []          # boştaki PostgreSQL bağlantıları: (bağlantı, son kullanım zamanı)
_pool_lock = threading.Lock()
POOL_MAX_IDLE = 5


def _close_quietly(conn) -> None:
    try:
        conn.close()
    except Exception:  # noqa: BLE001
        pass


def _pg_acquire():
    """Havuzdan bir bağlantı alır; uzun süre boşta kalmışsa önce yoklar, kopuksa yenisini açar."""
    while True:
        with _pool_lock:
            item = _pool.pop() if _pool else None
        if item is None:
            return _pg_connect()
        conn, last = item
        if time.monotonic() - last <= PG_IDLE_CHECK_SECONDS:
            return conn
        try:
            cur = conn.cursor()
            cur.execute("SELECT 1")
            cur.fetchall()
            conn.commit()
            return conn
        except Exception:  # noqa: BLE001 - bağlantı kopmuş, sıradakini dene
            _close_quietly(conn)


def _pg_release(conn, healthy: bool) -> None:
    if not healthy:
        _close_quietly(conn)
        return
    with _pool_lock:
        if len(_pool) < POOL_MAX_IDLE:
            _pool.append((conn, time.monotonic()))
            return
    _close_quietly(conn)


def close_all() -> None:
    """Havuzdaki bağlantıları kapatır (testler ve kapanış için)."""
    with _pool_lock:
        items = list(_pool)
        _pool.clear()
    for conn, _ in items:
        _close_quietly(conn)


@contextmanager
def connection():
    if _pg_params is not None:
        raw = _pg_acquire()
        healthy = True
        try:
            yield Connection(raw, True)
            raw.commit()
        except Exception:
            try:
                raw.rollback()
            except Exception:  # noqa: BLE001 - bağlantı kopmuşsa havuza geri koyma
                healthy = False
            raise
        finally:
            _pg_release(raw, healthy)
        return

    if _sqlite_path is None:
        raise RuntimeError("Veritabanı başlatılmadı.")
    raw = _sqlite_connect()
    try:
        yield Connection(raw, False)
        raw.commit()
    except Exception:
        raw.rollback()
        raise
    finally:
        raw.close()
