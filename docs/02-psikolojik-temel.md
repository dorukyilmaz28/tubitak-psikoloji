# Psikolojik Temel, Sorular ve Puanlama

Bu belge uygulamanın psikolojik dayanağını, öğrenciye sorulan soruları, baskı puanının nasıl hesaplandığını ve veliye verilen önerilerin hangi ilkelere dayandığını açıklar. Kodda karşılığı: `server/scoring.py` ve `server/recommendations.py`. Künyeler: [04-kaynakca.md](04-kaynakca.md).

## 1. Kuramsal çerçeve

### 1.1 Stres: durum değil, değerlendirme
Lazarus ve Folkman'ın (1984) **bilişsel değerlendirme (transactional) modeline** göre stres, yalnızca dışarıdaki yükten (sınav, ödev) değil, kişinin bu yükü **ne kadar tehdit edici algıladığından** ve **başa çıkma kaynaklarını ne kadar yeterli gördüğünden** doğar. Bu nedenle sorular iki tarafı birlikte ölçer:

- **Dış yük:** yaklaşan sınav, ödev yükü
- **Algı ve kaynaklar:** not kaygısı, kendinden beklenti, aileden algılanan beklenti, duygu durumu, uyku, umutsuzluk

### 1.2 Akademik stresin boyutları
Ergenler için geliştirilen **Educational Stress Scale for Adolescents (ESSA; Sun ve ark., 2011)** akademik stresi beş boyutta ele alır: çalışma baskısı, iş yükü, not kaygısı, kendinden beklenti ve umutsuzluk. Uygulamadaki sorular **bu boyutlara göre özgün olarak yazılmıştır**; ESSA'nın maddeleri kopyalanmamıştır. (Uygulama bir ölçek uyarlaması değil, günlük izleme aracıdır.)

Akademik baskının ergenlerde uyku, ruh sağlığı ve motivasyon üzerindeki etkileri için: Pascoe, Hetrick ve Parker (2020); yüksek başarı beklentisinin riskleri için: Luthar, Kumar ve Zillmer (2020); ergen uykusu için: Owens ve Adolescent Sleep Working Group (2014).

### 1.3 Günlük ölçüm
Uzun bir ölçeği her gün uygulamak yorucu ve gerçekçi değildir. **Günlük yöntemi (diary method; Bolger, Davis ve Rafaeli, 2003)** ve **anlık ekolojik değerlendirme (EMA; Shiffman, Stone ve Hufford, 2008)** yaklaşımları, kısa soruların her gün tekrarlanmasıyla kişinin kendi içindeki gün gün değişimini yakalamayı amaçlar. Bu yüzden uygulama, öğrencinin bugünkü puanını **kendi son 14 günlük ortalamasıyla** da karşılaştırır.

### 1.4 Veliye önerilerin dayanağı
- **Öz-belirleme kuramı (Ryan ve Deci, 2000):** Özerklik, yeterlik ve ilişki ihtiyaçları desteklendiğinde içsel motivasyon artar. Ebeveynin **özerklik destekleyici** tutumu (seçenek sunmak, gerekçe açıklamak, duyguyu kabul etmek) okul başarısı ve öz-düzenlemeyle ilişkilidir (Grolnick ve Ryan, 1989).
- **Psikolojik kontrolden kaçınma (Soenens ve Vansteenkiste, 2010):** Suçluluk duygusu yaratma, sevgiyi başarıya bağlama, kıyaslama gibi davranışlar ergenin iyi oluşunu olumsuz etkiler. "Kaçının" önerileri bu davranışlara dayanır.
- **Duygu koçluğu (Gottman, Katz ve Hooven, 1996):** Çocuğun duygusunu fark etmek, adlandırmasına yardım etmek ve önce dinleyip sonra çözüm aramak. "Sohbet cümlesi" önerileri bu yaklaşımla yazılmıştır.
- **Yetkili (otoriter değil) ebeveynlik (Baumrind, 1966; Steinberg, 2001):** Sıcaklık + açık ve makul beklentiler.

## 2. Günlük sorular

Öğrenci her gün 8 puanlanan soru ve 1 araştırma sorusu cevaplar (yaklaşık 1 dakika). Her cevap 0 (baskı yok) ile 1 (en yüksek baskı) arasında bir değere çevrilir.

| # | Boyut | Soru | Cevap → değer | Ağırlık |
|---|---|---|---|---|
| 1 | Duygu durumu | Bugün nasıl hissediyorsun? | Çok iyi 0 · İyi 0,25 · Orta 0,5 · Kötü 0,75 · Çok kötü 1 | 0,15 |
| 2 | Sınav yakınlığı | Yaklaşan sınavın var mı? | Yarın 1 · Bu hafta 0,6 · Yakında yok 0 | 0,10 |
| 3 | İş yükü | Bugünkü ödev ve ders yükün ne kadar? | Az 0 · Orta 0,33 · Fazla 0,67 · Çok fazla 1 | 0,15 |
| 4 | Not kaygısı | Notların ya da sınav sonuçların seni bugün ne kadar düşündürdü? | 1–5 (Hiç … Çok) → 0 … 1 | 0,15 |
| 5 | Kendinden beklenti | Bugün kendine ne kadar yüklendin? | 1–5 → 0 … 1 | 0,12 |
| 6 | Aileden algılanan beklenti | Ailenden gelen beklentiyi bugün ne kadar hissettin? | 1–5 → 0 … 1 | 0,13 |
| 7 | Uyku | Dün gece nasıl uyudun? | Dinlenmiş 0 · İdare eder 0,5 · Yorgun 1 | 0,08 |
| 8 | Umutsuzluk (güvenlik) | Bugün "hiçbir şey yolunda gitmeyecek" gibi hissettiğin oldu mu? | Hiç 0 · Biraz 0,33 · Oldukça 0,67 · Çok 1 | 0,12 |
| 9 | Araştırma (puanlanmaz) | Dün ailen sana nasıl yaklaştı? | Destekleyici · Normal · Baskılı · Konuşmadık (atlanabilir) | — |

