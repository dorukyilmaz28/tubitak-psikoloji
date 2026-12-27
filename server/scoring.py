"""Günlük check-in soruları ve akademik baskı puanlaması.

Ayrıntılı gerekçe: docs/02-psikolojik-temel.md
Puan kural tabanlıdır; yapay zekâ puan vermez.
"""

from __future__ import annotations

import math

# Her seçenek: (değer, etiket, baskı değeri 0..1)
QUESTIONS = [
    {
        "id": "mood",
        "dimension": "Duygu",
        "icon": "sparkle",
        "title": "Bugün nasıl hissediyorsun?",
        "hint": "Şu anki ruh hâline en yakın yüzü seç.",
        "type": "emoji",
        "weight": 0.15,
        "options": [
            {"value": 1, "label": "Çok kötü", "stress": 1.0},
            {"value": 2, "label": "Kötü", "stress": 0.75},
            {"value": 3, "label": "Orta", "stress": 0.5},
            {"value": 4, "label": "İyi", "stress": 0.25},
            {"value": 5, "label": "Çok iyi", "stress": 0.0},
        ],
    },
    {
        "id": "exam",
        "dimension": "Sınav",
        "icon": "book",
        "title": "Yaklaşan sınavın var mı?",
        "hint": "Sıradaki sınavını düşün ve bir seçenek işaretle.",
        "type": "choice",
        "weight": 0.10,
        "options": [
            {"value": "yarin", "label": "Evet, yarın", "stress": 1.0},
            {"value": "bu_hafta", "label": "Evet, bu hafta", "stress": 0.6},
            {"value": "yok", "label": "Hayır, yakında yok", "stress": 0.0},
        ],
    },
    {
        "id": "workload",
        "dimension": "Ödev yükü",
        "icon": "sun",
        "title": "Bugünkü ödev ve ders yükün ne kadar?",
        "hint": "Bugünkü yükünü en iyi anlatan seviyeye dokun.",
        "type": "bars",
        "weight": 0.15,
        "options": [
            {"value": 1, "label": "Az", "stress": 0.0},
            {"value": 2, "label": "Orta", "stress": 0.33},
            {"value": 3, "label": "Fazla", "stress": 0.67},
            {"value": 4, "label": "Çok fazla", "stress": 1.0},
        ],
    },
    {
        "id": "grades",
        "dimension": "Not kaygısı",
        "icon": "chart",
        "title": "Notların ya da sınav sonuçların seni bugün ne kadar düşündürdü?",
        "hint": "1 hiç, 5 çok demek.",
        "type": "scale",
        "weight": 0.15,
        "options": [
            {"value": 1, "label": "Hiç", "stress": 0.0},
            {"value": 2, "label": "Az", "stress": 0.25},
            {"value": 3, "label": "Biraz", "stress": 0.5},
            {"value": 4, "label": "Epey", "stress": 0.75},
            {"value": 5, "label": "Çok", "stress": 1.0},
        ],
    },
    {
        "id": "self",
        "dimension": "Kendinden beklenti",
        "icon": "target",
        "title": "Bugün kendine ne kadar yüklendin?",
        "hint": "Kendinden beklentin seni ne kadar zorladı?",
        "type": "scale",
        "weight": 0.12,
        "options": [
            {"value": 1, "label": "Hiç", "stress": 0.0},
            {"value": 2, "label": "Az", "stress": 0.25},
            {"value": 3, "label": "Biraz", "stress": 0.5},
            {"value": 4, "label": "Epey", "stress": 0.75},
            {"value": 5, "label": "Çok", "stress": 1.0},
        ],
    },
    {
        "id": "family",
        "dimension": "Aile beklentisi",
        "icon": "home",
        "title": "Ailenden gelen beklentiyi bugün ne kadar hissettin?",
        "hint": "Cevapların veline gösterilmez, içinden geldiği gibi seç.",
        "type": "scale",
        "weight": 0.13,
        "options": [
            {"value": 1, "label": "Hiç", "stress": 0.0},
            {"value": 2, "label": "Az", "stress": 0.25},
            {"value": 3, "label": "Biraz", "stress": 0.5},
            {"value": 4, "label": "Epey", "stress": 0.75},
            {"value": 5, "label": "Çok", "stress": 1.0},
        ],
    },
    {
        "id": "sleep",
        "dimension": "Uyku",
        "icon": "moon",
        "title": "Dün gece nasıl uyudun?",
        "hint": "Dün geceki uykunu düşün.",
        "type": "choice",
        "weight": 0.08,
        "options": [
            {"value": "dinlenmis", "label": "Dinlenmiş uyandım", "stress": 0.0},
            {"value": "idare", "label": "İdare eder", "stress": 0.5},
            {"value": "yorgun", "label": "Yorgun uyandım", "stress": 1.0},
        ],
    },
    {
        "id": "hope",
        "dimension": "Moral",
        "icon": "heart",
        "title": "Bugün “hiçbir şey yolunda gitmeyecek” gibi hissettiğin oldu mu?",
        "hint": "Dürüst cevabın sana daha iyi destek olmamızı sağlar.",
        "type": "choice",
        "weight": 0.12,
        "options": [
            {"value": "hic", "label": "Hiç", "stress": 0.0},
            {"value": "biraz", "label": "Biraz", "stress": 0.33},
            {"value": "oldukca", "label": "Oldukça", "stress": 0.67},
            {"value": "cok", "label": "Çok", "stress": 1.0},
        ],
    },
    {
        "id": "family_yesterday",
        "dimension": "Dün",
        "icon": "chat",
        "title": "Dün ailen sana nasıl yaklaştı?",
        "hint": "Bu soru puanına eklenmez; istersen atlayabilirsin.",
        "type": "choice",
        "weight": 0.0,
        "optional": True,
        "options": [
            {"value": "destekleyici", "label": "Destekleyici", "stress": None},
            {"value": "normal", "label": "Normal", "stress": None},
            {"value": "baskili", "label": "Baskılı", "stress": None},
            {"value": "konusmadik", "label": "Pek konuşmadık", "stress": None},
        ],
    },
]

