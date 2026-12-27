# denge — Proje Planı

TÜBİTAK 2204-A Lise Araştırma Projeleri · Psikoloji alanı

## 1. Problem ve amaç

Lise öğrencileri sınav, ödev ve not kaygısı nedeniyle yoğun akademik baskı yaşar. Veliler çoğu zaman çocuklarının o gün ne kadar baskı altında olduğunu bilmez; iyi niyetli ama yanlış zamanda yapılan bir yorum ("Neden daha çok çalışmıyorsun?") baskıyı artırabilir.

**Amaç:** Öğrencinin her gün kısa sorularla kendi akademik baskısını değerlendirdiği, velinin ise yalnızca **genel baskı seviyesini** ve **o gün çocuğuna nasıl yaklaşabileceğine dair bilimsel dayanaklı bir öneriyi** gördüğü bir uygulama geliştirmek ve kullanılabilirliğini/etkisini pilot çalışmayla değerlendirmek.

## 2. Araştırma soruları

1. Günlük kısa öz-bildirim soruları, öğrencinin akademik baskı düzeyini izlemek için kullanılabilir mi? (Algılanan Stres Ölçeği ile ilişkisi)
2. Veliye verilen günlük öneriler veliler tarafından uygulanabilir bulunuyor mu?
3. Uygulamayı 3 hafta kullanan öğrencilerin algılanan stres puanlarında değişim gözleniyor mu?
4. Öğrenci ve veliler uygulamanın kullanılabilirliğini nasıl değerlendiriyor? (SUS)

## 3. Ürün (uygulama) kapsamı

| Bölüm | İçerik |
|---|---|
| Kurulum | İlk açılışta "Ana ekrana ekle" penceresi. Aynı cihazda bir kez sorulur; uygulama ana ekrandan açılmışsa hiç sorulmaz. |
| Hesap | Rol seçimi (öğrenci / veli), kayıt, giriş. |
| Eşleştirme | Veli 6 haneli kod üretir; öğrenci kodu girer veya paylaşılan bağlantıyı açar. |
| Öğrenci | Günlük check-in (8 kısa soru, ~1 dk), teşekkür ekranı ve öğrenciye küçük öneri, seri takibi, kendi geçmişi. |
| Veli | Bugünkü baskı seviyesi (gösterge), öne çıkan alanlar, kişisel ortalamaya göre karşılaştırma, öneri kartı (Yapabilecekleriniz / Kaçının / Sohbet cümlesi), "Nazikçe hatırlat", akşam sorusu ("Öneriyi uygulayabildiniz mi?"), 7/30 günlük geçmiş grafiği. |
| Güvenlik | Umutsuzluk sorusu yüksekse sabit güvenlik metni: öğrenciye rehber öğretmen ve ALO 183, veliye uzman desteği önerisi. Bu durumda yapay zekâ kullanılmaz. |
| Araştırma | Katılımcı kodu, araştırmacı için anonim CSV dışa aktarımı, isteğe bağlı "ilk N gün öneri gösterme" (öncesi-sonrası karşılaştırması için). |

**Gizlilik ilkesi:** Veli, öğrencinin tek tek cevaplarını hiçbir zaman görmez. Öğrencinin isteğe bağlı notu sunucuya bile gönderilmez, yalnızca öğrencinin cihazında kalır.

## 4. Teknik mimari

- **Ön yüz:** Bağımlılıksız HTML/CSS/JavaScript, tek sayfa uygulama, PWA (manifest + service worker).
- **Sunucu:** Python standart kütüphanesi (`http.server` + `sqlite3`). Kurulum gerektirmez.
- **Puanlama:** Kural tabanlı, açıklanabilir formül (`server/scoring.py`). Yapay zekâ puan vermez.
- **Öneri:** Psikolojik dayanaklı öneri havuzu (`server/recommendations.py`). `ANTHROPIC_API_KEY` tanımlıysa Claude bu havuza dayanarak öneriyi kişiselleştirir; tanımlı değilse veya hata olursa havuzdan kural tabanlı öneri kullanılır. Uygulama her durumda çalışır.
- **Veri:** SQLite (`data/denge.db`). Şifreler `scrypt` ile özetlenir.

## 5. Zaman planı

| Hafta | İş |
|---|---|
| 1 | Uygulamanın tamamlanması, uzman (rehber öğretmen/psikolog) görüşü ile soru ve önerilerin gözden geçirilmesi |
| 2 | Pilot katılımcıların bilgilendirilmesi, onam formları, ön test (Algılanan Stres Ölçeği + demografik bilgi) |
| 3 | 1. ölçüm haftası (öneriler kapalı — `DENGE_BASELINE_DAYS=7`) |
| 4–5 | Öneriler açık kullanım |
| 6 | Son test (Algılanan Stres Ölçeği + SUS), kısa görüşmeler, veri analizi |
| 7 | Rapor ve poster |

Ayrıntılı yöntem: [03-pilot-calisma-plani.md](03-pilot-calisma-plani.md)
Psikolojik dayanak ve puanlama: [02-psikolojik-temel.md](02-psikolojik-temel.md)
Kaynakça: [04-kaynakca.md](04-kaynakca.md)
