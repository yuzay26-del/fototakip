# FotoTakip iş panosu

Tek doğru kaynak. Çalışma düzeni: `.claude/skills/fototakip-yonetim/SKILL.md`. Uzun vadeli istekler: `docs/yol-haritasi.md` (buradaki işler oradan ve 0.8.0 denetiminden gelir).

**Durumlar:** `Engelli` (sahibin kararı ya da başka iş bekleniyor) · `Hazır` (dağıtılabilir) · `Sürüyor` · `Denetimde` · `Birleşti`
**Şeritler:** A Android · S Sunucu · U Arayüz · G Güvenlik · T Test · Y Yayın · **İ** İnsan (Sahip)

## Sahibin kararları (bunlar çözülmeden Android işleri teslim edilemez)

| Kimlik | Karar | Neden önemli | Durum |
|---|---|---|---|
| **FT-002** | 0.8.0'ı imzalayan anahtar (`CN=FotoTakip Local`, sertifika SHA-256 `794e8cb3…acc03`) kimde? | Aynı anahtar olmadan sonraki APK telefondakinin üstüne kurulmaz. Uygulamayı silmek gerekir ve telefondaki günlük yedek de silinir. | Engelli · İ |
| **FT-003** | 0.8.0'ı derleyen araçlar (Android için derlenmiş CPython 3.14.2, `entry.c` derleme adımı, APK paketleme) kimde? | Araçlar yoksa APK yeniden üretilemez. Yoksa derleme sıfırdan kurulacak (FT-001). | Engelli · İ |

## Kritik

### FT-001 · A · Derlemeyi depoya al
**Durum:** Engelli (FT-003)
0.8.0 APK'sı depodaki dosyalardan üretilemiyor; derleme araçları depoda değil.
**Kabul:**
- `android/build.sh` (ya da eşdeğeri) temiz bir Linux makinede, belgelenmiş ve sürümleri sabitlenmiş araçlarla imzasız bir APK üretiyor.
- Dışarıdan indirilen her parça (CPython, cloudflared, Android SDK) sürüm ve SHA-256 ile doğrulanıyor.
- İmzalama, depoya girmeyen anahtarla ayrı bir adım.
- `.github/workflows/` içinde APK'yı derleyen ve imzasız çıktıyı yükleyen bir iş var.
- `android/README.md` derleme adımlarını anlatıyor.

### FT-004 · A · Arka planda çalışan sunucu
**Durum:** Hazır (kod yazılabilir; teslim için FT-001 gerekir)
Sunucu yalnızca uygulama ekrandayken çalışıyor; ekip bağlantısı kopuyor, günlük yedek alınmıyor.
**Kabul:**
- Python sunucusu `specialUse` türünde bir ön plan servisinde çalışıyor; bildirimde durum ve "Durdur" düğmesi var.
- Ekran kapalıyken ve uygulama arka plandayken sunucu yanıt vermeye devam ediyor (uyanık tutma ve Wi-Fi kilidi).
- Telefon açılınca ve uygulama güncellenince servis kendiliğinden başlıyor.
- İlk açılışta pil optimizasyonu muafiyeti isteniyor.
- Telefonda denendi: ekran kapalıyken 30 dakika boyunca başka bir cihazdan erişilebiliyor (cihaz ve Android sürümü PR'da yazılı).

### FT-005 · S · Dışarıdan alınmış yedekten geri yükleme
**Durum:** Hazır
`android/storage.py` yalnızca telefonun kendi içindeki `daily.zip`'ten geri yüklüyor. Telefon kaybolursa Drive'daki yedek uygulamaya geri alınamıyor.
**Kabul:**
- Sahip, Drive'dan ya da dosyadan seçtiği bir yedek ZIP'ini geri yükleyebiliyor (sunucu ucu S'de, dosya seçici A'da ayrı bir iş olarak açılır).
- Mevcut dosya yolu ve bütünlük denetimleri aynen uygulanıyor; bozuk ya da yabancı ZIP reddediliyor.
- Geri yüklemeden önce mevcut verinin bir kopyası alınıyor.
- Testler: geçerli yedek, bozuk ZIP, yol kaçışı (`../`), eski şema sürümünden yedek.

### FT-006 · T · Android Python kodunun testleri
**Durum:** Hazır
`android/storage.py`, `android/boot.py` (cihaz geçidi) ve `android/lan.py` hiç test edilmiyor.
**Kabul:**
- `tests/test_android.py`: anlık yedek → geri yükleme, geçersiz ZIP reddi, `current` klasör değişimi.
- Cihaz geçidi: çerezsiz istek 403, doğru çerez geçer, tünel `Host`'u eşleşmeyen istek 403.
- LAN: yanlış `Host` başlığı 403, özel olmayan IP reddedilir.
- Testler, Python dosyalarının yanında `web/` olmadığı APK düzenini de kapsıyor (0.7.0'daki çökme bu nedenle olmuştu).

## Yüksek

### FT-007 · Y · APK'yı Releases'a taşı
**Durum:** Engelli (FT-001)
APK ve kaynak zip `apk-v0.8.0` dalına commit'lenmiş; depo her sürümde 20 MB büyür.
**Kabul:** Sürümler GitHub Releases'ta, SHA256SUMS ile. `apk-v0.8.0` dalını silme kararı Sahip'in.

### FT-008 · S · Doğrulama: yol haritası maddeleri 3, 6, 8
**Durum:** Hazır
0.8.0'da yapılmış olabilirler; kanıt yok.
**Kabul:** Her madde için yapıldığını gösteren bir test ya da olmadığını gösteren bir not. Madde 8 (zorunlu kapanış açıklaması) için `closing_reason` var; toplu işlemlerde ve boşluklardan oluşan metinde testi var mı, kontrol et. Eksikler yeni FT olarak açılır.

### FT-009 · U · Doğrulama: yol haritası madde 1 (klavye)
**Durum:** Hazır
`fitKeyboard` 0.8.0'da var. Telefonda uzun formda doğrulanmadı.
**Kabul:** 390×844 Playwright ekran görüntüleriyle ve mümkünse telefonda, alan değiştirildiğinde odaktaki alanın görünür kaldığı gösteriliyor.

## Orta

### FT-010 · S · Geri yüklemeden sonra eski veri klasörünü temizle
**Durum:** Hazır (FT-005 ile aynı dosya; birlikte dağıtılmaz)
Her geri yükleme telefonda bir veri kopyası daha bırakıyor.
**Kabul:** Başarılı geri yüklemeden sonra en fazla bir önceki kopya tutuluyor; testi var.

### FT-011 · S · QR imza çizimini yazma kilidinin dışına al
**Durum:** Hazır
`remote_signature`, PNG'yi `db.tx` içinde oluşturuyor; bu sırada diğer yazmalar bekliyor.
**Kabul:** Bilet doğrulaması kilit altında; çizim kilit dışında; kayıt yeniden kilit altında, bilet tek kullanımlık kalacak şekilde. Testi var. G denetimi gerekir.

### FT-012 · Y · Commit kimliği
**Durum:** Hazır · İ
`c941290` commit'i kişisel e-postayla yazılmış. Geçmiş yeniden yazılmayacak.
**Kabul:** Sahip yerel `git config user.email` ayarını GitHub'ın `noreply` adresine çeviriyor. `fototakip-yayin` skill'indeki kural yerinde.

## Birleşenler

_(henüz yok)_
