# Pilot Çalışma Planı (Yöntem bölümü taslağı)

## Araştırma deseni
Tek gruplu ön test–son test deseni (yarı deneysel), nicel ve nitel verinin birlikte kullanıldığı karma yöntem.

## Katılımcılar
- Okuldan gönüllü **20–30 veli–öğrenci çifti** (9–12. sınıf).
- Dahil olma: öğrencinin ve velinin onam vermesi, akıllı telefon erişimi.
- Katılımcılar yalnızca **katılımcı kodu** ile izlenir; analizde ad ve e-posta kullanılmaz.

## Süreç
| Aşama | Süre | Ayar |
|---|---|---|
| Ön test | 1. gün | Algılanan Stres Ölçeği (öğrenci), demografik form |
| Ölçüm haftası | 1.–7. gün | Öneriler kapalı: sunucuda `DENGE_BASELINE_DAYS=7`. Veli yalnızca seviyeyi görür. |
| Uygulama dönemi | 8.–21. gün | Öneriler açık |
| Son test | 21. gün | Algılanan Stres Ölçeği (öğrenci), SUS (öğrenci ve veli) |
| Görüşme | 22.–24. gün | 5–6 katılımcıyla 10 dakikalık yarı yapılandırılmış görüşme |

## Veri toplama araçları
1. **Algılanan Stres Ölçeği (ASÖ-10)** — Cohen ve ark. (1983); Türkçe uyarlama: Eskin ve ark. (2013). Kullanım için uyarlayan yazarlardan izin alınmalıdır.
2. **Sistem Kullanılabilirlik Ölçeği (SUS)** — Brooke (1996). 10 madde, 0–100 puan.
3. **Uygulama verisi** (otomatik): günlük baskı puanı, seviye, check-in tamamlama oranı, velinin "Öneriyi uygulayabildiniz mi?" cevabı, öğrencinin "Dün ailen sana nasıl yaklaştı?" cevabı.
4. **Görüşme formu** — "Uygulamanın en faydalı yanı neydi?", "Neyi değiştirirdin?", "Önerileri uygularken ne hissettin?"

## Veri dışa aktarma
Sunucu `DENGE_ADMIN_KEY` ile başlatıldığında araştırmacı şu adresten anonim CSV indirir:

```
https://<site-adresi>/api/admin/export.csv?key=<DENGE_ADMIN_KEY>
```

CSV sütunları: katılımcı kodu, çift kodu, rol, tarih, puan, seviye, her boyutun değeri, güvenlik durumu, velinin geri bildirimi, ailenin dünkü yaklaşımı.

## Analiz
- **Ön test–son test ASÖ puanları:** örneklem küçük olduğu için **Wilcoxon işaretli sıralar testi**.
- **Ölçüm haftası ve uygulama dönemi ortalama baskı puanı:** her öğrenci için iki dönemin ortalaması alınıp Wilcoxon testi.
- **Önerinin uygulandığı / uygulanmadığı günlerin ertesi günkü puanı:** betimsel karşılaştırma.
- **Geçerlik göstergesi:** öğrencinin 1. hafta ortalama baskı puanı ile ön test ASÖ puanı arasında **Spearman korelasyonu**.
- **SUS:** ortalama puan (68 üzeri "ortalamanın üzerinde" kabul edilir).
- **Görüşmeler:** temalara göre içerik analizi.

## Sınırlılıklar (raporda belirtilmeli)
- Kontrol grubu yoktur; değişim yalnızca uygulamaya bağlanamaz ("azalmayla ilişkili bulundu" denmelidir).
- Örneklem küçük ve tek okuldandır; sonuçlar genellenemez.
- Öz-bildirime dayalıdır.
- Uygulama teşhis aracı değildir.
