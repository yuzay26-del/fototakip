# FotoTakip geliştirme yol haritası

## 2.1.1 uygulama durumu

- [x] Türkçe, İngilizce, Almanca ve Hollandaca arayüz. FotoTakip tarayıcı dilini algılar. Profil → Dil seçimi cihazda saklanır. Takip, teklif, belge doğrulama ve imza sayfaları ziyaretçinin dilini kullanır.

## 2.0.0 uygulama durumu

- **59** Yönetim → Sistem'de sahibin açtığı ticari modüller varsayılan olarak kapalıdır. Yöneticiler kart, merkez depo, zimmet, hareket ve QR etiketi işlemlerini yapar. Lider ve teknisyen kendi zimmetinden görebildiği işe malzeme kaydeder. İş maliyeti yöneticilere gösterilir. Toplam stok kritik seviyenin altına indiğinde yöneticiler bildirim alır. Kamera ile tarama kapsam dışıdır.
- **60** Teklifte miktar, fiyat, satır indirimi ve KDV sunucuda kuruşla hesaplanır. Teklif belgesi PDF olarak yazdırılabilir ve mevcut belge numarası ile QR doğrulamasını kullanır. Onay, süreli ve iptal edilebilir müşteri bağlantısından ad ve açık onayla alınır. Onaylı tekliften tek işlemle iş açılır ve kalemleri maliyet planına kopyalanır. Madde kapsamında açık iş kalmadı.
- **61** İş veya onaylı tekliften alacak oluşturulur, ödeme kayıtları bakiyeyi ve durumu günceller. Liste müşteri, durum ve vade ile süzülür. Müşteri profili bakiyeyi gösterir. Vadesi üç gün içinde dolacak veya geçmiş açık alacaklar günde bir kez yöneticilere hatırlatılır. Ödeme alma ve banka/kart entegrasyonu kapsam dışıdır.

## 1.9.0 uygulama durumu

- **11** Beklemede durumunda yedi nedenden biri seçilir. Diğer için açıklama zorunludur. Neden iş kartında, geçmişte ve filtrede yer alır. Hatırlatma tarihinden itibaren iş beklediği sürece sorumlu ve üstleri günde bir uygulama içi bildirim alır. Madde kapsamında açık iş kalmadı.
- **15** Yönetici iş şablonunda yetenek, başlık, açıklama, kontrol listesi, tür bazında zorunlu fotoğraf sayısı, tahmini süre ve öncelik tanımlar. Yeni işe uygulanan fotoğraf şartları işte saklanır ve kapanışta denetlenir. Şablon yönetimi işlem geçmişine yazılır. Madde kapsamında açık iş kalmadı.
- **14** Alt görevler kendi sorumlusu, durumu ve fotoğraflarıyla iş yetkilerine göre görünür. Ana iş kartı görünür görevlerin ilerlemesini gösterir. Açık alt görevler ana işin kapanışını engeller. Ana işi çöpe taşıma, geri alma ve kalıcı silme alt görevleri de kapsar. Madde kapsamında açık iş kalmadı.

## 1.8.0 uygulama durumu

- **36** Tek iş ve toplu teslim ile fotoğraflı müşteri önizlemeleri korunur. Günlük personel, haftalık yönetim, aylık işletme, gecikme, müşteri ve garanti raporları kullanıcının görebildiği işlerden hazırlanır. Yeni raporlar yazdırılabilir HTML ve Excel uyumlu CSV sunar. Malzeme bilgisi mevcut teslim formunda yer alır. Bağımsız malzeme raporu açık.
- **37** Sahip ve yöneticiler kendi günlük ya da haftalık rapor zamanını sunucu yerel saatine göre seçer. Arka plan işçisi açılan, tamamlanan, geciken, bekleyen ve ertesi gün planlanan işleri ekip yüküyle özetler. Her hesap aynı gün en fazla bir rapor alır. Çıktılar uygulama içindeki duyuru kutusundan açılır.
- **38** Teslim belgeleri ve raporlar numara ile kanonik kaynak içeriğinin SHA-256 özetini alır. Tünel çalışıyorsa çıktıda doğrulama QR kodu yer alır. Tünel kapalıyken belge numarası kullanılır. Aynı takip bağlantısında içerik değişene kadar aynı belge numarası kullanılır. Her belge için son 20 doğrulama anahtarı saklanır. Doğrulama, belgenin kaydını ve iş bilgilerinin düzenleme anından beri değişip değişmediğini denetler. Önceki sürümlerde üretilen çıktılar ile PDF dosyasının kendi baytlarının doğrulanması açık.

