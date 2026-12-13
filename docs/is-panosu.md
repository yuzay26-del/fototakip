# FotoTakip iş panosu

Tek doğru kaynak. Çalışma düzeni: `.claude/skills/fototakip-yonetim/SKILL.md`. Uzun vadeli istekler: `docs/yol-haritasi.md`.

**Durumlar:** `Engelli` (sahibin kararı ya da başka iş bekleniyor) · `Hazır` (dağıtılabilir) · `Sürüyor` · `Denetimde` · `Birleşti` · `Kapandı`
**Şeritler:** A Android · S Sunucu · U Arayüz · G Güvenlik · T Test · Y Yayın · **İ** İnsan (Sahip). Şeritler işin türüdür, dosya kilidi değildir.

**Sahip kuralı (13 Ara 2026):** Her ajan kodun tamamına müdahale edebilir, açıklama yazmak şartıyla. Açıklama PR'da yazılır; `main`'e doğrudan gönderim yoktur.

Son denetim: **1.1.0** (`0dfa7c1`). 62 Python testi iki modda da geçiyor, `BackupCipherTest` geçiyor, `android/build.sh` temiz bir Linux ortamında, sıfırdan indirilen bağımlılıklarla APK üretiyor.

## Sahibin kararları

| Kimlik | Karar | Neden önemli | Durum |
|---|---|---|---|
| **FT-002** | Telefonlara dağıtılan resmi APK hangi anahtarla imzalanıyor, anahtar ve parola nerede saklanıyor? 0.8.0'ın imzası `CN=FotoTakip Local`, sertifika SHA-256 `794e8cb3…acc03`. | Aynı anahtar olmadan güncelleme telefondakinin üstüne kurulmaz. Uygulamayı silmek gerekir ve telefondaki günlük yedek de silinir. | Engelli · İ |
| **FT-013** | `main` için kural setini aç: PR zorunlu (onay sayısı 0), 7 CI kontrolü zorunlu, force push ve silme engelli, bypass listesi boş. Settings → Rules → Rulesets'ten elle; Codespaces jetonu bunu yapamaz (403). | Sahip kuralındaki açıklama şartını zorunlu kılan tek ayar bu. 0.8.0, 1.0.0 (1.703 satır) ve 1.1.0 açıklamasız, PR'sız, testsiz geldi. | Engelli · İ |

## Açık işler

### FT-004 · A · Arka plan servisi: telefonda kanıt
**Durum:** Denetimde (bu dalda)
1.0.0 ön plan servisini, isteğe bağlı açılışta başlatmayı ve uyanık tutmayı getirdi. Bu dal iki eksiği kapatıyor: açılışta başlatma ya da uyanık tutma seçilince **pil optimizasyonu muafiyeti** isteniyor; açılışta başlatma açıksa sunucu **uygulama güncellendikten sonra** da kendiliğinden başlıyor.
**Kalan kabul kriteri:** Telefonda denendi: ekran kapalıyken 30 dakika boyunca başka bir cihazdan erişilebiliyor (cihaz ve Android sürümü yazılı). Galaxy S25 Ultra ile denenmeli; Samsung uygulamaları "uyku moduna" alabiliyor.

### FT-001 · Y · APK derlemesi CI'da
**Durum:** Denetimde (bu dalda)
`android/build.sh` depodan APK üretiyor (burada denendi). Bu dal CI'a `android` işini ekliyor: `BackupCipherTest` çalışıyor, APK test anahtarıyla derleniyor ve 7 gün saklanan bir çıktı olarak yükleniyor. JavaScript denetimi artık `web/` altındaki bütün `.js` dosyalarını kapsıyor (`imza.js` daha önce denetlenmiyordu).
**Kalan kabul kriteri:** İlk CI çalışmasının yeşil olması.

### FT-006 · T · Android testlerinin eksikleri
**Durum:** Hazır
`tests/test_android.py` 1.0.0'da geldi: yerel ağ, tünel geçidi, günlük ve dış yedek, yeni telefon, bozuk ZIP.
**Kabul:**
- `storage.cleanup_previous()` için test: başarılı geri yüklemeden sonra en fazla bir önceki kopya kalıyor, `original` korunuyor.
- `/api/admin/import`: cihaz çerezi olmadan 403, kurulum bittikten sonra sahip olmayan kullanıcıyla 403 ya da 401.
- Python dosyalarının yanında `web/` olmayan APK düzeni (0.7.0'daki çökme bu yüzden olmuştu).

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
| FT-011 | QR imza çizimi yazma kilidi dışında | 1.0.0: çizim kilit dışında, bilet kilit altında yeniden doğrulanıyor. |
