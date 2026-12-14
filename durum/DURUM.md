# Toplayıcı durumu

Son çalışma: **2026-12-14T22:55:05+03:00** (Türkiye saati)

| Kaynak | Durum | İstekler (HTTP, satır) | Üst üste hata |
|---|---|---|---|
| İzmir BB sebze-meyve hali | ✅ okundu | 200, 84; 204, 0 | 0 |
| İzmir BB balık hali | ✅ okundu | 204, 0; 200, 71 | 0 |
| Hal Kayıt Sistemi (Ticaret Bakanlığı), yalnızca ilk sayfa | ❌ okunamadı — URLError: <urlopen error [Errno -3] Temporary failure in name resolution> | - | 1 |
| Konya BB meyve-sebze hali | ✅ okundu | 200, 68 | 0 |
| Resmî Gazete günlük fihrist | ✅ okundu | 200, 12 | 0 |

## Öneriler
- Yeni açılan: 21 (yerelmasi_yok_ic_anadolu_2026)
- Daha önce açılmış (yeniden açılmadı): 3

## Eşleşmeyen hal adları (hata değil; `toplayici/eslestirme.json`'a eklenebilir)
- izmir_balik: `KILIC (DONUK)`, `SUDAK (TATLI) #TATLI`

Kaynak atfı: İzmir Büyükşehir Belediyesi Açık Veri Portalı (acikveri.bizizmir.com), CC BY 4.0 lisansıyla.
