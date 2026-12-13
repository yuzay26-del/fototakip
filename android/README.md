# FotoTakip Android 1.3.0

Android 8 ve üzeri ARM64 cihazlar için yerel WebView ve Python sunucusu. Ekran kapansa da sunucu Android ön plan servisinde çalışır. Bildirim izni verildiğinde kalıcı bildirimden durdurabilirsiniz. **Yönetim → Sistem → Bağlantılar → Sunucu ayarları ve durdurma** altında açılışta başlatma ve işlemciyi uyanık tutma seçenekleri bulunur. İkisi de başlangıçta kapalıdır. Uyanık tutma pil tüketir. Biri açıldığında FotoTakip pil optimizasyonundan muafiyet ister; muafiyet olmadan Android ekran kapalıyken ağı keser ve ekip sunucuya ulaşamaz. Açılışta başlatma açıksa sunucu uygulama güncellendikten sonra da kendiliğinden başlar. Android pil kısıtlamaları, zorla durdurma ve üretici ayarları erişimi veya yedeklemeyi kesebilir.

## Bağlantılar

Sahip hesabında **Yönetim → Sistem → Bağlantılar** bölümünü açın.

- **İmza tüneli** seçip başlatın. Tünel bağlandığında işin **Müşteri imzası → QR ile imza iste** düğmesini kullanın. Müşteri kendi kamerasıyla kodu okutur, iş numarası ve başlığını kontrol eder, adını yazıp imzasını çizer ve onaylar. Bu bir teslim kaydıdır. Kimlik doğrulanmaz ve nitelikli elektronik imza oluşturulmaz.
- Kod 10 dakika içinde bir kez kullanılabilir. Kodu gören kişi imza gönderebilir. Müşteri dışında kimseyle paylaşmayın. Yeni kod, iptal, işte değişiklik veya tünelin yeniden başlaması önceki kodu geçersiz kılar. Kapat düğmesi yalnız pencereyi kapatır.
- **Hızlı tünel** veya **Kendi alan adım** giriş sayfası ve uygulamayı internete açar. Ekip erişimi için bağlantı QR kodunu, Ekip bölümünde kullanıcıya özel QR düğmesini veya Profil bölümünde Giriş QR kodum seçeneğini kullanın. Kullanıcı parolası paylaşılmaz. Tünel trafiği Cloudflare üzerinden geçer.
- Yerel ağ erişimi isteğe bağlıdır. Şifrelenmemiş HTTP kullanır. Yalnız güvenilir ağlarda açın ve işiniz bittiğinde kapatın. İmza tüneli ayrı bir bağlantıdır.

## Yedekler

**Google Drive’a şifreli yedekle** en az 12 karakterli ayrı bir parola ister, şifreli bir FTK dosyası oluşturur ve Google Drive uygulamasına salt okunur dosya izniyle iletir. Google Drive yüklü olmalıdır. Gerekirse Google oturumunu açın, hesabı ve klasörü kontrol edin, Kaydet’e dokunun. Yükleme sonucunu Drive’da kontrol edin. FotoTakip Google parolası veya Drive erişim anahtarı saklamaz. Her yükleme için kullanıcı etkileşimi gerekir.

Parolayı güvenli bir parola yöneticisinde saklayın. FotoTakip parolayı kaydetmez ve kayıp parolayı kurtaramaz. FTK biçimi PBKDF2-HMAC-SHA256 (600.000 yineleme, rastgele 16 bayt tuz) ve AES-256-GCM kullanır. Her blok ve bitiş kaydı doğrulanır. **Yedek indir** ile alınan normal ZIP şifresizdir.

### Telefonda geri yükleme

**Yönetim → Sistem → Bağlantılar → Telefonda günlük yedek** bölümünde günlük yedeklemeyi açın. Servis açıkken 15 dakikada bir kontrol edilir. Son yedi farklı yedekleme gününün birer kopyası tutulur. Aynı gün tekrar kaydetmek o günün kopyasını yeniler. Büyük arşivler için yeterli depolama alanı bırakın.

Yeni Android yerel kopyaları cihazdaki Android Keystore anahtarıyla korunur. Her kopya için ayrı rastgele parola üretilir. Şifreleme sonrasında içerik açılarak SHA-256 özeti karşılaştırılır. Eski ZIP kopyaları da okunur. **Telefonun kaybı veya uygulamanın kaldırılması durumunda yerel kopyalar kullanılamaz.** Drive’a şifreli yedek ayrıca ve elle gönderilmelidir.