## 1.7.0 uygulama durumu

- **31** Müşteri profilinde şube, bina, blok ve bölümler hiyerarşik olarak yönetilir. İşe isteğe bağlı lokasyon atanır. Adı iş kartında, ayrıntısında, aramada ve müşteri takip sayfasında yer alır. Harita lokasyonun koordinatı yoksa müşteri konumunu kullanır. Madde kapsamında açık iş kalmadı.
- **33** Tamamlanan işin takip bağlantısı üzerinden hizmet, personel, zamanında teslim ve genel deneyim puanlanır, isteğe bağlı yorum eklenir. Değerlendirme bağlantı süresi içinde güncellenebilir. Düşük puanlar sorumlunun üstlerine duyuru olarak gider. Sonuçlar iş ayrıntısında, müşteri profili ortalamasında ve yönetim panelinde görünür. Madde kapsamında açık iş kalmadı.

## 1.6.0 uygulama durumu

- **32** İş ayrıntısından 1, 7 veya 30 günlük müşteri takip bağlantısı oluşturulur, görüntülenme bilgileri izlenir ve bağlantı iptal edilebilir. Müşteri uygulama kurmadan açıklamayı, durumu, planlanan teslimi, izinli fotoğrafları ve imzalı tamamlanan işin yazdırılabilir teslim özetini açar.
- **58** Müşteri sayfası yalnızca paylaşılan işi gösterir. Fotoğraf adresleri kısa ömürlüdür, üstveri sunucuda ayıklanır ve teslim özeti yalnızca müşteriye açık alanları kullanır. İmza tüneli üzerinden ekip girişi kapalı kalır.

İlk 9 madde saha kullanımından gelen talepleri, 10–62 arasındaki maddeler ise ek önerileri ve bu taleplerin ayrıntılarını içerir. Sürüm numaraları planlama önerisidir. Kesin yayın tarihleri ve kapsamları henüz belirlenmedi.

## 1.5.0 uygulama durumu

- **30** Müşteri profili adres, yetkili, iletişim, konum ve notlarla birlikte iş sayılarını, en yeni 50 işi, en yeni 24 fotoğrafı, aktif ve biten garantileri ve imzalı teslim belgelerini gösteriyor. Profildeki iş kayıtları kullanıcının görünürlük yetkilerine göre süzülüyor.
- Müşteri başına tek adres ve konum var. Çoklu lokasyon ve memnuniyet kaydı sonraki maddelerde açık.

## 1.4.0 uygulama durumu

- **56** İşlem geçmişi var (`fototakip/audit.py`, şema 8). Kişi, rol, ekip, yetenek, durum, parola sıfırlama, iş yetkileri, sistem ayarları, tünel ve yapay zekâ bağlantıları, DNS, müşteri ve yetenek kayıtları, çöp kutusu (taşıma, geri alma, kalıcı ve süresi dolan silme), toplu işlemler, yedek indirme, telefon yedeği ve geri yükleme planı kişi, zaman, önceki ve yeni değerle kaydedilir. Gizli değerler yalnızca "değişti" olarak yazılır. Yalnızca sahip görür; türe göre süzülür ve sayfalanır. Kayıtlar 365 gün ve en fazla 20 000 satır tutulur.
- **57** Hatalı girişler, pasif hesapla giriş denemeleri ve giriş kilitlenmesi işlem geçmişine düşer. Dışarıdan doldurulmasın diye hatalı giriş kayıtları dakikada 60 ile sınırlı. Cihaz adı, biyometri ve iki aşamalı doğrulama hâlâ açık.
- İşin kendi alan değişiklikleri (son tarih, öncelik, atama, durum) iş ekranındaki geçmişte kalır; 56'nın "gerekçe" alanı yalnızca kapanış ve retlerde zorunlu.

