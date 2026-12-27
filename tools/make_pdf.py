"""Kaynakları ve uygulamanın çalışmasını anlatan PDF'i üretir.

    python tools/make_pdf.py          -> docs/denge-kaynaklar-ve-uygulama.pdf

Gerekenler: reportlab (python -m pip install reportlab). Türkçe karakterler için Windows'taki Arial kullanılır.
"""

import os
import sys

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "denge-kaynaklar-ve-uygulama.pdf")

FONT_DIR = os.environ.get("WINDIR", r"C:\Windows") + r"\Fonts"
for name, file in [("Arial", "arial.ttf"), ("Arial-Bold", "arialbd.ttf"), ("Arial-Italic", "ariali.ttf"),
                   ("Arial-BoldItalic", "arialbi.ttf")]:
    path = os.path.join(FONT_DIR, file)
    if not os.path.exists(path):
        sys.exit(f"Yazı tipi bulunamadı: {path}")
    pdfmetrics.registerFont(TTFont(name, path))
pdfmetrics.registerFontFamily("Arial", normal="Arial", bold="Arial-Bold", italic="Arial-Italic",
                              boldItalic="Arial-BoldItalic")

BRAND = colors.HexColor("#246356")
BRAND_SOFT = colors.HexColor("#E3EFE8")
INK = colors.HexColor("#1D2B27")
MUTED = colors.HexColor("#4E655F")
LINE = colors.HexColor("#D5DDD8")

base = dict(fontName="Arial", textColor=INK, leading=15.5, fontSize=10.5)
S = {
    "title": ParagraphStyle("title", **{**base, "fontName": "Arial-Bold", "fontSize": 26, "leading": 31,
                                         "textColor": BRAND}),
    "subtitle": ParagraphStyle("subtitle", **{**base, "fontSize": 13, "leading": 18, "textColor": MUTED}),
    "h1": ParagraphStyle("h1", **{**base, "fontName": "Arial-Bold", "fontSize": 16, "leading": 21,
                                   "textColor": BRAND, "spaceBefore": 14, "spaceAfter": 6}),
    "h2": ParagraphStyle("h2", **{**base, "fontName": "Arial-Bold", "fontSize": 12, "leading": 16,
                                   "spaceBefore": 10, "spaceAfter": 3}),
    "body": ParagraphStyle("body", **{**base, "spaceAfter": 6}),
    "bullet": ParagraphStyle("bullet", **{**base, "leftIndent": 14, "bulletIndent": 3, "spaceAfter": 3}),
    "small": ParagraphStyle("small", **{**base, "fontSize": 9, "leading": 12.5, "textColor": MUTED}),
    "cell": ParagraphStyle("cell", **{**base, "fontSize": 9, "leading": 12}),
    "cellb": ParagraphStyle("cellb", **{**base, "fontName": "Arial-Bold", "fontSize": 9, "leading": 12}),
    "cellh": ParagraphStyle("cellh", **{**base, "fontName": "Arial-Bold", "fontSize": 9, "leading": 12,
                                         "textColor": colors.white}),
    "ref": ParagraphStyle("ref", **{**base, "fontSize": 9.5, "leading": 13.5, "leftIndent": 18,
                                     "firstLineIndent": -18, "spaceAfter": 5}),
    "center": ParagraphStyle("center", **{**base, "alignment": TA_CENTER, "textColor": MUTED, "fontSize": 9}),
}


def P(text, style="body"):
    return Paragraph(text, S[style])


def bullets(items):
    return [Paragraph(t, S["bullet"], bulletText="•") for t in items]