QUESTION_BY_ID = {q["id"]: q for q in QUESTIONS}
SCORED_IDS = [q["id"] for q in QUESTIONS if q["weight"] > 0]

# Veliye gösterilecek alan adları ("umutsuzluk/moral" bilinçli olarak gösterilmez)
AREA_LABELS = {
    "exam": "sınav",
    "workload": "ödev yükü",
    "grades": "not kaygısı",
    "self": "kendinden beklenti",
    "family": "aileden algılanan beklenti",
    "sleep": "uyku ve yorgunluk",
    "mood": "duygu durumu",
}

LEVELS = [
    # (alt sınır, anahtar, etiket)
    (75, "cok_yuksek", "Çok yüksek"),
    (55, "yuksek", "Yüksek"),
    (30, "orta", "Orta"),
    (0, "dusuk", "Düşük"),
]
LEVEL_LABELS = {key: label for _, key, label in LEVELS}


class AnswerError(ValueError):
    pass


def validate_answers(raw: dict) -> dict:
    """Gelen cevapları doğrular; yalnızca tanımlı soru ve seçenekleri kabul eder."""
    if not isinstance(raw, dict):
        raise AnswerError("Cevaplar okunamadı.")
    clean = {}
    for q in QUESTIONS:
        val = raw.get(q["id"])
        if val is None or val == "":
            if q.get("optional"):
                continue
            raise AnswerError(f"Lütfen şu soruyu cevapla: {q['title']}")
        allowed = {opt["value"] for opt in q["options"]}
        # Sayısal seçenekler JSON'dan metin gelebilir
        if val not in allowed:
            try:
                as_int = int(val)
            except (TypeError, ValueError):
                as_int = None
            if as_int in allowed:
                val = as_int
            else:
                raise AnswerError(f"Geçersiz cevap: {q['title']}")
        clean[q["id"]] = val
    return clean


def stress_values(answers: dict) -> dict:
    values = {}
    for qid in SCORED_IDS:
        q = QUESTION_BY_ID[qid]
        for opt in q["options"]:
            if opt["value"] == answers[qid]:
                values[qid] = float(opt["stress"])
                break
    return values


def level_for(score: int) -> str:
    for low, key, _ in LEVELS:
        if score >= low:
            return key
    return "dusuk"


def top_areas(values: dict, limit: int = 2) -> list[str]:
    candidates = [
        (QUESTION_BY_ID[qid]["weight"] * v, qid)
        for qid, v in values.items()
        if qid in AREA_LABELS and v >= 0.5
    ]
    candidates.sort(key=lambda t: (-t[0], SCORED_IDS.index(t[1])))
    return [qid for _, qid in candidates[:limit]]


def compare_to_baseline(score: int, previous: list[int]) -> dict:
    """Bugünkü puanı öğrencinin önceki (en çok 14) puanıyla karşılaştırır."""
    recent = previous[-14:]
    if len(recent) < 5:
        return {"status": "yetersiz", "mean": None, "count": len(recent)}
    mean = sum(recent) / len(recent)
    sd = math.sqrt(sum((x - mean) ** 2 for x in recent) / len(recent))
    threshold = max(10.0, sd)
    diff = score - mean
    if diff >= threshold:
        status = "yuksek"
    elif diff <= -threshold:
        status = "dusuk"
    else:
        status = "normal"
    return {"status": status, "mean": round(mean), "count": len(recent)}


def score_answers(answers: dict, previous_scores: list[int] | None = None) -> dict:
    values = stress_values(answers)
    total = sum(QUESTION_BY_ID[qid]["weight"] * v for qid, v in values.items())
    score = int(round(100 * total))
    score = max(0, min(100, score))
    level = level_for(score)
    hope = values.get("hope", 0.0)
    risk = hope >= 1.0 or (hope >= 0.67 and level == "cok_yuksek")
    return {
        "score": score,
        "level": level,
        "level_label": LEVEL_LABELS[level],
        "values": values,
        "areas": top_areas(values),
        "risk": bool(risk),
        "comparison": compare_to_baseline(score, previous_scores or []),
    }


def public_questions() -> list[dict]:
    """İstemciye gönderilecek soru listesi (ağırlık ve baskı değerleri olmadan)."""
    out = []
    for q in QUESTIONS:
        out.append({
            "id": q["id"],
            "dimension": q["dimension"],
            "icon": q["icon"],
            "title": q["title"],
            "hint": q["hint"],
            "type": q["type"],
            "optional": bool(q.get("optional")),
            "options": [{"value": o["value"], "label": o["label"]} for o in q["options"]],
        })
    return out