## 1.3.0 uygulama durumu

- **42** Günlük ve dışa aktarılan ZIP arşivlerinde kayıtların işaret ettiği dosyalar, boyutlar, SQLite bütünlüğü ve arşiv CRC değerleri denetleniyor. Bu kontroller fotoğrafların görsel kalitesini veya tüm bozulma türlerini saptamaz.
- Android’de yedi yedekleme günü, tarih seçimi, geri yükleme öncesi kurtarma ve cihaz anahtarıyla şifreleme eklendi. Otomatik Drive yüklemesi, ayarlanabilir saklama süresi ve harici klasöre zamanlanmış kopyalama açık.

## 1.2.0 uygulama durumu

- **49** Çöp kutusu var. Silinen iş hiçbir listede, aramada ya da canlı olay akışında görünmez. İş silme hakkı olan yönetici Yönetim → Sistem → Çöp kutusu bölümünden işi geri alır. Silme bildiriminde "Geri al" düğmesi de var. Saklama süresi (7, 14, 30, 60 ya da 90 gün, varsayılan 30) dolunca iş fotoğrafları ve imzasıyla birlikte kendiliğinden kalıcı silinir. Kalıcı silmeyi ve süreyi yalnızca sahip yönetir. Silme ve geri alma iş geçmişine yazılır. Çöpte işi olan müşteri silinemez.
- 49'un "yanlış işlemi geri alma" kısmı yalnızca silme için var. Alan düzenlemelerini geri alma açık.

## 1.1.0 uygulama durumu

- **41 ve 58** Yeni çevrimdışı fotoğraflar kullanıcıya bağlandı. Sunucu da yükleme sırasında hesabı kontrol ediyor. Hata alan gönderimler korunuyor. Eski, sahipsiz kuyruk kayıtlarını otomatik gönderme kapatıldı. Fotoğraf dosyaları artık çevrimdışı önbellekten gösterilmiyor. Çevrimdışı iş listesi cihazda kalabildiğinden ortak cihazlarda çıkış yapın.
- **42** Android Drive aktarımında parola korumalı FTK ve eski ZIP dosyalarından dönüş var. Günlük şifreli dış klasör yedeği, otomatik Drive aktarımı ve saklama süresi ayarları açık.
- **57** Profilde oturumların başlangıç ve bitiş tarihleri, tekil ve toplu kapatma var. Canlı olay akışı da oturumu yeniden doğruluyor. Cihaz adı, biyometri ve ikinci doğrulama aşaması henüz yok.
- Aşağıda 1.0.0 için belirtilen diğer eksikler sürüyor.

## 1.0.0 uygulama durumu

- 1–9 için temel akışlar mevcut. Duyurular uygulama içindeki panoda gösterilir. Teslim raporunda tarayıcı veya Android yazdırma ekranından PDF kaydedilebilir. Sayfa sayısı içerik miktarına bağlıdır.
- 10–23, 34–36 ve 44–50 kapsamında bekleme nedeni, ek kapanış kontrolleri, alt işler, tekrarlı bakım, iş kopyalama, rol ayarları, uygunluk, zamanlanmış duyurular, okundu ve onay takibi, garanti, toplu işlemler, kayıtlı filtreler ve taslak desteği var. Tekrarlanan duyurular, uygulama kapalıyken anlık bildirim ve eksiksiz geri alma hâlâ açık.
- 39–43 için Android sunucusu, isteğe bağlı açılışta başlatma, yerel ağ, tünel, günlük yerel yedek ve Drive üzerinden ZIP aktarımı mevcut. Şifreli otomatik bulut yedeği, iki yönlü çevrimdışı eşitleme ve uygulama içi güncelleme açık.
- 1.0.0'da 24–33, 37–38 ve 51–62 açık kaldı. Bunlar arasında belge doğrulama, gelişmiş raporlar, yapay zekâ önerileri ve ticari modüller vardı.

