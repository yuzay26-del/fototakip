---
name: fototakip-yonetim
description: FotoTakip'te iş almadan, iş dağıtmadan, PR açmadan ya da bir PR'ı denetlemeden önce kullan; açıklama şartı, şeritler, iş panosu, "bitti" tanımı, denetim listesi ve insan onayı gereken kararlar burada.
---

# FotoTakip çalışma düzeni

Bu düzen, oturumdan oturuma hafıza taşımayan ajanların aynı projede birbirini ezmeden çalışması için var. Tek doğru kaynak depodur: **`docs/is-panosu.md`** (ne yapılacak) ve bu dosya (nasıl yapılacak).

## Roller

| Rol | Kim | Yetkisi |
|---|---|---|
| **Sahip** | Proje sahibi (insan) | Birleştirme, yayın, imza anahtarı, sürüm kararı, veri silme, öncelik değişikliği. Son söz onundur. |
| **Lider** | Lider ajan | Panoyu yönetir, işi şeritlere göre sınıflar, PR'ları denetler, kural yazar. Özellik kodu yazmaz; yalnızca küçük denetim düzeltmeleri yapar. Birleştirmez. |
| **Ajan** | Görevlendirilen ajan | Panodaki tek bir işi yapar, açıklamalı PR açar, kanıt sunar. |

## Temel kural: her dosyaya dokunulabilir, açıklamasız değişiklik giremez

Sahibin kararı: **her ajan kodun tamamına müdahale edebilir, açıklama yazmak şartıyla.** Bunun iki sonucu var:

1. Dosya kilidi yok. Android işi yapan ajan sunucu koduna, testlere ya da belgelere de dokunabilir.
2. Açıklamanın taşındığı yer **PR**'dır. `main`'e doğrudan gönderim yoktur; her değişiklik `.github/pull_request_template.md` doldurulmuş bir PR'dan geçer. Açıklamasız, yalnızca commit başlığıyla gelen değişiklik denetimden geçmez.

Açıklama şunları içermeden yeterli sayılmaz:

- **Ne değişti:** Değişen davranış, kullanıcının göreceği fark.
- **Neden:** Hangi pano işi (`FT-NNN`) ya da hangi hata için.
- **Dokunulan alanlar:** Aşağıdaki şeritlerden hangilerine dokunuldu. İşin şeridi dışında kalan her dosya için bir satır gerekçe.
- **Risk:** Veri, yetki, yedek, imza ya da Android servisine dokunuluyorsa ne bozulabilir ve nasıl denendi.

## Şeritler

Şeritler dosya kilidi değil, **işin türü**dür: işin hangi skill'le yapılacağını ve denetimde neye bakılacağını belirler. Bir iş tek bir şeritle etiketlenir; değiştirdiği dosyalar birden çok şeride yayılabilir.

| Şerit | Kod | Asıl alanı | Önce okunacak skill |
|---|---|---|---|
| Android | **A** | `android/`, derleme betikleri | `fototakip-gelistirme` |
| Sunucu | **S** | `fototakip/*.py` | `fototakip-gelistirme`, `fototakip-yetki` |
| Arayüz | **U** | `web/` | `fototakip-tasarim` |
| Güvenlik | **G** | Yalnızca okur ve denetler; bulgu yazar | `fototakip-yetki` |
| Test | **T** | `tests/` | `fototakip-gelistirme` |
| Yayın | **Y** | `README.md`, `docs/`, `scripts/`, sürüm numarası, `.github/` | `fototakip-yayin`, `fototakip-kurulum` |

Sürüm numarası (`fototakip/__init__.py`, `web/sw.js`, README durum satırı) üç yerde birlikte yükseltilir ve PR açıklamasında ayrıca belirtilir. Paralel dallarda sürüm yükseltmek çakışma üretir; tercihen yayın öncesi tek bir Y işiyle yapılır.

## Bir işin yaşamı

1. **Pano:** İş `docs/is-panosu.md`'de `FT-NNN` kimliğiyle, şeridiyle ve kabul kriterleriyle yazılıdır. Panoda olmayan iş yapılmaz.
2. **Dal:** Bir iş = bir dal = bir PR. Dal en güncel `main`'den açılır. Ortam başka bir dal adı dayatıyorsa o kullanılır, PR başlığı `FT-NNN:` ile başlar.
3. **İş:** Kabul kriterlerinin hepsi karşılanır. Kriterde olmayan "iyileştirme" eklenmez; panoya öneri olarak yazılır.
4. **PR:** `.github/pull_request_template.md` doldurulur; açıklama şartı karşılanır. Çalıştırılan komutlar çıktılarıyla birlikte konur. `main`'e doğrudan gönderilmez.
5. **Denetim:** Lider aşağıdaki listeyle denetler. Yetki, oturum, tünel, imza ya da yedek kodu değiştiyse G şeridi de denetler.
6. **Karar:** Birleştirmeyi Sahip yapar. Pano durumu `Birleşti` olur.

