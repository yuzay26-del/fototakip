# FotoTakip iş panosu

Açık işler ve bekleyen kararlar listesi. Bağlayıcı bir çalışma kuralı değildir. Uzun vadeli istekler: `docs/yol-haritasi.md`.

**Etiketler:** A Android · S Sunucu · U Arayüz · G Güvenlik · T Test · Y Yayın · **İ** sahibin kararı gerekir

Son denetim: **2.0.0**. 153 Python testi Linux'ta Pillow'lu ve Pillow'suz geçiyor. Ticari modüller (stok, teklif, tahsilat) Codex ajanıyla yazıldı, Claude denetledi: tüm uçların yetkisi, herkese açık teklif biletinin güvenliği, negatif stok koruması, kuruş hesapları ve v12'den göç doğrulandı. Şema 13, Android sürüm kodu 15.

Önceki denetim: **1.9.0**. 142 Python testi Linux'ta Pillow'lu ve Pillow'suz geçiyor. Bekleme nedenleri, iş şablonları ve alt görevler Codex ajanıyla yazıldı, Claude denetledi: göç 12'nin tasks/notices yeniden kurulumunda sütun kaybı olmadığı v11 veritabanı göç ettirilerek doğrulandı. Şema 12, Android sürüm kodu 14.

Önceki denetim: **1.8.0**. 133 Python testi Linux'ta Pillow'lu ve Pillow'suz geçiyor. Belge doğrulama ve raporlar Codex ajanıyla yazıldı. Claude denetiminde iki sorun bulundu ve düzeltildi: herkese açık belge ucuyla işlem geçmişinin doldurulabilmesi, rapor iş yükü tablosunda true/false. Şema 11, Android sürüm kodu 13.

Önceki denetim: **1.7.0**. 126 Python testi Linux'ta Pillow'lu ve Pillow'suz geçiyor. Memnuniyet puanı ve çoklu lokasyon Codex ajanıyla yazıldı, Claude denetledi (puan formu, düşük puan listesi, yorumun kaçışlı gösterimi ve lokasyon ağacı 375 px'te gözle kontrol edildi). Şema 10, Android sürüm kodu 12.

Önceki denetim: **1.6.0**. 117 Python testi Linux'ta Pillow'lu ve Pillow'suz geçiyor. Müşteri takip bağlantısı (`web/takip.html`, `POST /api/takip`) Codex ajanıyla yazıldı, Claude denetledi. Şema 9 (`share_links`, `tasks.public_note`), Android sürüm kodu 11.

### FT-016 · G · Takip bağlantısı: gerçek tünelde kanıt
**Durum:** Telefon testi bekliyor
**Kabul:** Telefonda tünel (hızlı ya da imza) açıkken bir iş için 7 günlük, fotoğraflı takip bağlantısı oluşturuldu; başka bir telefonda mobil veriyle açıldı; durum, açıklama ve fotoğraflar göründü, personel adı ve not görünmedi; iptalden sonra bağlantı "artık kullanılamıyor" dedi.

Önceki denetim: **1.5.0**. 106 Python testi Linux'ta Pillow'lu ve Pillow'suz geçiyor. Müşteri profili (`GET /api/projects/{pid}/profile`) Codex ajanıyla yazıldı, Claude denetledi. Şema 8, Android sürüm kodu 10.

Önceki denetim: **1.4.0**. 97 Python testi Linux'ta Pillow'lu ve Pillow'suz geçiyor. Şema 8 (işlem geçmişi tablosu); 1.3.0 verisi ve yedekleri açılışta kendiliğinden göç eder. Android sürüm kodu 9.

Önceki denetim: **1.3.0**. Android sürüm kodu 8. Şema 7 olarak kaldı. Eksik medya, geçmişten seçim, kurtarma kopyası, şifreleme ve hata durumları için testler eklendi. Gerçek Android cihazda Keystore ile günlük yedeğin oluşturulması ve yeniden başlatmadan sonra açılması doğrulanmalı.

Önceki denetim: **1.2.0**. 80 Python testi geçiyor (Linux, Python 3.14). 1.2.0 çöp kutusunu (yol haritası 49) ve FT-006 testlerini getirdi. Şema sürümü 7: 1.1.0 yedekleri ve telefondaki veriler açılışta kendiliğinden göç eder.

## Sahibin kararları

| Kimlik | Karar | Neden önemli | Durum |
|---|---|---|---|
| **FT-002** | Telefonlara dağıtılan resmi APK hangi anahtarla imzalanıyor, anahtar ve parola nerede saklanıyor? 0.8.0'ın imzası `CN=FotoTakip Local`, sertifika SHA-256 `794e8cb3…acc03`. | Aynı anahtar olmadan güncelleme telefondakinin üstüne kurulmaz. Uygulamayı silmek gerekir ve telefondaki günlük yedek de silinir. | Engelli · İ |

## Açık işler

