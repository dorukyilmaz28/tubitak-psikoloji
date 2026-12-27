"""Telefon bildirimleri için VAPID anahtar çifti üretir.

    python tools/make_vapid.py

Çıktıdaki iki satırı Vercel > Project > Settings > Environment Variables bölümüne ekleyin
(yerelde denemek için aynı değerleri ortam değişkeni olarak tanımlayın).
Anahtarları bir kez üretin: değiştirirseniz mevcut bildirim abonelikleri geçersiz olur.
ÖZEL anahtarı (VAPID_PRIVATE_KEY) kimseyle paylaşmayın ve kodun içine yazmayın.
"""

import base64

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def main() -> None:
    key = ec.generate_private_key(ec.SECP256R1())
    private_raw = key.private_numbers().private_value.to_bytes(32, "big")
    public_raw = key.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    print(f"VAPID_PUBLIC_KEY={b64url(public_raw)}")
    print(f"VAPID_PRIVATE_KEY={b64url(private_raw)}")


if __name__ == "__main__":
    main()
