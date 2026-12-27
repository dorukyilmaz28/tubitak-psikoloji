"""Psikolojik dayanaklı öneri havuzu.

Dayanaklar (bkz. docs/02-psikolojik-temel.md):
- Yapabilecekleriniz: özerklik desteği (Ryan ve Deci, 2000; Grolnick ve Ryan, 1989),
  duygu koçluğu (Gottman ve ark., 1996)
- Kaçının: psikolojik kontrol (Soenens ve Vansteenkiste, 2010)
- Sohbet cümlesi: duygu koçluğu
"""

from __future__ import annotations

import hashlib

LEVEL_POOL = {
    "dusuk": {
        "yap": [
            "Bugünü fark edin ve takdir edin: “Bugün iyi görünüyorsun, buna sevindim” gibi kısa bir cümle yeterli.",
            "Okulla ilgisi olmayan küçük, keyifli bir şeyi birlikte yapmayı teklif edin (kısa bir yürüyüş, birlikte yemek hazırlamak).",
        ],
        "kacin": [
            "İyi bir günü fırsat bilip yeni görevler veya hedefler eklemekten kaçının.",
            "“Madem rahatsın, biraz daha çalış” gibi yorumlardan kaçının.",
        ],
        "cumle": [
            "Bugün seni en çok ne güldürdü?",
            "Bugün okulda iyi giden bir şey oldu mu? Merak ettim.",
        ],
    },
    "orta": {
        "yap": [
            "Önce dinleyin, çözüm önerilerini sonraya bırakın.",
            "Bugünkü işlerden tek bir öncelik seçmeyi birlikte konuşun; kararı ona bırakın.",
        ],
        "kacin": [
            "Notları ya da başkalarının performansını kıyaslamaktan kaçının.",
            "Soru yağmuruna tutmaktan kaçının; bir soru sorun ve cevabını bekleyin.",
        ],
        "cumle": [
            "Bugün seni en çok ne yordu? İstersen dinleyebilirim.",
            "Bugün sana yardımcı olabileceğim bir şey var mı, yoksa biraz dinlenmek mi istersin?",
        ],
    },
    "yuksek": {
        "yap": [
            "Bugün beklentileri bilinçli olarak azaltın; ev işlerinden veya ek sorumluluklardan muaf tutmayı düşünün.",
            "Yanında olduğunuzu söyleyin ve çalışma arasında kısa molalar vermesini destekleyin.",
            "Duygusunu adlandırmasına yardım edin: “Bugün epey gergin görünüyorsun, bu çok normal.”",
        ],
        "kacin": [
            "“Bu kadar da abartma” gibi duyguyu küçümseyen ifadelerden kaçının.",
            "Başarıyı sevgiye veya izinlere bağlayan cümlelerden (“Notun düşerse...”) kaçının.",
        ],
        "cumle": [
            "Bugün zor bir gün gibi görünüyor. Konuşmak istersen buradayım, istemezsen de sorun değil.",
            "Şu an seni en çok ne rahatlatırdı?",
        ],
    },
    "cok_yuksek": {
        "yap": [
            "Bugün başarıdan çok dinlenmeyi ve iyi hissetmeyi öncelik yapın.",
            "Sakin bir anda yanına oturun; konuşmak zorunda olmadığını, yanında olduğunuzu hissettirin.",
            "Bu yoğunluk birkaç gün sürerse okul rehber öğretmeniyle görüşmeyi düşünün.",
        ],
        "kacin": [
            "O açmadıkça bugün ders, not veya sınav konusunu açmaktan kaçının.",
            "Eleştiri, kıyaslama ve “Senin yaşındayken ben...” ile başlayan cümlelerden kaçının.",
        ],
        "cumle": [
            "Bu aralar çok yükleniyorsun gibi görünüyor. Ne olursa olsun seni seviyorum ve yanındayım.",
            "Bugün senin için ne yapabilirim?",
        ],
    },
}

