"""İsteğe bağlı yapay zekâ kişiselleştirmesi (Claude API).

- ANTHROPIC_API_KEY tanımlı değilse veya `anthropic` paketi kurulu değilse hiçbir şey yapmaz.
- Yapay zekâya öğrencinin cevapları ve kimlik bilgileri GÖNDERİLMEZ; yalnızca seviye,
  öne çıkan alanlar, kişisel karşılaştırma ve havuzdan seçilen öneriler gönderilir.
- Her türlü hatada None döner; çağıran taraf kural tabanlı öneriyi kullanmaya devam eder.
"""

from __future__ import annotations

import json
import logging
import os

log = logging.getLogger("denge.ai")

MODEL = os.environ.get("DENGE_MODEL", "claude-opus-5-6")
EFFORT = os.environ.get("DENGE_EFFORT", "low")

SYSTEM_PROMPT = """Sen lise öğrencilerinin velilerine destek olan bir uygulamanın öneri yazarısın.
Görevin: verilen öneri taslağını, o günkü duruma uygun, sıcak, kısa ve uygulanabilir bir Türkçe ile yeniden yazmak.

Kurallar:
- Taslaktaki önerilerin anlamından ve psikolojik ilkelerinden (özerklik desteği, duygu koçluğu, psikolojik kontrolden kaçınma) ayrılma. Yeni tavsiye türü ekleme.
- Teşhis koyma, tıbbi veya psikolojik tedavi önerme, ilaç veya hastalık adı kullanma.
- Çocuğu suçlayan, veliyi suçlayan veya korkutan ifade kullanma.
- Veliye "siz" diye hitap et. Sohbet cümlesi çocuğa "sen" diye hitap eden, doğal bir cümle olsun.
- "yap" için 2 veya 3, "kacin" için 1 veya 2 madde yaz. Her madde en fazla 160 karakter olsun.
- Sohbet cümlesi en fazla 160 karakter olsun.

Ayrıca "ogrenci" alanına öğrencinin kendisine "sen" diye hitap eden 1-2 cümlelik kısa bir destek notu yaz (en fazla 200 karakter):
- Hissettiğini normal ve anlaşılır kabul et; "stres yapma", "abartma" gibi küçümseyen ifadeler kullanma.
- Baskı seviyesini, puanı veya not/başarı karşılaştırmasını yazma. Verilen öğrenci önerilerinden birine nazikçe değinebilirsin.
- Sıcak, sakin ve gerçekçi ol; emoji kullanma, abartılı övgü yapma.
"""

SCHEMA = {
    "type": "object",
    "properties": {
        "yap": {"type": "array", "items": {"type": "string"}},
        "kacin": {"type": "array", "items": {"type": "string"}},
        "cumle": {"type": "string"},
        "ogrenci": {"type": "string"},
    },
    "required": ["yap", "kacin", "cumle", "ogrenci"],
    "additionalProperties": False,
}

LEVEL_TEXT = {"dusuk": "düşük", "orta": "orta", "yuksek": "yüksek", "cok_yuksek": "çok yüksek"}
COMPARISON_TEXT = {
    "yuksek": "Bugünkü baskı öğrencinin kendi ortalamasından belirgin şekilde yüksek.",
    "dusuk": "Bugünkü baskı öğrencinin kendi ortalamasından daha düşük.",
    "normal": "Bugünkü baskı öğrencinin her zamanki aralığında.",
    "yetersiz": "Karşılaştırma için henüz yeterli geçmiş veri yok.",
}


def is_enabled() -> bool:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return False
    try:
        import anthropic  # noqa: F401
    except ImportError:
        return False
    return True


def _clean(text: str, limit: int = 220) -> str:
    text = " ".join(str(text).split())
    return text[:limit].strip()


def _validate(data) -> dict | None:
    if not isinstance(data, dict):
        return None
    yap = [_clean(x) for x in data.get("yap", []) if isinstance(x, str) and x.strip()]
    kacin = [_clean(x) for x in data.get("kacin", []) if isinstance(x, str) and x.strip()]
    cumle = _clean(data.get("cumle", "")) if isinstance(data.get("cumle"), str) else ""
    if not (2 <= len(yap) <= 3 and 1 <= len(kacin) <= 2 and cumle):
        return None
    rec = {"yap": yap, "kacin": kacin, "cumle": cumle, "kaynak": "ai"}
    ogrenci = data.get("ogrenci")
    if isinstance(ogrenci, str) and ogrenci.strip():
        rec["ogrenci"] = _clean(ogrenci, 240)  # öğrenciye kısa destek notu (veliye gösterilmez)
    return rec


def _extract_text(response) -> str | None:
    if getattr(response, "stop_reason", None) != "end_turn":
        log.warning("AI yanıtı kullanılmadı, stop_reason=%s", getattr(response, "stop_reason", None))
        return None
    parts = [b.text for b in response.content if getattr(b, "type", None) == "text"]
    return "".join(parts) if parts else None


def personalize(level: str, area_labels: list[str], comparison: str, draft: dict,
                student_tips: list[str] | None = None) -> dict | None:
    """Taslak öneriyi Claude ile kişiselleştirir. Başarısız olursa None döner."""
    if not is_enabled():
        return None
    try:
        import anthropic
    except ImportError:
        return None

    user_content = json.dumps(
        {
            "baski_seviyesi": LEVEL_TEXT.get(level, level),
            "one_cikan_alanlar": area_labels,
            "kisisel_karsilastirma": COMPARISON_TEXT.get(comparison, ""),
            "taslak": {"yap": draft["yap"], "kacin": draft["kacin"], "cumle": draft["cumle"]},
            "ogrenci_onerileri": list(student_tips or []),
        },
        ensure_ascii=False,
    )
    messages = [{"role": "user", "content": "Bugünkü durum ve öneri taslağı:\n" + user_content}]
    output_config = {"effort": EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}}

    client = anthropic.Anthropic(timeout=40.0, max_retries=1)
    response = None
    try:
        # Güvenlik sınıflandırıcısı reddederse sunucu tarafında yedek modele geçiş
        response = client.beta.messages.create(
            model=MODEL,
            max_tokens=4000,
            system=SYSTEM_PROMPT,
            messages=messages,
            output_config=output_config,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
    except Exception as exc:  # noqa: BLE001 - yedek isteğe geç
        log.info("Yedek modelli istek başarısız (%s); düz istek deneniyor.", type(exc).__name__)
        try:
            response = client.messages.create(
                model=MODEL,
                max_tokens=4000,
                system=SYSTEM_PROMPT,
                messages=messages,
                output_config=output_config,
            )
        except Exception as exc2:  # noqa: BLE001
            log.warning("AI isteği başarısız: %s", exc2)
            return None

    text = _extract_text(response)
    if not text:
        return None
    try:
        return _validate(json.loads(text))
    except (json.JSONDecodeError, TypeError):
        log.warning("AI yanıtı JSON değil.")
        return None