## Önerilen sürüm sırası

| Hedef | Öncelik | Kapsam |
|---|---|---|
| v0.7 | Kritik | Klavye, müşteri seçimi, iş atama ve kapatma |
| v0.8 | Kritik | APK sunucusu, tünel, yedekleme ve güncelleme |
| v0.9 | Yüksek | Yönetim panelleri, yetki matrisi ve işlem menüleri |
| v1.0 | Yüksek | Bildirimler, duyurular, iş akışı ve kararlılık |
| v1.1 | Yüksek | PDF, raporlama ve müşteri yönetimi |
| v1.2 | Yüksek | Çevrimdışı çalışma ve veri eşitleme |
| v1.3 | Orta | QR kod, garanti ve periyodik bakım |
| v1.4 | Orta | Yapay zekâ destekli özellikler |
| v2.0 | İsteğe bağlı | Stok, teklif, tahsilat ve ticari modüller |

## Sahadan gelen talepler

1. **Klavye açıldığında otomatik kaydırma · Kritik.** Uzun menü ve formlarda odaklanan alanı klavyenin üstüne kaydır. Kullanıcı alan değiştirdiğinde yeni alanı ve ilgili seçenekleri görünür tut.
2. **Bağımsız APK tüneli · Kritik.** Cloudflared veya eşdeğer bir çözümü uygulamayla birlikte sun. Kullanıcı Termux kurmadan ve komut çalıştırmadan tüneli yönetebilsin.
3. **Müşteri seçimi · Kritik.** Yeni işte ilk müşteri dışındaki kayıtlar da seçilebilsin. Form yenilendiğinde seçim korunsun ve iş seçilen müşteriye kaydedilsin.
4. **Yönetici ve kullanıcı panelleri · Yüksek.** Menüleri, özetleri ve işlemleri kişinin rolüne ve yetki kapsamına göre göster.
5. **Hiyerarşik duyurular · Yüksek.** Yönetici yetkisi altındaki kişilere, ekiplere veya tüm alt birimlere anlık ya da ileri tarihli toplu bildirim gönderebilsin. Alıcılar duyuruları kendi panolarında görebilsin.
6. **Atamada otomatik geçiş · Kritik.** Açık iş birine atandığında otomatik olarak Devam Ediyor sütununa geçsin. Fiilî çalışma başlangıcını ayrıca kaydet.
7. **Uzun basma menüsü · Yüksek.** İş kartına uzun basıldığında yalnızca o iş ve kullanıcı için izin verilen işlemleri göster. Aynı menüye üç nokta düğmesinden de erişilebilsin.
8. **Zorunlu kapanış açıklaması · Kritik.** Yönetici dâhil hiç kimse açıklama girmeden iş kapatamasın. Boşluklardan oluşan metni reddet. Kuralı tüm işlerde, toplu işlemlerde ve sunucuda uygula. Gerekçeyi, kişiyi ve zamanı geçmişe kaydet.
9. **Fotoğraflı teslim PDF’i · Yüksek.** Müşterinin bilmesi gereken süreci, yapılan işlemleri, sonucu ve fotoğrafları okunaklı biçimde mümkünse tek A4 sayfasında sun. Gerektiğinde ek sayfa kullan ve kurum içi notları dışarıda bırak.

## İş yönetimi ve otomasyon