def box(paragraphs, bg=BRAND_SOFT):
    t = Table([[paragraphs]], colWidths=[16.4 * cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    return t


def table(rows, widths):
    data = [[Paragraph(c, S["cellh"]) for c in rows[0]]]
    for r in rows[1:]:
        data.append([Paragraph(r[0], S["cellb"])] + [Paragraph(c, S["cell"]) for c in r[1:]])
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BRAND),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F7F5")]),
        ("GRID", (0, 0), (-1, -1), 0.5, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return t


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Arial", 8.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(2.3 * cm, 1.4 * cm, "denge — Kaynaklar ve uygulamanın çalışması")
    canvas.drawRightString(A4[0] - 2.3 * cm, 1.4 * cm, f"Sayfa {doc.page}")
    canvas.setStrokeColor(LINE)
    canvas.line(2.3 * cm, 1.8 * cm, A4[0] - 2.3 * cm, 1.8 * cm)
    canvas.restoreState()


def build():
    story = []

    # ---------------------------------------------------------------- kapak
    story += [
        Spacer(1, 3.2 * cm),
        P("denge", "title"),
        Spacer(1, 4),
        P("Kaynaklar ve uygulamanın çalışması", "subtitle"),
        Spacer(1, 14),
        P("TÜBİTAK 2204-A Lise Öğrencileri Araştırma Projeleri · Psikoloji", "body"),
        P("Aralık 2026", "small"),
        Spacer(1, 1.2 * cm),
        box([
            P("<b>Bu belge ne anlatıyor?</b>", "body"),
            P("Uygulama tasarlanırken hangi bilimsel kaynaklara dayanıldığını ve her kaynağın hangi karar "
              "için kullanıldığını açıklar. Ardından uygulamanın öğrenci ve veli açısından nasıl çalıştığını "
              "teknik ayrıntıya girmeden anlatır.", "body"),
        ]),
        Spacer(1, 0.8 * cm),
        P("<b>Uygulamanın adresi:</b> tubitak-psikoloji.vercel.app", "small"),
        P("denge bir teşhis veya tedavi aracı değildir; tıbbi veya psikolojik tavsiye yerine geçmez.", "small"),
        PageBreak(),
    ]

    # ---------------------------------------------------------------- 1. amaç
    story += [
        P("1. Uygulama ne yapar?", "h1"),
        P("Lise öğrencileri sınavlar, ödevler, notlar ve beklentiler nedeniyle yoğun bir akademik baskı "
          "yaşayabilir. Bu baskı her gün aynı değildir ve veliler çoğu zaman çocuklarının o gün ne kadar "
          "zorlandığını bilemez. <b>denge</b>, öğrencinin her gün yaklaşık bir dakikalık kısa sorularla "
          "kendi akademik baskısını değerlendirmesini ve velinin de o güne uygun, bilimsel ilkelere dayanan "
          "bir destek önerisi almasını sağlar."),
        P("Uygulama bir web sitesidir ancak telefonda “ana ekrana ekle” ile kurulup normal bir uygulama gibi "
          "kullanılır. Öğrenci ve veli kendi telefonlarından ayrı hesaplarla girer ve bir kodla eşleşir."),
    ]

    # ---------------------------------------------------------------- 2. nasıl çalışır
    story += [
        P("2. Uygulama nasıl çalışır?", "h1"),
        P("2.1 Eşleşme", "h2"),
        P("Veli hesap açtığında ekranında 6 haneli bir kod görünür. Veli bu kodu paylaşır, öğrenci kendi "
          "hesabında kodu girer ve iki hesap birbirine bağlanır. Eşleşme istenildiği zaman ayarlardan "
          "kaldırılabilir."),
        P("2.2 Öğrencinin günü", "h2"),
        *bullets([
            "Öğrenci her gün dokuz kısa soru cevaplar: o anki duygu durumu, yaklaşan sınav, ödev yükü, not "
            "kaygısı, kendinden beklenti, aileden algılanan beklenti, uyku ve umut. Son soru (dün ailesinin "
            "ona nasıl yaklaştığı) isteğe bağlıdır ve puana katılmaz.",
            "Cevaplar 0–100 arası bir <b>akademik baskı puanına</b> çevrilir ve dört seviyeden biri gösterilir: "
            "Düşük, Orta, Yüksek, Çok yüksek.",
            "Bitiş ekranında öğrenciye o günkü durumuna uygun 2–3 kısa öneri (ör. ödevi küçük parçalara bölmek, "
            "erken uyumak) ve bir dakikalık yavaş nefes egzersizi sunulur.",
            "Yapay zekâ açıksa öğrenciye bir iki cümlelik kısa, sıcak bir destek notu da yazılır.",
            "İstenirse günün sonunda kendisi için not bırakabilir. Bu not yalnızca kendi telefonunda kalır.",
        ]),
        P("2.3 Velinin günü", "h2"),
        *bullets([
            "Öğrenci değerlendirmesini yaptığında velinin telefonuna bildirim gelir.",
            "Veli; günün baskı seviyesini, öne çıkan alanları (ör. sınav, ödev yükü) ve bunun öğrencinin "
            "kendi ortalamasına göre yüksek mi düşük mü olduğunu görür.",
            "Altında üç bölümlü bir öneri bulunur: <b>Yapabilecekleriniz</b>, <b>Kaçının</b> ve çocuğa "
            "söylenebilecek bir <b>sohbet cümlesi</b>.",
            "Akşam, “Bugünkü öneriyi uygulayabildiniz mi?” sorusuna Evet / Kısmen / Hayır diye cevap verir. "
            "Bu cevap araştırmada önerilerin işe yarayıp yaramadığını anlamak için kullanılır.",
            "Öğrenci değerlendirmeyi unuttuysa veli “Nazikçe hatırlat” düğmesiyle ona bildirim gönderebilir.",
        ]),
        P("2.4 Bildirimler", "h2"),
        P("Öğrenci, kendi seçtiği saatte o gün değerlendirme yapmadıysa “Günlük değerlendirmen seni "
          "bekliyor” hatırlatması alır. Her bildirim günde en fazla bir kez gider. Bildirim metinleri kilit "
          "ekranında görünebileceği için baskı seviyesi, puan veya cevap içermez."),
        P("2.5 Puanı kim hesaplıyor, yapay zekâ ne yapıyor?", "h2"),
        P("Puan, açık ve önceden belirlenmiş bir formülle hesaplanır; her soru 0–1 arasında bir değere "
          "çevrilir ve ağırlıklı toplamı alınır. <b>Puanı yapay zekâ vermez.</b> Böylece aynı cevaplar her "
          "zaman aynı sonucu verir ve sonuç açıklanabilir. Veliye gösterilen öneriler, aşağıda kaynaklarıyla "
          "anlatılan ilkelere göre önceden yazılmış bir öneri havuzundan seçilir. Yapay zekâ açıksa yalnızca "
          "bu önerilerin dilini o güne göre kişiselleştirir; yeni tür bir tavsiye eklemez, teşhis koymaz."),
        P("2.6 Zor bir gün işaretlendiğinde", "h2"),
        P("Öğrenci “Bugün hiçbir şey yolunda gitmeyecek gibi hissettiğin oldu mu?” sorusuna “Çok” derse "
          "veya baskı çok yüksekken umutsuzluğu da yüksekse uygulama bunu <b>güvenlik durumu</b> olarak "
          "kabul eder. Bu durumda yapay zekâ hiç kullanılmaz; öğrenciye ve veliye önceden hazırlanmış sabit "
          "bir destek metni gösterilir. Öğrenciye güvendiği bir yetişkinle veya rehber öğretmeniyle "
          "konuşması önerilir ve ALO 183 Sosyal Destek Hattı ile 112 bilgisi verilir. Veliye yargılamadan "
          "dinlemesi ve okul rehber öğretmeniyle görüşmesi önerilir."),
        P("2.7 Gizlilik", "h2"),
        *bullets([
            "Veli, öğrencinin tek tek cevaplarını <b>görmez</b>; yalnızca genel seviyeyi, öne çıkan alanları ve "
            "öneriyi görür. Bu, öğrencinin dürüst cevap verebilmesi için önemlidir.",
            "Yapay zekâya öğrencinin cevapları, adı veya e-postası gönderilmez; yalnızca seviye ve öne çıkan "
            "alanlar gönderilir.",
            "Araştırma verisi ad ve e-posta olmadan, yalnızca katılımcı koduyla (ör. K-7HM3P) dışa aktarılır.",
            "Şifreler açık hâlde saklanmaz.",
        ]),
    ]

    # ---------------------------------------------------------------- 3. kaynaklar
    W = [4.3 * cm, 5.4 * cm, 6.7 * cm]
    story += [
        PageBreak(),
        P("3. Kaynaklar ve neden kullanıldıkları", "h1"),
        P("Aşağıdaki tablolarda her kaynağın kısaca ne söylediği ve uygulamada hangi kararı "
          "şekillendirdiği yer alıyor. Tam künyeler 5. bölümdedir."),
        P("3.1 Akademik stres nedir, nasıl ölçülür?", "h2"),
        table([
            ["Kaynak", "Ne söylüyor?", "Uygulamada nerede kullandık?"],
            ["Lazarus ve Folkman (1984)",
             "Stres, olayın kendisinden çok kişinin o olayı nasıl değerlendirdiğine bağlıdır.",
             "Sorular nesnel durumu değil öğrencinin kendi algısını soruyor (ör. “ne kadar düşündürdü?”). "
             "Bugünkü puan, başkalarıyla değil öğrencinin kendi son 14 günlük ortalamasıyla karşılaştırılıyor."],
            ["Sun ve ark. (2011)",
             "Ergenlerde akademik stresi ölçen ölçek; çalışma baskısı, iş yükü, not kaygısı, kendinden "
             "beklenti ve umutsuzluk boyutlarını içerir.",
             "Günlük soruların konuları bu boyutlardan seçildi: ödev yükü, not kaygısı, kendinden beklenti, "
             "aileden beklenti ve umut."],
            ["Pascoe ve ark. (2020)",
             "Okul döneminde stresin başarıyı, uykuyu ve ruh sağlığını olumsuz etkilediğini özetler.",
             "Projenin gerekçesi: akademik baskıyı erken fark etmek ve aile desteğini güçlendirmek."],
            ["Luthar ve ark. (2020)",
             "Yüksek başarı beklentisi olan ortamlarda ergenlerde stres ve kaygı riskinin arttığını gösterir.",
             "“Aileden gelen beklentiyi ne kadar hissettin?” sorusu ve veliye beklentiyi azaltmaya yönelik "
             "öneriler."],
            ["Owens ve Adolescent Sleep Working Group (2014)",
             "Ergenlerde yetersiz uykunun duygu durumu ve öğrenme üzerindeki etkilerini özetler.",
             "Uyku sorusu; yorgunluk öne çıktığında “erken ve ekransız uyku” önerileri."],
            ["Beck ve ark. (1974)",
             "Umutsuzluk, ciddi zorlanmanın önemli bir göstergesidir.",
             "Umut sorusu, güvenlik durumunu belirleyen işaret olarak kullanıldı. Doğrudan intihar sorusu "
             "sorulmadı; yüksek umutsuzlukta sabit destek metni ve yardım hatları gösteriliyor."],
            ["Bolger ve ark. (2003); Shiffman ve ark. (2008)",
             "Günlük ve anlık ölçüm yöntemleri, duyguları ve stresi geçmişe dönük anketlerden daha doğru "
             "yakalar.",
             "Uzun bir anket yerine her gün bir dakikalık kısa değerlendirme yapıldı."],
        ], W),
        Spacer(1, 6),
        P("3.2 Veliye öneriler: hangi ebeveyn davranışı işe yarar?", "h2"),
        table([
            ["Kaynak", "Ne söylüyor?", "Uygulamada nerede kullandık?"],
            ["Ryan ve Deci (2000); Grolnick ve Ryan (1989)",
             "Özerkliği desteklenen çocukların içten gelen motivasyonu ve okul uyumu daha yüksektir.",
             "“Yapabilecekleriniz” önerileri seçim sunmayı ve kararı çocuğa bırakmayı içerir (ör. “hangisiyle "
             "başlayacağına o karar versin”)."],
            ["Soenens ve Vansteenkiste (2010)",
             "Suçluluk hissettirme, sevgiyi başarıya bağlama ve kıyaslama gibi psikolojik kontrol "
             "davranışları ergenlere zarar verir.",
             "“Kaçının” maddeleri bu davranışlardan oluşur (ör. not kıyaslamak, “Notun düşerse…” gibi "
             "cümleler)."],
            ["Gottman ve ark. (1996)",
             "Çocuğun duygusunu fark edip adlandıran ve kabul eden “duygu koçluğu” yaklaşımı duygusal "
             "gelişimi destekler.",
             "Duyguyu küçümsememe önerileri ve her gün verilen “sohbet cümlesi” (ör. “Bugün seni en çok ne "
             "yordu? İstersen dinleyebilirim.”)."],
            ["Baumrind (1966); Steinberg (2001)",
             "Sıcaklık ile makul yapıyı birleştiren demokratik ebeveynlik ergen gelişimi için en olumlu "
             "sonuçlarla ilişkilidir.",
             "Önerilerin genel tonu: hem destekleyici hem de sakin bir plan sunan, baskı kurmayan bir dil."],
        ], W),
        Spacer(1, 6),
        P("3.3 Öğrenciye öneriler", "h2"),
        table([
            ["Kaynak", "Ne söylüyor?", "Uygulamada nerede kullandık?"],
            ["Zaccaro ve ark. (2018)",
             "Yavaş ve uzun verişli nefes, fizyolojik uyarılmayı azaltır ve sakinleşmeye yardım eder.",
             "Bir dakikalık nefes egzersizi (4 saniye al, 6 saniyede ver) ve yüksek baskı günlerindeki "
             "nefes önerileri."],
            ["Neff (2003)",
             "Öz-şefkat, yani kendine bir arkadaşına davranır gibi anlayışla yaklaşmak, sağlıklı bir "
             "kendilik tutumudur.",
             "“Kendine bir arkadaşına konuşur gibi konuş” gibi öneriler ve kendinden beklenti yüksek "
             "olduğunda verilen öneri."],
        ], W),
        Spacer(1, 6),
        P("3.4 Pilot çalışma ve etik", "h2"),
        table([
            ["Kaynak", "Ne söylüyor?", "Uygulamada nerede kullandık?"],
            ["Cohen ve ark. (1983); Eskin ve ark. (2013)",
             "Algılanan Stres Ölçeği ve Türkçe uyarlaması.",
             "Pilotta uygulamanın etkisini görmek için başta ve sonda uygulanacak ölçek."],
            ["Brooke (1996)",
             "Sistem Kullanılabilirlik Ölçeği (SUS).",
             "Pilot sonunda öğrencilerin ve velilerin uygulamayı ne kadar kolay bulduğunu ölçmek için."],
            ["6698 sayılı KVKK (2016)",
             "Kişisel verilerin korunmasına ilişkin kurallar.",
             "Veri en az düzeyde toplanıyor, araştırma verisi ad ve e-posta olmadan katılımcı koduyla "
             "inceleniyor."],
            ["ALO 183",
             "Aile ve Sosyal Hizmetler Bakanlığının 7/24 sosyal destek hattı.",
             "Zor bir gün işaretlendiğinde öğrenciye ve veliye gösterilen yardım hattı."],
        ], W),
    ]

    # ---------------------------------------------------------------- 4. sınırlılıklar
    story += [
        P("4. Sınırlılıklar", "h1"),
        *bullets([
            "denge bir teşhis veya tedavi aracı değildir. Puan, bir klinik ölçek değil, günlük takip için "
            "geliştirilmiş bir göstergedir.",
            "Soru ağırlıkları ve seviye eşikleri literatüre dayanarak belirlendi ancak pilot veriyle "
            "doğrulanması gerekir.",
            "Öneri metinlerinin bir okul psikolojik danışmanı veya psikolog tarafından gözden geçirilmesi "
            "önerilir.",
            "Kaynakça bellekten derlendi; rapora eklenmeden önce her künyenin (cilt, sayı, sayfa) Google Scholar "
            "veya dergi sayfasından doğrulanması gerekir.",
        ]),
    ]

    # ---------------------------------------------------------------- 5. kaynakça
    refs = [
        "6698 sayılı Kişisel Verilerin Korunması Kanunu. (2016). <i>Resmî Gazete</i>, 29677.",
        "Baumrind, D. (1966). Effects of authoritative parental control on child behavior. <i>Child "
        "Development, 37</i>(4), 887–907.",
        "Beck, A. T., Weissman, A., Lester, D., &amp; Trexler, L. (1974). The measurement of pessimism: The "
        "Hopelessness Scale. <i>Journal of Consulting and Clinical Psychology, 42</i>(6), 861–865.",
        "Bolger, N., Davis, A., &amp; Rafaeli, E. (2003). Diary methods: Capturing life as it is lived. "
        "<i>Annual Review of Psychology, 54</i>, 579–616.",
        "Brooke, J. (1996). SUS: A “quick and dirty” usability scale. In P. W. Jordan, B. Thomas, B. A. "
        "Weerdmeester, &amp; I. L. McClelland (Eds.), <i>Usability evaluation in industry</i> (pp. 189–194). "
        "Taylor &amp; Francis.",
        "Cohen, S., Kamarck, T., &amp; Mermelstein, R. (1983). A global measure of perceived stress. "
        "<i>Journal of Health and Social Behavior, 24</i>(4), 385–396.",
        "Eskin, M., Harlak, H., Demirkıran, F., &amp; Dereboy, Ç. (2013). Algılanan Stres Ölçeğinin Türkçeye "
        "uyarlanması: Güvenirlik ve geçerlik analizi. <i>Yeni Symposium, 51</i>(3), 132–140.",
        "Gottman, J. M., Katz, L. F., &amp; Hooven, C. (1996). Parental meta-emotion philosophy and the "
        "emotional life of families: Theoretical models and preliminary data. <i>Journal of Family "
        "Psychology, 10</i>(3), 243–268.",
        "Grolnick, W. S., &amp; Ryan, R. M. (1989). Parent styles associated with children's self-regulation "
        "and competence in school. <i>Journal of Educational Psychology, 81</i>(2), 143–154.",
        "Lazarus, R. S., &amp; Folkman, S. (1984). <i>Stress, appraisal, and coping</i>. Springer.",
        "Luthar, S. S., Kumar, N. L., &amp; Zillmer, N. (2020). High-achieving schools connote risks for "
        "adolescents: Problems documented, processes implicated, and directions for interventions. "
        "<i>American Psychologist, 75</i>(7), 983–995.",
        "Neff, K. D. (2003). Self-compassion: An alternative conceptualization of a healthy attitude toward "
        "oneself. <i>Self and Identity, 2</i>(2), 85–101.",
        "Owens, J., &amp; Adolescent Sleep Working Group, Committee on Adolescence. (2014). Insufficient sleep "
        "in adolescents and young adults: An update on causes and consequences. <i>Pediatrics, 134</i>(3), "
        "e921–e932.",
        "Pascoe, M. C., Hetrick, S. E., &amp; Parker, A. G. (2020). The impact of stress on students in "
        "secondary school and higher education. <i>International Journal of Adolescence and Youth, 25</i>(1), "
        "104–112.",
        "Ryan, R. M., &amp; Deci, E. L. (2000). Self-determination theory and the facilitation of intrinsic "
        "motivation, social development, and well-being. <i>American Psychologist, 55</i>(1), 68–78.",
        "Shiffman, S., Stone, A. A., &amp; Hufford, M. R. (2008). Ecological momentary assessment. <i>Annual "
        "Review of Clinical Psychology, 4</i>, 1–32.",
        "Soenens, B., &amp; Vansteenkiste, M. (2010). A theoretical upgrade of the concept of parental "
        "psychological control: Proposing new insights on the basis of self-determination theory. "
        "<i>Developmental Review, 30</i>(1), 74–99.",
        "Steinberg, L. (2001). We know some things: Parent–adolescent relationships in retrospect and "
        "prospect. <i>Journal of Research on Adolescence, 11</i>(1), 1–19.",
        "Sun, J., Dunne, M. P., Hou, X.-Y., &amp; Xu, A.-Q. (2011). Educational Stress Scale for Adolescents: "
        "Development, validity, and reliability with Chinese students. <i>Journal of Psychoeducational "
        "Assessment, 29</i>(6), 534–546.",
        "Zaccaro, A., Piarulli, A., Laurino, M., Garbella, E., Menicucci, D., Neri, B., &amp; Gemignani, A. "
        "(2018). How breath-control can change your life: A systematic review on psycho-physiological "
        "correlates of slow breathing. <i>Frontiers in Human Neuroscience, 12</i>, 353.",
        "T.C. Aile ve Sosyal Hizmetler Bakanlığı. ALO 183 Sosyal Destek Hattı.",
    ]
    story += [PageBreak(), P("5. Kaynakça", "h1"),
              P("APA 7 biçiminde, yazar soyadına göre sıralı.", "small"), Spacer(1, 4)]
    story += [Paragraph(r, S["ref"]) for r in refs]

    doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=2.3 * cm, rightMargin=2.3 * cm,
                            topMargin=2.2 * cm, bottomMargin=2.4 * cm,
                            title="denge — Kaynaklar ve uygulamanın çalışması",
                            author="denge proje ekibi", subject="TÜBİTAK 2204-A Psikoloji")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print("Oluşturuldu:", OUT)


if __name__ == "__main__":
    build()