AREA_POOL = {
    "exam": {
        "yap": "Sınav öncesi akşam için birlikte sakin bir plan yapın: ne zaman çalışacak, ne zaman dinlenecek, ne zaman uyuyacak.",
        "kacin": "“Bu sınav çok önemli, kötü geçerse...” gibi sonuç baskısı yaratan cümlelerden kaçının.",
        "cumle": "Sınav için kendini nasıl hissediyorsun? Hazırlanırken işine yarayacak bir şey var mı?",
    },
    "workload": {
        "yap": "Ödevleri küçük parçalara bölmesine yardım etmeyi teklif edin; hangisiyle başlayacağına o karar versin.",
        "kacin": "Ödev listesini sürekli sormaktan veya kontrol etmekten kaçının.",
        "cumle": "Bugün ödevlerden hangisi seni en çok düşündürüyor? İstersen birlikte bakabiliriz.",
    },
    "grades": {
        "yap": "Not yerine çabayı ve öğrenme sürecini konuşun: “Bu konuda neyi daha iyi anladın?”",
        "kacin": "Sohbete notu sorarak başlamaktan kaçının.",
        "cumle": "Notlar seni bugün epey düşündürmüş gibi. Notun ne olursa olsun benim için çok değerlisin.",
    },
    "self": {
        "yap": "Kendi hatalarınızdan ve nasıl toparlandığınızdan kısa bir örnek anlatın; hata yapmanın normal olduğunu gösterin.",
        "kacin": "“Daha iyisini yapabilirdin” gibi mükemmeliyetçiliği besleyen yorumlardan kaçının.",
        "cumle": "Kendine biraz fazla mı yükleniyorsun? Bir arkadaşın aynı durumda olsa ona ne söylerdin?",
    },
    "family": {
        "yap": "Beklentilerinizi sakin bir dille konuşun ve onun bu beklentiler hakkında ne hissettiğini sorun.",
        "kacin": "Bugün yeni bir beklenti veya hedef koymaktan kaçının.",
        "cumle": "Bazen senden çok şey bekliyormuşuz gibi hissedebilirsin. Böyle hissettiğin oluyor mu?",
    },
    "sleep": {
        "yap": "Bu akşam için erken ve ekransız bir uyku saatini birlikte planlayın.",
        "kacin": "Gece geç saatlere kadar çalışmasını övmekten veya beklemekten kaçının.",
        "cumle": "Bugün biraz yorgun görünüyorsun. Bu akşam erken dinlenmeye ne dersin?",
    },
    "mood": {
        "yap": "Duygusunu düzeltmeye çalışmadan önce kabul edin: “Kötü hissetmen çok anlaşılır.”",
        "kacin": "“Neşelen biraz” gibi duyguyu geçiştiren ifadelerden kaçının.",
        "cumle": "Bugün içinden neler geçiyor? Anlatmak istersen dinlerim.",
    },
}

SAFETY_RECOMMENDATION = {
    "yap": [
        "Bugün sakin bir anda yanına oturun ve yargılamadan dinleyin.",
        "Okul rehber öğretmeniyle veya bir ruh sağlığı uzmanıyla en kısa sürede görüşmeyi planlayın.",
        "Çocuğunuzu yalnız bırakmayın; ona destek olacağınızı açıkça söyleyin.",
    ],
    "kacin": [
        "Okul, not ve sınav konularını bugün tamamen bir kenara bırakın.",
        "“Abartıyorsun” veya “Geçer” gibi duyguyu küçümseyen ifadelerden kaçının.",
    ],
    "cumle": "Son zamanlarda çok zorlandığını hissediyorum. Ne olursa olsun yanındayım; birlikte birinden destek alalım mı?",
    "not": "Acil bir tehlike düşünüyorsanız 112'yi arayın. ALO 183 Sosyal Destek Hattı'na 7/24 ulaşabilirsiniz.",
}

# Öğrenciye kendi kendine yardım önerileri. Dayanaklar (bkz. docs/02-psikolojik-temel.md):
# yavaş nefes (uyarılmayı azaltır), davranışsal aktivasyon / küçük adımlar, öz-şefkat (Neff),
# bilişsel yeniden değerlendirme, uyku hijyeni ve gerektiğinde yardım isteme.
STUDENT_TIPS = {
    "dusuk": [
        "Bugün iyi gidiyor. Kendine küçük bir ödül vermeyi unutma.",
        "Bu enerjiyi sevdiğin bir şeye ayır: biraz müzik, biraz hareket.",
        "Bugün seni neyin iyi hissettirdiğini fark et; zor günlerde aynı şeye dönebilirsin.",
    ],
    "orta": [
        "Derslere dönmeden önce iki dakika mola ver. İstersen kalk, su iç ve biraz esne.",
        "Yapılacakları yaz ve önce en kısa sürecek olanı bitir; başlamak işin yarısı.",
        "Kısa bir yürüyüş ya da birkaç dakika esneme, zihnini toparlamana yardım eder.",
    ],
    "yuksek": [
        "Yavaşça 4 saniye nefes al, 6 saniyede ver. Birkaç tur yapmak bedenini sakinleştirir.",
        "Yapılacakları bir kâğıda yaz ve sadece ilkine odaklan. Hepsini aynı anda düşünmek zorunda değilsin.",
        "Kendine bir arkadaşına konuşur gibi konuş: “Zor bir gün ama elimden geleni yapıyorum.”",
    ],
    "cok_yuksek": [
        "Bugün kendine nazik davran. Her şeyi bugün bitirmek zorunda değilsin.",
        "Güvendiğin biriyle konuşmak iyi gelebilir: bir arkadaşın, ailenden biri ya da rehber öğretmenin.",
        "Birkaç dakika yavaş nefes al: 4 saniye al, 6 saniyede ver. Sadece nefesine odaklan.",
    ],
}