10. **İş durumları.** Açık, Devam Ediyor, Sahada, Beklemede, Onay Bekliyor, Revizyon, Tamamlandı ve İptal Edildi durumlarını ayır. Atama ile sahada çalışmaya başlama saatlerini ayrı raporla.
11. **Bekleme nedenleri.** Malzeme, yedek parça, müşteri, hava koşulları, başka ekip veya yönetici onayı gibi nedenler ve hatırlatma tarihi sun. Diğer seçeneğinde açıklama iste.
12. **Kapatma kontrolleri.** Her kapanışta açıklamayı, iş türüne göre fotoğraf, kontrol listesi, imza ve onayı denetle. Eksikleri kaydet. Başarılı teslim, gerekçeli eksik kapatma ve iptali ayrı raporla.
13. **Tekrarlayan işler.** Günlük, haftalık veya aylık bakım görevleri oluştur. Otomatik atama, yaklaşan bakım bildirimi ve önceki bakım kayıtlarına erişim sun.
14. **Alt görevler.** Ana işi farklı personellere dağıtılabilen, ayrı fotoğrafları ve durumları olan görevlere böl.
15. **Şablonlar.** İş türüne göre zorunlu fotoğrafları, kontrol listesini, tahmini süreyi ve gereken yetenekleri tanımla.

## Yönetim ve yetki

16. **Organizasyon yapısı.** İşletme kendi sahip, yönetici, bölge, ekip lideri, teknisyen, yardımcı personel, operasyon, muhasebe ve denetçi rollerini ihtiyacına göre düzenleyebilsin.
17. **Yetki matrisi.** İş oluşturma, atama, kapatma, silme, müşteri ve personel yönetimi, rapor, duyuru ve sistem ayarlarını ayrı ayrı yetkilendir. Her istekte sunucu kullanıcının ilgili kayda erişimini doğrulasın.
18. **Yönetici merkezi.** Durum sayaçları, gecikmeler, acil atamalar, onaylar ve ekip iş yükünü tek ekranda göster. Yeni iş ve duyuru kısayolları ekle.
19. **Personel ekranı.** Bugünkü, yeni, geciken, yakındaki ve bekleyen işleri, duyuruları, hızlı kamerayı ve günlük özeti öne çıkar.
20. **Uygunluk.** Müsait, iş başında, molada, yolda, meşgul, izinli ve mesai dışı durumlarını göster. İzin veya mesai dışı atamalarda yöneticiyi uyar.

## Bildirim ve iletişim

21. **Bildirim merkezi.** Atama, değişiklik, mesaj, duyuru, teslim tarihi, gecikme, onay, revizyon ve sistem bildirimlerini ayır.
22. **Okundu ve onaylandı takibi.** İletim, okunma ve açık onayı kişi bazında ayrı göster. Önemli duyurular için “Okudum ve anladım” seçeneği sun.
23. **Zamanlanmış gönderim.** Tarih, saat, tekrar, mesai ve teslim hatırlatmaları tanımla. Planlanan gönderiler düzenlenip iptal edilebilsin. Gecikmeler üst yöneticiye bildirilebilsin.
24. **İş konuşmaları.** Metin, fotoğraf, ses, dosya ve kişi etiketlemeyi iş kaydında tut. Yönetici notları ile müşteriyle paylaşılabilecek açıklamaları ayır.

## Fotoğraf ve saha

25. **Fotoğraf kayıtları.** Orijinali koru. Varsa çekim zamanı, yükleme zamanı, personel, izinli konum, kamera veya galeri kaynağı ve iş aşamasını kaydet. Konum ve zamanı tek başına kesin kanıt sayma.
26. **Karşılaştırma.** Aynı açıyı yakalamak için saydam referans, yan yana ve kaydırmalı görünüm, yakınlaştırma, işaretleme ve PDF eşleştirmesi sun.
27. **Kalite kontrolü.** Bulanık, karanlık, yinelenen veya eksik fotoğraflar için uyar. Görüntüleme kopyalarını boyutlandırıp sıkıştır.
28. **Sesle iş oluşturma.** Konuşmadan müşteri, sorun, öncelik, sorumlu ve teslim tarihini çıkar. Kaydetmeden önce kullanıcıya doğrulat.
29. **QR ile saha geçmişi.** Müşteri, konum veya cihaz kodundan yetki dâhilinde önceki arızalar, bakım, garanti ve yeni iş ekranına ulaş.

## Müşteri yönetimi