### FT-004 · A · Arka plan servisi: telefonda kanıt
**Durum:** Telefon testi bekliyor
1.0.0 ön plan servisini, isteğe bağlı açılışta başlatmayı ve uyanık tutmayı getirdi. Sonraki değişiklik iki eksiği kapattı: açılışta başlatma ya da uyanık tutma seçilince **pil optimizasyonu muafiyeti** isteniyor; açılışta başlatma açıksa sunucu **uygulama güncellendikten sonra** da kendiliğinden başlıyor.
**Kalan kabul kriteri:** Telefonda denendi: ekran kapalıyken 30 dakika boyunca başka bir cihazdan erişilebiliyor (cihaz ve Android sürümü yazılı). Galaxy S25 Ultra ile denenmeli; Samsung uygulamaları "uyku moduna" alabiliyor.

### FT-001 · Y · APK derlemesi CI'da
**Durum:** Kapanmaya hazır
`android/build.sh` depodan APK üretiyor (burada denendi). CI'da `android` işi var: `BackupCipherTest` çalışıyor, APK test anahtarıyla derleniyor ve 7 gün saklanan bir çıktı olarak yükleniyor. JavaScript denetimi artık `web/` altındaki bütün `.js` dosyalarını kapsıyor (`imza.js` daha önce denetlenmiyordu).
**Kalan kabul kriteri:** `main` üzerindeki CI çalışmasının yeşil olması (dalda yeşildi).

### FT-015 · G · İşlem geçmişi: telefonda kanıt
**Durum:** Telefon testi bekliyor
1.4.0 sunucu ve arayüz testleriyle geldi.
**Kabul:** Telefonda sahip hesabıyla Yönetim → Sistem → İşlem geçmişi açıldı; bir kişinin rolü değiştirildi, yanlış parolayla giriş denendi ve ikisi de listede kişi, saat ve önceki → yeni değerle göründü. 390 px genişlikte taşma yok.

### FT-014 · S · Çöp kutusu: telefonda kanıt
**Durum:** Telefon testi bekliyor
1.2.0 sunucu ve arayüz testleriyle geldi.
**Kabul:** Telefonda bir iş silindi, bildirimdeki "Geri al" ile ve Sistem → Çöp kutusu bölümünden geri alındı; sahip hesabıyla kalıcı silindi. Ekran görüntüsü 390 px genişlikte taşmıyor.

### FT-007 · Y · APK'yı Releases'a taşı
**Durum:** Engelli (FT-002)
APK ve kaynak zip `apk-v0.8.0` dalına commit'lenmiş. Dikkat: `android/build.sh`, cloudflared Termux deposundan kalkarsa yedek kaynak olarak bu daldaki APK'yı commit kimliğiyle indiriyor. Dal silinmeden önce bu yedek kaynak Releases'a taşınmalı.
**Kabul:** Sürümler GitHub Releases'ta, SHA256SUMS ile; `build.sh`'nin yedek kaynağı Releases adresini gösteriyor; dal silme kararı Sahip'in.

### FT-008 · S · Doğrulama: yol haritası maddeleri 1–9
**Durum:** Hazır
`docs/yol-haritasi.md` "1–9 için temel akışlar mevcut" diyor. Her madde için test ya da telefonda kanıt yok.
**Kabul:** Her madde için yapıldığını gösteren bir test ya da eksikliğini gösteren bir not. Eksikler yeni FT olarak açılır.

### FT-012 · Y · Commit kimliği
**Durum:** Hazır · İ
`c941290` commit'i kişisel e-postayla yazılmış. Geçmiş yeniden yazılmayacak.
**Kabul:** Sahip yerel `git config user.email` ayarını GitHub'ın `noreply` adresine çeviriyor.

## Kapananlar

| Kimlik | İş | Nasıl kapandı |
|---|---|---|
| FT-003 | 0.8.0'ın derleme araçları kimde? | Soru geçersizleşti: 1.0.0 derlemeyi `android/build.sh` ile depoya aldı. |
| FT-005 | Dışarıdan alınmış yedekten geri yükleme | 1.0.0 ZIP, 1.1.0 parola korumalı FTK. Bozuk ya da yabancı arşiv reddediliyor, çözülen veri doğrulanmadan kullanılmıyor. |
| FT-009 | Yol haritası madde 1 (klavye) | 0.8.0'da `fitKeyboard` geldi; telefonda kanıt FT-008 kapsamında. |
| FT-010 | Geri yüklemeden sonra eski kopyayı temizle | 1.0.0 `storage.cleanup_previous()`. Testi FT-006'da. |
| FT-013 | `main` için kural seti | Sahip kararı (13 Ara 2026): kural seti ve PR zorunluluğu yok, değişiklikler doğrudan `main`'e gönderiliyor. Tek otomatik kontrol CI. |
| FT-006 | Android testlerinin eksikleri | 1.2.0: `cleanup_previous` (yalnızca etkin kopya kalıyor, geçiş olmadıysa `original` korunuyor), `/api/admin/import` (çerezsiz 403, yönetici 403, oturumsuz 401) ve `runtime.zip` düzeninde (`boot.py` + `fototakip/` + `web/`) uçtan uca açılış testi. |
| FT-011 | QR imza çizimi yazma kilidi dışında | 1.0.0: çizim kilit dışında, bilet kilit altında yeniden doğrulanıyor. |
