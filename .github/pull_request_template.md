## İş

FT-NNN · Şerit: A / S / U / G / T / Y

## Ne değişti

- (davranış ve kullanıcının göreceği fark)

## Neden

- (FT-NNN ya da düzeltilen hata)

## Risk

- (veri, yetki, yedek, imza, Android servisi etkileniyor mu; nasıl denendi)

## Kanıt

Çalıştırılan komutlar ve çıktıları:

```
python3 -m unittest discover -s tests
PYTHONPATH=/yok/PIL-engeli python3 -m unittest discover -s tests
python3 tools/proje-haritasi/uret.py --check
node --check web/app.js
```

- Düzeltmeden önce kırmızı, sonra yeşil olan test:
- Telefonda: denenmedi / denendi (cihaz, Android sürümü)

## İş şeridi dışında değişen dosyalar

Yok / `dosya`: gerekçe (her dosya için bir satır)

## Denetim

- [ ] Lider denetimi
- [ ] G şeridi denetimi (yetki, oturum, tünel, imza, yedek değiştiyse)
