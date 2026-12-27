# Sabah raporu — 27 Aralık 2026

## Ne yapıldı

**Uygulama (denge) çalışır durumda.** Figma tasarımındaki tüm ekranlar ve tasarımda eksik olan ekranlar kodlandı.

1. **Ana ekrana ekle (öncelik):** İlk açılışta alttan pencere çıkıyor. Android'de tek dokunuşla kurulum, iPhone'da adım adım talimat gösteriliyor. Aynı cihazda bir kez soruluyor; uygulama ana ekrandan açıldıysa hiç sorulmuyor. Manifest, ikonlar (normal + maskable + Apple) ve çevrimdışı çalışma için service worker hazır.
2. **Hesap ve eşleştirme:** Rol seçimi, kayıt, giriş, çıkış. Veli 6 haneli kod alır; "Kodu paylaş" ile bağlantı gönderir. Öğrenci bağlantıyı açınca kod kendiliğinden dolar. Veli ekranı eşleşmeyi otomatik algılar.
3. **Öğrenci:** Ana sayfa (seri, haftalık takvim), 9 soruluk check-in (emoji, çoktan seçmeli, çubuk, 1–5 ölçek), cihazda kalan özel not, teşekkür ekranı + kişisel öneri, Geçmişim (7/30 gün), Ayarlar.
4. **Veli:** Bugün ekranı (yarım daire gösterge, öne çıkan alanlar, kişisel ortalamayla karşılaştırma, öneri kartı), Geçmiş (7/30 gün grafik), Ayarlar.
5. **Psikolojik altyapı:** Kural tabanlı, açıklanabilir puanlama (0–100, 4 seviye), öneri havuzu, güvenlik durumu (umutsuzluk yüksekse sabit destek metni + ALO 183 / 112). Ayrıntı: [02-psikolojik-temel.md](02-psikolojik-temel.md).
6. **Yapay zekâ (isteğe bağlı):** API anahtarı tanımlanırsa öneriler Claude ile kişiselleştirilir. Anahtar yoksa uygulama kural tabanlı önerilerle tam çalışır.
7. **Belgeler:** [Proje planı](01-proje-plani.md), [psikolojik temel](02-psikolojik-temel.md), [pilot çalışma planı / Yöntem taslağı](03-pilot-calisma-plani.md), [kaynakça](04-kaynakca.md), [README](../README.md).

## Kendi kararımla eklediklerim (tasarımda yoktu)

- **Velinin akşam sorusu:** "Bugünkü öneriyi uygulayabildiniz mi?" (Evet / Kısmen / Hayır). Pilot çalışmanın ana verisi.
- **"Nazikçe hatırlat":** Veli, check-in yapmamış çocuğuna uygulama içi hatırlatma gönderir.
- **Araştırma sorusu:** "Dün ailen sana nasıl yaklaştı?" (puanlanmaz, atlanabilir).
- **Güvenlik ekranları:** Öğrenciye ve veliye destek kartı, doğrudan aranabilir ALO 183 ve 112.
- **Anonim veri dışa aktarma (CSV)** ve **ölçüm haftası ayarı** (`DENGE_BASELINE_DAYS`).
- **"Nasıl çalışır?" sayfası:** Jüri ve veliler için puanlama ve kaynakların özeti.
- **Demo verisi betiği:** Sunumda 30 günlük dolu grafik göstermek için (`python tools/seed_demo.py`).
- **Katılımcı kodu:** Her hesaba araştırma için otomatik kod.

## Nasıl test edildi

- **42 otomatik test** (puanlama, doğrulama, API akışları, gizlilik, yetki, dışa aktarma, sahte API ile yapay zekâ). Hepsi geçiyor.
- **Tarayıcıda uçtan uca, telefon boyutunda:** ana ekrana ekle penceresi (Android, iPhone ve tarayıcının kurulum olayı), bir daha sorulmaması, veli kaydı, öğrenci kaydı, davet bağlantısı, yanlış/doğru kod, 9 soruluk check-in (geri, sayfa yenileme, not), hatırlatma, veli sonuç ekranı, akşam sorusu, güvenlik durumu, geçmiş grafikleri, ayarlar, eşleşme kaldırma, çıkış/giriş, masaüstü görünümü. Konsolda hata kalmadı.

## Test sırasında bulup düzelttiğim hatalar

1. Güvenlik başlığı (CSP) satır içi stilleri engelliyordu.
2. 6 haneli kod kutularından sonuncusu telefonda kartın dışına taşıyordu.
3. Dolu kod kutuları düzeltilirken her tuşta istek gidiyordu; öğrenci deneme sınırına takılabiliyordu.
4. Uzun soru ekranlarında seçeneğe dokununca sayfa en üste atlıyordu.
5. "Çok fazla" seçeneği iki satıra kayıp çubukları hizadan çıkarıyordu.
6. Öğrenci aynı gün cevaplarını güncelleyince notu siliniyordu.
7. Eşleşmeyi karşı taraf kaldırırsa diğer cihaz bunu geç fark ediyordu; eşleşmemiş öğrenci check-in yapabiliyordu.
8. "Ana ekrana ekle" penceresi aynı anda iki yerden açılırsa üst üste iki pencere çıkabiliyordu.
9. Güncellemeden sonra tarayıcı eski CSS'i gösterebiliyordu (önbellek stratejisi değişti).
10. Dil: "CHECK-İN" yazımı, ilgi ekleri (Ayşe'nin / Deniz'in), düz tırnaklar.

## Bilmen gerekenler / açık konular

- **Yayınlama henüz yapılmadı.** Vercel + Neon için kod hazır; hesapların açılması ve adımlar: [05-yayinlama-vercel-neon.md](05-yayinlama-vercel-neon.md).
- **Telefon bildirimleri eklendi (27 Aralık).** Şifreleme ve gönderim otomatik testlerle doğrulandı; gerçek telefonda ancak yayından sonra denenebilir (özellikle iPhone).
- **Yapay zekâ gerçek API ile denenmedi** (anahtar yok). Kod, sahte bir API sunucusuyla test edildi. Anahtar eklenince bir kez denenmeli.
- **QR kod yok.** Bunun yerine "Kodu paylaş" bağlantısı var; bağlantıyı açan öğrencinin kodu kendiliğinden doluyor.
- **Kaynakça bellekten derlendi.** Rapora koymadan önce künyeleri (cilt, sayfa) kontrol edin.
- **Soruları ve öneri havuzunu** okul rehber öğretmenine veya bir psikoloğa gözden geçirtmeniz projeyi güçlendirir (`server/scoring.py`, `server/recommendations.py`).
- iPhone'da gerçek bir cihazda test edilmedi (iPhone tarayıcısı taklit edilerek denendi).