## "Bitti" tanımı

Aşağıdakilerin hepsi doğru değilse iş bitmemiştir:

- [ ] PR açıklaması açıklama şartını karşılıyor: ne, neden, dokunulan alanlar ve gerekçeleri, risk.
- [ ] `python3 -m unittest discover -s tests` geçiyor (Pillow'lu ve `PYTHONPATH=/yok/PIL-engeli` ile Pillow'suz).
- [ ] `python3 tools/proje-haritasi/uret.py --check` geçiyor.
- [ ] `node --check` her değişen `.js` dosyasında geçiyor.
- [ ] Yeni davranışın, düzeltmeden önce **kırmızı**, sonra **yeşil** olan bir testi var. Test yazılamıyorsa nedeni PR'da yazıyor.
- [ ] `android/` değiştiyse APK depodaki betikle derlendi (FT-001 bitene kadar: "derlenemedi" açıkça yazılır).
- [ ] Telefonda denenmediyse PR'da **"Telefonda denenmedi"** yazıyor. Denendiyse cihaz modeli ve Android sürümü yazıyor.
- [ ] Kullanıcıya görünen davranış değiştiyse README ya da ilgili skill güncellendi.
- [ ] Commit yazarında kişisel e-posta yok (`git log --format='%an <%ae>' -1`).

## Denetim listesi (lider ve G şeridi)

PR'ı şu sırayla oku; ilk "hayır"da dur ve gerekçeli değişiklik iste:

1. **Açıklama ve kapsam:** Açıklama şartı karşılanmış mı? Panodaki işin şeridi dışında değişen her dosyanın gerekçesi yazılı mı? Gerekçesiz değişiklik ayrı bir işe ayrılır.
2. **Kanıt:** Komut çıktıları gerçek mi? Kırmızı → yeşil testi gösterilmiş mi?
3. **Veri:** Şema değiştiyse göç (`MIGRATIONS`) var mı? Geri yükleme, eski yedeklerle uyumlu mu? Veri silen kod geri alınabilir mi?
4. **Yetki:** Yeni uç `perms` ile denetleniyor mu? Görünmeyen kayıt **404** mü? Kimlik doğrulamasız uç (`auth_required=False`) eklendiyse G şeridi onayı var mı?
5. **Gizli bilgi:** Anahtar, token, parola, kişisel bilgi, imza anahtarı ya da ikili dosya (APK, zip, veritabanı) commit'lenmiş mi?
6. **Kurallar:** Yalnızca standart kütüphane mi? İstemcide CDN ya da derleme adımı var mı?
7. **Telefon:** Android'e dokunan değişiklik telefonda denenmeden "çalışıyor" diye sunulmuş mu?

## Sahip onayı olmadan yapılmayacaklar

- PR birleştirmek, onaylamak, `main`'e doğrudan göndermek.
- Sürüm yayınlamak, APK dağıtmak, GitHub Release oluşturmak.
- İmza anahtarı üretmek, değiştirmek ya da paylaşmak.
- Veri ya da dal silmek, geçmişi yeniden yazmak (`--force`).
- Kullanıcıya, müşteriye ya da herkese açık bir yere mesaj göndermek.

## Yasaklar

- Testi atlamak, devre dışı bırakmak ya da beklentisini zayıflatarak yeşile çevirmek.
- APK, zip, veritabanı gibi ikili dosyaları depoya koymak. APK'lar GitHub Releases'a gider.
- İmza anahtarını (`*.jks`, `keystore.properties`) ya da herhangi bir sırrı commit'lemek.
- "Telefonda denenmedi" bilgisini saklamak.

## Lider için: iş dağıtma kalıbı

Bir ajana verilen talimat tek başına yeterli olmalı, çünkü ajan bu konuşmayı görmez:

```
FT-NNN üzerinde çalış. Önce AGENTS.md'yi, .claude/skills/fototakip-yonetim/SKILL.md'yi
ve şeridinin skill'ini oku. docs/is-panosu.md'deki FT-NNN kabul kriterlerini karşıla.
Gerekirse her dosyaya dokunabilirsin; işin şeridi dışında değiştirdiğin her dosyanın
gerekçesini PR açıklamasına yaz. "Bitti" tanımındaki her maddeyi PR'da kanıtıyla göster.
main'e doğrudan gönderme. Birleştirme.
```

Dosya kilidi olmadığı için çakışmayı lider önler: aynı dosyalara dokunması beklenen iki iş aynı anda dağıtılmaz. Bağımlı işler sırayla dağıtılır.