30. **Müşteri profili.** Adres, yetkili, iletişim, konum, işler, fotoğraflar, teslim belgeleri, garanti ve özel notları bir araya getir.
31. **Çoklu lokasyon.** Aynı müşterinin şube, bina, blok ve bağımsız bölümlerini ayrı kaydet.
32. **Takip bağlantısı.** Müşteriye uygulama kurmadan durum, planlanan teslim, izinli fotoğraflar, açıklama ve belge gösteren süreli, iptal edilebilir bağlantı sun.
33. **Memnuniyet.** Hizmet, personel, zamanında teslim ve genel deneyim için puan ve yorum al. Düşük puanı yöneticiye bildir.
34. **Garanti ve tekrar arıza.** Garanti süresini kaydet. Benzer arızada önceki işi göster ve olası garanti kapsamı için uyar.

## PDF ve raporlama

35. **Teslim formu düzeni.** Üstte logo, firma iletişimi, iş numarası, müşteri ve adres yer alsın. Ardından sorun, başlangıçtan teslime zaman çizelgesi, öncesi–süreç–sonrası fotoğrafları, yapılan işlemler ve malzemeler gelsin. Son bölümde sonuç, eksikler, öneriler, garanti, sorumlu personel, onaylar, imzalar ve belge QR kodu bulunsun.
36. **Rapor türleri.** Teslim, teknik servis, günlük personel, haftalık yönetim, aylık işletme, gecikme, malzeme, müşteri ve garanti raporları üret.
37. **Otomatik raporlar.** Seçilen saatte açılan, tamamlanan, geciken, bekleyen ve ertesi güne planlanan işleri ekip yüküyle özetle. PDF ve Excel uyumlu çıktı sun.
38. **Belge doğrulama.** Benzersiz belge numarası ve QR kod üzerinden belgenin kaynağını ve sonradan değişip değişmediğini doğrulama olanağı sağla.

## APK ve altyapı

39. **Sunucu yönetimi.** Başlatma, durdurma, durum, adres kopyalama, QR ile ekip bağlantısı, bağlı cihazlar ve yeniden bağlanma işlemlerini APK içinde sun. Terminal hatalarını kullanıcıya uygulanabilir mesajlarla açıkla.
40. **Bağlantı modları.** Kişisel kullanım, aynı Wi-Fi üzerinden ekip erişimi ve internet erişimini ayrı seçenekler yap. Dış erişimde güçlü kimlik doğrulama ve şifreli bağlantı kullan.
41. **Çevrimdışı çalışma.** Bağlantısızken mevcut işleri görüntüleme, iş oluşturma, fotoğraf, açıklama, durum ve imza kaydını destekle. Bağlantı dönünce eşitle ve çakışan değişiklikleri veri kaybetmeden çöz.
42. **Yedekleme ve geri yükleme.** Günlük şifreli yedekleri uygulama dışındaki seçili klasöre veya isteğe bağlı buluta kaydet. Bütünlüğü denetle, saklama süresini yönet ve yeni telefona aktarımı kolaylaştır. Uygulama kaldırıldığında yerel kayıtlar silinebilir.
43. **Güncelleme.** Sürüm kontrolü, değişiklik notları, güncelleme öncesi yedek ve imza doğrulaması sun. Verileri koruyan güncellemeler için imzalama anahtarını güvenli sakla.

## Arayüz ve kullanım kolaylığı

44. **Kart işlem menüsü.** Uzun basma veya üç noktayla açılan alt menüde yetkiye göre düzenleme, yeniden atama, durum, öncelik, tarih, fotoğraf, not, bekletme, onay, ret, PDF, arşivleme ve silme işlemlerini göster.
45. **Çoklu seçim.** Atama, öncelik, tarih, raporlama ve arşivlemeyi toplu yap. Her kaydın yetki ve kapanış koşullarını ayrıca kontrol et.
46. **Arama ve filtreler.** Müşteri, personel, iş numarası, tarih, öncelik, durum, konum, yetenek, fotoğraf varlığı ve gecikmeye göre ara. Sık kullanılan filtreleri kaydet.
47. **İş kartları.** Fotoğraf, öncelik, numara, mesaj ve kontrol sayıları, müşteri, sorumlu ve kalan süreyi göster. İlerlemeyi tamamlanan maddelerden veya alt görevlerden hesapla.
48. **Taslak kaydı.** Arama geldiğinde, uygulama kapandığında veya geri dönüldüğünde yarım kalan formu geri getir.
49. **Geri alma ve çöp kutusu.** Yanlış işlemleri geri almaya ve silinen işleri belirli süre içinde kurtarmaya izin ver. Kalıcı silmeyi özel yetkiyle sınırla.
50. **Android kolaylıkları.** Klavye kaydırması, geri tuşu, tek elle kullanım, büyük yazı, yüksek kontrast, dokunsal geri bildirim, ana ekran kısayolları, bileşenler ve bildirimden işe geçişi destekle.

