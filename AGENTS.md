# FotoTakip: yapay zeka ajanları için rehber

Bu depoda çalışan ajanlar (Claude Code ve benzerleri) **iş almadan önce** `fototakip-yonetim` skill'ini ve `docs/is-panosu.md`'yi okur: panoda olmayan iş yapılmaz; her ajan gerekirse her dosyaya dokunabilir ama her değişiklik açıklaması doldurulmuş bir PR'dan geçer (`main`'e doğrudan gönderim yok); her iş tek dalda, tek PR'da yapılır, birleştirmeyi proje sahibi yapar. Sonra ilgili skill okunur. Skill'ler `.claude/skills/` altındadır:

| Skill | Ne zaman |
|---|---|
| `fototakip-yonetim` | İş alma, iş dağıtma, PR açma ve denetleme; açıklama şartı, şeritler, "bitti" tanımı, insan onayı gereken kararlar |
| `fototakip-gelistirme` | Kod değişikliği, test, göç, proje haritası |
| `fototakip-yetki` | Rol, izin, izolasyon, yeni API ucu |
| `fototakip-tasarim` | Ekran, bileşen, stil, simge |
| `fototakip-kurulum` | Termux kurulumu, güncelleme, sıfırlama, kurulum hataları |
| `fototakip-yayin` | Değişikliği telefona ve GitHub'a teslim etme |

Değişmez kurallar: yalnızca Python standart kütüphanesi; istemcide derleme ve CDN yok; görünmeyen kayıt 404; her değişiklikte testler ve `tools/proje-haritasi/uret.py --check`.
