"""denge sunucusunu başlatır.

    python run.py                 -> http://localhost:8000
    python run.py --port 8080 --host 0.0.0.0

Ortam değişkenleri (isteğe bağlı): bkz. README.md
"""

import argparse
import logging
import os
import sys

from server import ai, db, push
from server.app import make_server, start_reminder_loop


def main() -> None:
    parser = argparse.ArgumentParser(description="denge sunucusu")
    parser.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")))
    parser.add_argument("--db", default=os.environ.get("DENGE_DB", os.path.join("data", "denge.db")))
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    server = make_server(args.host, args.port, args.db)
    print(f"denge çalışıyor: http://{'localhost' if args.host in ('127.0.0.1', '0.0.0.0') else args.host}:{args.port}")
    print("Veritabanı:", "PostgreSQL (DATABASE_URL)" if db.is_postgres() else f"SQLite ({args.db})")
    print("Yapay zekâ önerileri:", "AÇIK" if ai.is_enabled() else "KAPALI (kural tabanlı öneriler kullanılıyor)")
    print("Telefon bildirimleri:", "AÇIK" if push.is_enabled() else "KAPALI (VAPID anahtarları yok, bkz. tools/make_vapid.py)")
    if push.is_enabled():
        start_reminder_loop()
    sys.stdout.flush()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
