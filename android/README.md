# FotoTakip Android 0.8.0

Android 8 ve üzeri ARM64 cihazlar için yerel WebView ve Python sunucusu. Uygulama açık tutulmalıdır. Android arka planda işlemi durdurabilir.

## Bağlantılar

Sahip hesabında **Yönetim → Sistem → Bağlantılar** bölümünü açın.

- **İmza tüneli** seçip başlatın. Tünel bağlandığında işin **Müşteri imzası → QR ile imza iste** düğmesini kullanın. Müşteri kendi kamerasıyla kodu okutur, iş numarası ve başlığını kontrol eder, adını yazıp imzasını çizer ve onaylar. Bu bir teslim kaydıdır. Kimlik doğrulanmaz ve nitelikli elektronik imza oluşturulmaz.
- Kod 10 dakika içinde bir kez kullanılabilir. Kodu gören kişi imza gönderebilir. Müşteri dışında kimseyle paylaşmayın. Yeni kod, iptal, işte değişiklik veya tünelin yeniden başlaması önceki kodu geçersiz kılar. Kapat düğmesi yalnız pencereyi kapatır.
- **Hızlı tünel** veya **Kendi alan adım** giriş sayfası ve uygulamayı internete açar. Ekip erişimi için bağlantı QR kodunu, Ekip bölümünde kullanıcıya özel QR düğmesini veya Profil bölümünde Giriş QR kodum seçeneğini kullanın. Kullanıcı parolası paylaşılmaz. Tünel trafiği Cloudflare üzerinden geçer.
- Yerel ağ erişimi isteğe bağlıdır. Şifrelenmemiş HTTP kullanır. Yalnız güvenilir ağlarda açın ve işiniz bittiğinde kapatın. İmza tüneli ayrı bir bağlantıdır.

## Yedekler

**Google Drive’a yedekle** bir ZIP oluşturur ve Google Drive uygulamasına salt okunur dosya izniyle iletir. Google Drive yüklü olmalıdır. Gerekirse Google oturumunu açın, hesabı ve klasörü kontrol edin, Kaydet’e dokunun. Yükleme sonucunu Drive’da kontrol edin. FotoTakip Google parolası veya Drive erişim anahtarı saklamaz. Her yükleme için kullanıcı etkileşimi gerekir.

Günlük yedek uygulama çalışırken telefonun özel alanına kaydedilir. En son kopya saklanır. Geri yükleme yalnız bu kopyayı kullanır. Yeniden başlatma için uygulamayı tamamen kapatıp açın. Oturumlar silinir, tünel ve API anahtarları yeniden girilir. Uygulamayı kaldırmadan önce harici yedek alın. Dışa aktarılan ZIP şifrelenmemiş müşteri bilgileri, fotoğraflar, hesap parola özetleri ve imzalar içerir. Oturumlar ve gizli entegrasyon anahtarları dahil edilmez.

## Paket bileşenleri

- CPython 3.14.2 aarch64-linux-android, Android SDK 35, minSdk 26.
- Cloudflared 2026.12.0 aarch64, Termux paket deposundan APK içine gömülür. Telefonda Termux kurulumu gerekmez. Paket SHA-256 değeri `6b234ee89fd0ebbe96f96db5b773ba5ffb0442d02f04341d66af2bf545e616bf`. Apache 2.0 lisansı APK içinde assets/cloudflared-LICENSE.txt dosyasındadır.
- qrcode-generator 1.4.4 (MIT), çevrimdışı QR oluşturma.
- Uygulama imzalama anahtarı, özel veriler ve harici derleme araçları kaynak arşivinde yer almaz.