STUDENT_AREA_TIPS = {
    "sleep": "Bu akşam ekranı uyumadan 30 dakika önce bırakmayı dene.",
    "exam": "Sınavdan önceki akşam yeni konu yerine kısa bir tekrar yap ve erken uyu.",
    "workload": "Ödevi 25 dakikalık parçalara böl, aralarda 5 dakika mola ver.",
    "grades": "Bir not seni tanımlamaz. Bir sonraki adımda neyi farklı yapabileceğine odaklan.",
    "self": "Kendinden beklediklerini bir arkadaşından bekler miydin? Kendine de aynı anlayışı göster.",
    "family": "Hissettiklerini ailenle sakin bir anda, kısa bir cümleyle paylaşmayı deneyebilirsin.",
    "mood": "Duygunu adlandırmak (ör. “şu an gerginim”) onu biraz hafifletir. Bunu denemek ister misin?",
}

DAILY_TIPS = [
    "Güne küçük bir hedefle başla: bugün bitirmek istediğin tek bir şey seç.",
    "Ders arasında birkaç dakika pencereden dışarı bak ya da biraz yürü; zihin de mola ister.",
    "Su içmeyi ve düzenli yemeyi unutma; dikkat ve ruh hali bunlardan etkilenir.",
    "Bugün seni zorlayan bir şey olursa onu birine anlatmak yükünü hafifletebilir.",
    "Uyku, öğrendiklerinin yerleştiği zamandır. Bu akşam erken yatmayı dene.",
    "Kendini başkalarıyla değil, dünkü hâlinle karşılaştır.",
]


def _pick(items: list, seed: str):
    if not items:
        return None
    h = int(hashlib.sha256(seed.encode("utf-8")).hexdigest(), 16)
    return items[h % len(items)]


def build_recommendation(level: str, areas: list[str], risk: bool, seed: str) -> dict:
    """Havuzdan o güne özel öneri oluşturur. Aynı gün aynı tohumla aynı sonucu verir."""
    if risk:
        rec = {k: (list(v) if isinstance(v, list) else v) for k, v in SAFETY_RECOMMENDATION.items()}
        rec["kaynak"] = "guvenlik"
        return rec

    pool = LEVEL_POOL.get(level, LEVEL_POOL["orta"])
    yap = [_pick(pool["yap"], seed + ":yap")]
    kacin = [_pick(pool["kacin"], seed + ":kacin")]
    for area in areas[:2]:
        a = AREA_POOL.get(area)
        if not a:
            continue
        if a["yap"] not in yap:
            yap.append(a["yap"])
        if len(kacin) < 2 and a["kacin"] not in kacin:
            kacin.append(a["kacin"])
    if areas and areas[0] in AREA_POOL:
        cumle = AREA_POOL[areas[0]]["cumle"]
    else:
        cumle = _pick(pool["cumle"], seed + ":cumle")
    return {"yap": yap[:3], "kacin": kacin[:2], "cumle": cumle, "kaynak": "kural"}


def student_tip(level: str, areas: list[str], seed: str) -> str:
    for area in areas:
        if area in STUDENT_AREA_TIPS and level in ("orta", "yuksek"):
            return STUDENT_AREA_TIPS[area]
    return _pick(STUDENT_TIPS.get(level, STUDENT_TIPS["orta"]), seed + ":ogr")


def student_tips(level: str, areas: list[str], seed: str, limit: int = 3) -> list[str]:
    """Öğrenciye o güne uygun 2-3 kısa öneri: önce öne çıkan alanlar, sonra seviye önerileri."""
    tips: list[str] = []
    for area in areas[:2]:
        tip = STUDENT_AREA_TIPS.get(area)
        if tip and tip not in tips:
            tips.append(tip)
    pool = list(STUDENT_TIPS.get(level, STUDENT_TIPS["orta"]))
    start = int(hashlib.sha256((seed + ":ogr").encode("utf-8")).hexdigest(), 16) % len(pool)
    for i in range(len(pool)):
        tip = pool[(start + i) % len(pool)]
        if len(tips) >= limit:
            break
        if tip not in tips:
            tips.append(tip)
    return tips[:limit]


def daily_tip(seed: str) -> str:
    """Check-in öncesi ana sayfada gösterilen günün önerisi."""
    return _pick(DAILY_TIPS, seed + ":gun")