Bir tarih seçip **Seçilen kopyayı geri yükle** düğmesine dokunun. Sunucuyu durdurup yeniden açmadan önce işlemi iptal edebilirsiniz. İlk kurulum dışında veri değiştirilmeden önce son durum için ayrı bir kurtarma kopyası oluşturulur. Sonraki geri yükleme bu kopyayı yeniler. Mevcut fotoğraf veya imza eksikse kurtarma kopyası yerine eski veri klasörü korunur. Bu klasör doğrudan menüden açılamaz. Şifreleme veya alan hatasında işlem durur ve mevcut veriler korunur. Yedekler oturumları, entegrasyon anahtarlarını ve henüz yüklenmemiş fotoğraf kuyruğunu içermez.

Yeni telefonda ilk kurulum ekranında **Drive veya telefondan yedek yükle** seçeneğine dokunun. Kurulu cihazda önce sahip hesabıyla Bağlantılar bölümünden mevcut verileri ayrıca yedekleyin. Android dosya seçicide Drive’dan veya telefondan FTK dosyasını seçin ve yedek parolasını yazın. Şifresiz ZIP dosyası için parola alanını boş bırakın. Yalnız kendi güvenilir yedeğinizi kullanın. Arşiv ve açılmış içerik için ayrı ayrı en fazla 8 GiB ve yeterli boş alan gerekir. Dosyalar ve veritabanı doğrulandıktan sonra sunucuyu durdurup uygulamayı yeniden açın. **Yeni sunucu açılınca önceki kayıtlar silinir.** Yedekteki kullanıcı bilgileriyle giriş yapın. Oturumlar silinir, tünel ve API anahtarları yeniden girilir. Uygulamayı kaldırmadan önce harici yedek alın. Dışa aktarılan ZIP şifrelenmemiş müşteri bilgileri, fotoğraflar, hesap parola özetleri ve imzalar içerir. Oturumlar ve gizli entegrasyon anahtarları dahil edilmez.

## Paket bileşenleri

- CPython 3.14.2 aarch64-linux-android, Android SDK 35, minSdk 26.
- Cloudflared 2026.12.0 aarch64, Termux paket deposundan APK içine gömülür. Telefonda Termux kurulumu gerekmez. Paket SHA-256 değeri `6b234ee89fd0ebbe96f96db5b773ba5ffb0442d02f04341d66af2bf545e616bf`. Apache 2.0 lisansı APK içinde assets/cloudflared-LICENSE.txt dosyasındadır.
- qrcode-generator 1.4.4 (MIT), çevrimdışı QR oluşturma.
- Uygulama imzalama anahtarı, özel veriler ve harici derleme araçları kaynak arşivinde yer almaz.

## 1.0.0 iş yönetimi

- İşler ekranında **Ekip iş yükü** bölümünü açıp bir kişiye dokunun. Sayılar seçili müşteri ve aramayla eşleşen, henüz tamamlanmamış işleri gösterir. Havuz, atanmamış aktif işlerdir.
- Teknisyenler **İşlerim** bölümünde kendi devam eden, yaklaşan ve biten işlerine ulaşır. Revizyon filtresi geri gönderilen işleri gösterir.
- İş kartına basılı tutun veya başlığın yanındaki üç noktaya dokunun. Bilgisayarda sağ tık da menüyü açar.
- Sahip hesabında **Yönetim → Sistem → İş yetkileri** altında rol seçin. Son tarih, öncelik, onay işlemleri ve silme seçenekleri rolün mevcut erişim sınırları içinde değiştirilebilir. Kapatma gerekçesi zorunlu kalır.

## Kaynaktan APK derleme

Linux x86_64 üzerinde OpenJDK 17 (keytool dahil), Python 3 ve pip, Bash, curl, OpenSSL, dpkg-deb, tar, zip ve unzip gerekir. Depo kökünden çalıştırın.

```bash
./android/build.sh
```

Betik SDK 35, ECJ, Zig, CPython ve cloudflared paketlerini indirir ve `dependencies.sha256` ile denetler. Termux deposundan eski paket kaldırılırsa önceki yayın içindeki aynı cloudflared dosyasını ayrı SHA-256 kontrolüyle kullanır. Önbellek için `FT_CACHE` belirtilebilir. Varsayılan çıktı `build/FotoTakip.apk` her derlemede yeni geçici test anahtarıyla imzalanır. Bu test paketi kurulu resmi sürümün üzerine yüklenemez.

Güncelleme imzası için mevcut özel anahtar ve parola dosyasını depo dışında saklayın. `FT_KEYSTORE`, `FT_PASS_FILE` ve isteğe bağlı `FT_OUTPUT` değişkenlerinde mutlak yollar kullanın. Kaynak koddan derleme, özgün imzalama anahtarını geri getirmez. APK dosyalarını Git geçmişine eklemeyin.

## Şifreleme testi

JDK kurulu bir bilgisayarda depo kökünde çalıştırın.

```bash
mkdir -p build/test
javac -d build/test android/BackupCipher.java tests/BackupCipherTest.java
java -cp build/test tr.fototakip.mobile.BackupCipherTest
```
