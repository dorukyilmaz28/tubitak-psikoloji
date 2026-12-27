# Yayınlama rehberi: Vercel + Neon

Bu rehber uygulamayı internete yüklemek ve telefon bildirimlerini açmak için adım adım yapılacakları anlatır. Hepsi ücretsiz planlarla yapılabilir. Vercel'in ücretsiz (Hobby) planı yalnızca ticari olmayan kişisel projeler içindir; okul projesi buna uyar.

Kısaca:

- **Vercel** uygulamanın ekranlarını ve sunucusunu çalıştırır, HTTPS adresini verir (`https://<proje>.vercel.app`).
- **Neon** verileri saklayan PostgreSQL veritabanıdır.
- **cron-job.org** her 15 dakikada bir uygulamayı yoklar; akşam hatırlatma bildirimleri zamanında bu sayede gider.

> Şifre, anahtar veya bağlantı adreslerini hiçbir zaman koda, sohbete veya GitHub'a yazmayın. Hepsi yalnızca Vercel'in **Environment Variables** bölümüne girilir.

---

## 1. Kodu GitHub'a yükleyin

Vercel kodu GitHub'dan alır.

1. github.com'da bir hesap açın (varsa giriş yapın) ve yeni bir depo (repository) oluşturun, örneğin `denge`. **Private** seçebilirsiniz.
2. Proje klasörünü bu depoya yükleyin. En kolayı **GitHub Desktop** uygulamasıdır: *File → Add local repository* ile klasörü seçin, *Publish repository* deyin.
3. `data/` klasörü ve `.env` dosyaları `.gitignore` sayesinde yüklenmez; yüklenmemeleri gerekir.

## 2. Vercel'de projeyi oluşturun

1. vercel.com'da GitHub hesabınızla giriş yapın.
2. **Add New → Project** deyin ve `denge` deposunu seçin (**Import**).
3. **Framework Preset:** `Other`. Diğer ayarlara dokunmayın; gerekenler `vercel.json` dosyasında hazır.
4. **Deploy** deyin. İlk yükleme veritabanı olmadan tamamlanır, bu normal.

## 3. Neon veritabanını bağlayın

İki yoldan biri:

**A) Vercel içinden (önerilen):** Projede **Storage** sekmesi → **Create Database** → **Neon** → bölge olarak **Frankfurt (eu-central-1)** seçin → projeye bağlayın. Vercel `DATABASE_URL` değişkenini kendisi ekler.

**B) neon.tech üzerinden:** neon.tech'te proje oluşturun (bölge: **AWS Europe Central 1 / Frankfurt**). *Connect* ekranından **pooled** bağlantı adresini kopyalayın (`postgresql://...-pooler...neon.tech/...?sslmode=require`). Vercel'de *Settings → Environment Variables* bölümüne `DATABASE_URL` adıyla ekleyin.

**Sunucu ile veritabanı aynı bölgede olmalı.** Her istek veritabanına birkaç kez gidip geldiği için, ikisi farklı kıtadaysa her işlem 1–2 saniye uzar. Sunucunun bölgesi `vercel.json` içindeki `regions` satırıdır:

| Neon bölgesi | `vercel.json` → `regions` |
|---|---|
| AWS US East 1 (N. Virginia) | `["iad1"]` (şu anki ayar) |
| AWS Europe Central 1 (Frankfurt) | `["fra1"]` |

Türkiye'den kullanım için en hızlısı ikisinin de Frankfurt'ta olmasıdır. Neon'da bölge sonradan değiştirilemez; Frankfurt'a geçmek için Frankfurt'ta yeni bir veritabanı açıp bağlamak ve `regions` satırını `["fra1"]` yapmak gerekir. Tablolar ilk istekte kendiliğinden oluşur.

## 4. Diğer ortam değişkenlerini ekleyin

Vercel → proje → **Settings → Environment Variables**. Her birini **Production** için ekleyin.

| Değişken | Değer | Gerekli mi? |
|---|---|---|
| `DATABASE_URL` | Neon bağlantı adresi (3. adım) | Evet |
| `VAPID_PUBLIC_KEY` | `python tools/make_vapid.py` çıktısındaki ilk satır | Bildirim için |
| `VAPID_PRIVATE_KEY` | Aynı çıktının ikinci satırı (**gizli**) | Bildirim için |
| `VAPID_SUBJECT` | `mailto:` + proje sorumlusunun e-postası, örn. `mailto:ad@okul.k12.tr` | Bildirim için |
| `CRON_SECRET` | En az 16 karakterlik rastgele bir değer (aşağıdaki komut) | Bildirim için |
| `DENGE_ADMIN_KEY` | Rastgele uzun bir değer; araştırma verisini indirmek için | Pilot için |
| `DENGE_BASELINE_DAYS` | `7` (ilk hafta yalnızca ölçüm) | Pilot için |
| `ANTHROPIC_API_KEY` | Claude API anahtarı | İsteğe bağlı |

Rastgele değer üretmek için (her biri için ayrı ayrı çalıştırın):

```powershell
python -c "import secrets; print(secrets.token_urlsafe(24))"
```

VAPID anahtarlarını **bir kez** üretin:

```powershell
python tools/make_vapid.py
```

Anahtarlar sonradan değişirse herkesin bildirim aboneliği geçersiz olur; kullanıcıların Ayarlar'dan bildirimi kapatıp tekrar açması gerekir.

`VAPID_SUBJECT` adresi yalnızca bildirim servislerine (Google, Apple, Mozilla) sorun olursa ulaşabilmeleri için gönderilir; kullanıcılara gösterilmez.

Değişkenleri ekledikten sonra **Deployments → en üstteki → Redeploy** yapın; değişiklikler ancak yeniden yüklemeden sonra geçerli olur.