## Yapay zekâ destekli öneriler

51. **Personel önerisi.** Yetenek, mesafe, iş yükü, çalışma saatleri, uygunluk ve geçmiş işleri değerlendir. Atamaya yönetici karar versin.
52. **Teslim özeti.** Fotoğraf, konuşma ve işlem geçmişinden müşteri açıklaması taslağı hazırla. Personel doğrulamadan paylaşma.
53. **Fotoğraf ön değerlendirmesi.** Olası kategori, uzmanlık, eksik görüntüler, görünür değişiklikler ve ek kontrol noktaları öner.
54. **Gecikme tahmini.** İş yükü ve kalan süreye göre riskli teslimleri önceden yöneticiye bildir.
55. **Yönetici asistanı.** Günlük tamamlanan işler, gecikmeler, bakım sayıları ve ekip uygunluğu gibi soruları yalnızca erişim izni olan kayıtlardan yanıtla.

## Güvenlik ve denetim

56. **İşlem geçmişi.** Yönetici işlemleri dâhil önemli değişikliklerde kişi, tarih, alan, önceki ve yeni değer ile gerekçeyi kaydet.
57. **Oturum ve cihazlar.** Bağlı cihazları listele. Uzaktan çıkış, parmak izi, isteğe bağlı iki aşamalı doğrulama, başarısız giriş sınırı ve ayrılan personelin erişimini sonlandırma özellikleri sun.
58. **Veri gizliliği.** Müşteri ve fotoğraf erişimini yetkilendir. PDF’lerde özel notları gizle. Konum kullanımını açıkla ve KVKK uyumunu destekleyen saklama ve silme ayarları sun.

## İsteğe bağlı ticari modüller

59. **Malzeme ve stok.** Depo, personel stoğu, kullanılan malzemeler, kritik stok, iş maliyeti, barkod ve QR takibi sağla.
60. **Teklif ve maliyet.** İşçilik, malzeme, indirim ve vergileri hesapla. PDF teklifi oluştur ve müşteri onayıyla işe dönüştür.
61. **Tahsilat.** Bekleyen, kısmi, tamamlanmış ve vadeli ödemeleri, müşteri bakiyelerini ve hatırlatmaları yönet.
62. **Araç ve ekipman.** Araç atama, zimmet, bakım, kilometre, yakıt, gider, hasar ve teslim tutanaklarını izle.

## Öncelikli on yatırım

| Sıra | Konu | İlgili maddeler |
|---|---|---|
| 1 | Bağımsız ve güvenilir APK | 2, 39, 40, 43 |
| 2 | Yedekleme ve veri kurtarma | 42, 49 |
| 3 | Çevrimdışı çalışma | 41 |
| 4 | Gerekçeli, denetlenebilir kapanış | 8, 12, 56 |
| 5 | Hiyerarşi ve yönetici kontrol merkezi | 4, 16–18 |
| 6 | Fotoğraflı teslim PDF’i | 9, 35, 38 |
| 7 | İş mesajları ve bildirimler | 5, 21–24 |
| 8 | Tekrarlayan bakım | 13, 15 |
| 9 | QR ile ekipman ve müşteri geçmişi | 29–31, 34 |
| 10 | Personel ve iş yükü yönetimi | 20, 51, 54 |
