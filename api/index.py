"""Vercel giriş noktası: tüm /api/* istekleri buraya yönlendirilir (bkz. vercel.json).

Veritabanı: Vercel ortam değişkenlerindeki DATABASE_URL (Neon PostgreSQL).
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server.app import Handler  # noqa: E402


class handler(Handler):  # noqa: N801 - Vercel bu adı arar
    pass