## 5. Akşam hatırlatmaları için zamanlayıcıyı kurun

Her öğrenci kendi hatırlatma saatini seçtiği için uygulamanın sık sık "saati gelen var mı?" diye bakması gerekir. Vercel'in ücretsiz planı bunu günde yalnızca bir kez yapabiliyor; `vercel.json` içinde 19:00–19:59 arası günlük bir yedek kontrol zaten var. Tam zamanında bildirim için:

1. cron-job.org'da ücretsiz hesap açın → **Create cronjob**.
2. **URL:** `https://<proje>.vercel.app/api/cron/reminders`
3. **Schedule:** her 15 dakika (*Every 15 minutes*).
4. **Advanced → Headers:** ad `Authorization`, değer `Bearer <CRON_SECRET değeri>`.
5. Kaydedin, **Test run** deyin. Yanıt `{"enabled": true, ...}` olmalı. `401` gelirse anahtar yanlış girilmiştir.

Bildirim, öğrencinin seçtiği saatten sonraki ilk kontrolde gider (en fazla 15 dakika gecikme). Saat 3 saatten fazla geçtiyse gece rahatsız etmemek için gönderilmez. Aynı gün ikinci kez gönderilmez; öğrenci değerlendirmesini yaptıysa hiç gönderilmez.

## 6. Telefonda deneyin

1. Telefonda `https://<proje>.vercel.app` adresini açın, hesap açın.
2. **Ana ekrana ekleyin.** iPhone'da bildirimler **yalnızca** ana ekrana eklenmiş uygulamada ve iOS 16.4 veya daha yeni sürümde çalışır.
3. Uygulamayı ana ekrandan açın → **Ayarlar → Telefon bildirimleri**'ni açın → izin verin.
4. **Deneme bildirimi gönder**'e basın. Birkaç saniye içinde bildirim gelmeli.

Hangi bildirimler gider:

| Olay | Kime | Metin |
|---|---|---|
| Hatırlatma saati geldi, değerlendirme yapılmadı | Öğrenci | "Bugün nasıl geçti? Günlük değerlendirmen seni bekliyor." |
| Veli "Nazikçe hatırlat"a bastı | Öğrenci | "Nazik bir hatırlatma …" (günde bir kez) |
| Öğrenci değerlendirmesini yaptı | Veli | "Deniz bugünkü değerlendirmesini yaptı. Bugün için öneriniz hazır." (günde bir kez) |

Bildirim metinleri kilit ekranında görünebileceği için **baskı seviyesi, puan veya cevap içermez**.

## 7. Kontrol listesi

- [ ] `https://<proje>.vercel.app` açılıyor, kayıt ve giriş çalışıyor.
- [ ] Veli kodu ile öğrenci eşleşiyor; değerlendirme sonrası veli sonucu görüyor.
- [ ] Ayarlar'da "Telefon bildirimleri" satırı görünüyor (görünmüyorsa VAPID değişkenleri eksik veya yeniden yükleme yapılmadı).
- [ ] Deneme bildirimi telefona geliyor (Android ve iPhone ayrı ayrı denenmeli).
- [ ] cron-job.org test çalıştırması `200` dönüyor.
- [ ] `https://<proje>.vercel.app/api/admin/export.csv?key=<DENGE_ADMIN_KEY>` CSV indiriyor.

## Sorun giderme

| Belirti | Olası neden |
|---|---|
| Sayfalar açılıyor ama giriş "Beklenmeyen bir hata" veriyor | `DATABASE_URL` eksik/yanlış veya eklendikten sonra Redeploy yapılmadı. Vercel → proje → **Logs** bölümünde hata görünür. |
| Veriler bir süre sonra kayboluyor | `DATABASE_URL` tanımlı değil; sunucu geçici bir dosyaya yazıyor. 3. adımı yapın. |
| Ayarlar'da bildirim satırı yok | `VAPID_PUBLIC_KEY` / `VAPID_PRIVATE_KEY` eksik. |
| iPhone'da "önce ana ekrana eklemelisin" yazıyor | Uygulama Safari'den açılmış; ana ekrandaki simgeden açın. |
| "Bildirim izni kapalı" yazıyor | Telefon ayarlarından uygulamaya (veya tarayıcıya) bildirim izni verin. |
| Akşam bildirimi gelmiyor | cron-job.org işi çalışıyor mu, `CRON_SECRET` doğru mu, öğrencinin hatırlatması açık mı ve o gün değerlendirme yapmamış mı? |
| İlk açılış birkaç saniye sürüyor | Neon'un ücretsiz planında veritabanı bir süre kullanılmayınca uyur; ilk istekte birkaç saniyede uyanır. Normaldir. |

## Demo verisi (sunum için)

Sunum için ayrı bir Neon veritabanı (veya Neon'da ayrı bir *branch*) açıp onun adresiyle:

```powershell
$env:DATABASE_URL = "<demo veritabanı adresi>"; python tools/seed_demo.py
```

**Gerçek pilot veritabanında çalıştırmayın.**

## Yerelde PostgreSQL ile deneme

Bilgisayarda `DATABASE_URL` tanımlıysa `python run.py` de PostgreSQL kullanır; tanımlı değilse `data/denge.db` (SQLite) kullanılır.

Otomatik testler normalde geçici bir SQLite dosyasıyla çalışır ve `DATABASE_URL`'i **yok sayar** (testler tabloları sildiği için gerçek veritabanına asla bağlanmaz). PostgreSQL ile test etmek için yalnızca test amaçlı, boş bir veritabanı adresi verin:

```powershell
$env:DENGE_TEST_DATABASE_URL = "<boş test veritabanı adresi>"; python -m unittest discover -s tests -t .
```
