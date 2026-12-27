# denge

Veli ile öğrencinin eşleştiği, öğrencinin her gün kısa sorularla akademik baskısını değerlendirdiği ve veliye o gün nasıl yaklaşabileceğine dair bilimsel dayanaklı öneri veren uygulama. TÜBİTAK 2204-A Lise Araştırma Projesi (Psikoloji).

Web sitesi olarak çalışır ve **ana ekrana eklenerek uygulama gibi** kullanılır (PWA). Hatırlatmalar telefona **bildirim** olarak gelir.

Yayın: **Vercel** (uygulama) + **Neon** (PostgreSQL veritabanı). Adım adım kurulum: [docs/05-yayinlama-vercel-neon.md](docs/05-yayinlama-vercel-neon.md)

## Hızlı başlangıç (kendi bilgisayarında)

Gerekenler: **Python 3.10 veya üstü**. Yerelde SQLite ile çalıştırmak için başka bir şey kurmak gerekmez. PostgreSQL, telefon bildirimi ve yapay zekâ için gereken paketler: `python -m pip install -r requirements.txt`

```powershell
python run.py
```

Tarayıcıda `http://localhost:8000` adresini aç.

Sunum için örnek veriyle demo hesapları:

```powershell
python tools/seed_demo.py
```

- Veli: `veli@demo.test` · Öğrenci: `ogrenci@demo.test` · Şifre: `demo1234`
- Bu komutu **gerçek pilot veritabanında çalıştırma.**

Testler:

```powershell
python -m unittest discover -s tests -t .
```

## Klasörler

| Yol | İçerik |
|---|---|
| `server/` | Sunucu: API, veritabanı (SQLite/PostgreSQL), puanlama, öneri havuzu, bildirimler, yapay zekâ |
| `api/` | Vercel giriş noktası (`api/index.py`) |
| `vercel.json` | Vercel ayarları: yönlendirmeler, güvenlik başlıkları, günlük yedek zamanlayıcı |
| `web/` | Uygulamanın kendisi: HTML, CSS, JavaScript, manifest, service worker, ikonlar |
| `docs/` | Proje planı, psikolojik temel, pilot çalışma planı, kaynakça |
| `tests/` | Otomatik testler |
| `tools/` | İkon üretici, demo verisi ve bildirim anahtarı (VAPID) üretici |
| `data/` | Yerel SQLite veritabanı (`denge.db`), ilk çalıştırmada oluşur |

## Ayarlar (ortam değişkenleri, hepsi isteğe bağlı)

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `PORT` / `HOST` | `8000` / `127.0.0.1` | Sunucuda yayınlarken `HOST=0.0.0.0` |
| `DATABASE_URL` | (boş) | PostgreSQL (Neon) bağlantı adresi. Tanımlıysa SQLite yerine bu kullanılır. |
| `DENGE_DB` | `data/denge.db` | Yerel SQLite dosyası (`DATABASE_URL` yoksa) |
| `VAPID_PUBLIC_KEY` / `VAPID_PRIVATE_KEY` | (boş) | Telefon bildirimleri için anahtar çifti: `python tools/make_vapid.py` |
| `VAPID_SUBJECT` | `mailto:denge-bildirim@example.com` | Bildirim servislerinin ulaşabileceği iletişim adresi (`mailto:` veya `https://`) |
| `CRON_SECRET` | (boş) | Akşam hatırlatma kontrolünü (`/api/cron/reminders`) tetiklemek için gizli anahtar |
| `DENGE_ADMIN_KEY` | (boş) | Araştırma verisini indirmek için gizli anahtar. Boşsa dışa aktarma kapalıdır. |
| `DENGE_BASELINE_DAYS` | `0` | Pilotun ilk N gününde öneriler gösterilmez (ölçüm haftası için `7`) |
| `DENGE_TZ_OFFSET` | `3` | Saat dilimi (Türkiye: UTC+3) |
| `ANTHROPIC_API_KEY` | (boş) | Tanımlıysa öneriler yapay zekâ ile kişiselleştirilir |
| `DENGE_MODEL` | `claude-opus-5-6` | Kullanılacak Claude modeli |
| `DENGE_EFFORT` | `low` | Yapay zekânın düşünme düzeyi (`low` kısa metinler için yeterli ve ucuz) |

### Yapay zekâyı açmak (isteğe bağlı)

Uygulama yapay zekâ olmadan da tam çalışır; öneriler psikolojik ilkelere dayalı öneri havuzundan seçilir. Kişiselleştirme için:

```powershell
python -m pip install anthropic
```

Sunucunun çalıştığı yerde `ANTHROPIC_API_KEY` ortam değişkenini tanımla (anahtar Claude Console'dan alınır). Yapay zekâya öğrencinin cevapları ve kimlik bilgileri **gönderilmez**; yalnızca seviye, öne çıkan alanlar ve öneri taslağı gönderilir. Bir hata olursa kural tabanlı öneri gösterilmeye devam eder.

## İnternete yayınlama

Vercel + Neon ile adım adım: **[docs/05-yayinlama-vercel-neon.md](docs/05-yayinlama-vercel-neon.md)**

"Ana ekrana ekle" ve telefon bildirimleri yalnızca **HTTPS** ile (veya `localhost`'ta) çalışır; Vercel HTTPS'i kendiliğinden sağlar.

Araştırma verisini indirmek (anonim CSV, Excel'de açılır):

```
https://<site-adresi>/api/admin/export.csv?key=<DENGE_ADMIN_KEY>
```

## Telefon bildirimleri

- Kullanıcı ana sayfadaki "Bildirimleri aç" kartından veya **Ayarlar → Telefon bildirimleri**'nden açar.
- Öğrenciye: hatırlatma saatinde (değerlendirme yapmadıysa) ve veli "Nazikçe hatırlat"a bastığında. Veliye: öğrenci günlük değerlendirmesini yaptığında. Her biri günde en fazla bir kez.
- Metinler kilit ekranında görünebileceği için baskı seviyesi, puan veya cevap içermez.
- **iPhone:** yalnızca ana ekrana eklenmiş uygulamada ve iOS 16.4+ sürümünde çalışır. Android'de tarayıcıda da çalışır.
- Yerelde `python run.py` her dakika hatırlatma saatlerini kontrol eder; Vercel'de bu işi cron-job.org (15 dakikada bir) yapar.
- Çıkış yapınca o cihazın aboneliği silinir; cihaz başka hesaba geçerse abonelik yeni hesaba taşınır.

## "Ana ekrana ekle" nasıl çalışır?

- İlk açılışta alttan bir pencere çıkar.
- **Android (Chrome/Edge/Samsung):** "Ana Ekrana Ekle" butonu tarayıcının kurulum penceresini açar.
- **iPhone/iPad (Safari):** Apple bu düğmeye izin vermediği için adım adım talimat gösterilir (Paylaş → Ana Ekrana Ekle).
- Pencere hangi şekilde kapatılırsa kapatılsın, **aynı cihazda bir daha sorulmaz** (tarayıcı depolaması + çerez yedeği).
- Uygulama ana ekrandan açılmışsa pencere hiç gösterilmez.
- Kullanıcı isterse Ayarlar → "Ana ekrana ekle" ile pencereyi tekrar açabilir.

## Gizlilik ilkeleri

- Veli, öğrencinin tek tek cevaplarını görmez; yalnızca genel seviye, öne çıkan alanlar ve öneri görünür.
- Öğrencinin notu yalnızca kendi cihazında saklanır.
- Şifreler `scrypt` ile özetlenerek saklanır.
- Araştırma dışa aktarımı ad ve e-posta içermez (katılımcı kodu kullanılır).