İsteğe bağlı kısa not alanı vardır; not **yalnızca öğrencinin cihazında** saklanır, sunucuya gönderilmez.

**Doğrudan intihar sorusu sorulmaz.** Bu tür bir soru profesyonel gözetim ve kriz protokolü gerektirir. Umutsuzluk (Beck ve ark., 1974) daha genel ve güvenli bir göstergedir.

## 3. Baskı puanı

```
Puan = 100 × Σ (ağırlık × değer)        (0–100, ağırlıkların toplamı 1)
```

| Puan | Seviye | Renk |
|---|---|---|
| 0–29 | Düşük | Yeşil |
| 30–54 | Orta | Sarı |
| 55–74 | Yüksek | Turuncu |
| 75–100 | Çok yüksek | Yumuşak kırmızı |

**Neden kural tabanlı?** Puanın her seferinde aynı ve açıklanabilir olması gerekir ("Bu puan nereden çıktı?" sorusunun net bir cevabı olmalı). Yapay zekâ puan vermez, yalnızca öneri metnini yazar.

**Ağırlıklar** literatürdeki boyutların göreli önemi dikkate alınarak başlangıç değeri olarak belirlenmiştir. Pilot verisi toplandıktan sonra Algılanan Stres Ölçeği ile ilişkiye bakılarak gözden geçirilmesi önerilir (raporun "Öneriler" bölümü için).

### 3.1 Öne çıkan alanlar
Değeri 0,5 veya üzerinde olan boyutlar, katkılarına (ağırlık × değer) göre sıralanır ve ilk ikisi veliye "öne çıkan alan" olarak gösterilir (ör. "Sınav ve ödev yükü bugün daha belirgin"). Umutsuzluk boyutu veliye ayrıca gösterilmez.

### 3.2 Kişisel karşılaştırma
Öğrencinin bugünden önceki en fazla 14 check-in'i alınır. En az 5 kayıt varsa ortalama (O) ve standart sapma (S) hesaplanır. Eşik E = en büyük(10, S):

- Puan − O ≥ E → "Bugün her zamankinden belirgin şekilde yüksek"
- Puan − O ≤ −E → "Bugün her zamankinden daha düşük"
- Aksi hâlde → "Her zamanki aralıkta"

### 3.3 Güvenlik durumu
Aşağıdakilerden biri varsa **güvenlik durumu** oluşur:
- Umutsuzluk cevabı "Çok", veya
- Umutsuzluk "Oldukça" **ve** seviye "Çok yüksek"

Bu durumda:
- **Öğrenciye:** "Zor bir gün geçiriyor olabilirsin, yalnız değilsin" mesajı, rehber öğretmenle konuşma önerisi, **ALO 183** (Aile ve Sosyal Hizmetler, 7/24) ve acil durumda **112** bilgisi.
- **Veliye:** yapay zekâ önerisi yerine sabit metin: sakin ve yargısız bir sohbet, çocuğu yalnız bırakmama, okul rehber öğretmeni veya bir ruh sağlığı uzmanıyla görüşme önerisi.

## 4. Öneri havuzu ve yapay zekânın rolü

Öneri havuzu, her **seviye** ve her **öne çıkan alan** için üç türde öneri içerir:

| Bölüm | Dayanak | Örnek |
|---|---|---|
| Yapabilecekleriniz | Özerklik desteği, duygu koçluğu | "Önce dinleyin. Birlikte tek bir öncelik seçmeyi teklif edin." |
| Kaçının | Psikolojik kontrol | "Notları ya da başkalarının performansını kıyaslamayın." |
| Sohbet cümlesi | Duygu koçluğu | "Bugün seni en çok ne yordu? İstersen dinleyebilirim." |

**Yapay zekâ (isteğe bağlı):** Sunucuda bir Claude API anahtarı tanımlıysa yapay zekâya yalnızca seviye, öne çıkan alanlar, kişisel karşılaştırma ve havuzdan seçilen öneriler verilir; **öğrencinin cevapları ve kimlik bilgileri gönderilmez**. Yapay zekâdan bu önerileri sıcak ve kısa bir dille kişiselleştirmesi, teşhis koymaması ve havuzun dışına çıkmaması istenir. Anahtar yoksa veya bir hata olursa havuzdaki öneri olduğu gibi gösterilir.

## 5. Etik ilkeler (tasarıma yansıyanlar)

- Veli tek tek cevapları görmez; öğrenci bunu her ekranda görür ("Cevapların veline gösterilmez").
- Uygulama teşhis koymaz; veli ekranlarında "Tıbbi veya psikolojik tavsiye yerine geçmez" notu bulunur.
- Veri en aza indirilir: ad, e-posta, rol ve günlük cevaplar. Araştırma dışa aktarımı anonimdir (ad ve e-posta içermez).
- Öğrenci not alanı cihaz dışına çıkmaz.
