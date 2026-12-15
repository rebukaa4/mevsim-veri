# Toplayıcı durumu

Son çalışma: **2026-12-16T02:41:33+03:00** (Türkiye saati)

| Kaynak | Durum | İstekler (HTTP, satır) | Üst üste hata |
|---|---|---|---|
| İzmir BB sebze-meyve hali | ✅ okundu | 204, 0; 200, 84 | 0 |
| İzmir BB balık hali | ✅ okundu | 204, 0; 204, 0; 200, 63 | 0 |
| Hal Kayıt Sistemi (Ticaret Bakanlığı), yalnızca ilk sayfa | ✅ okundu | 200, 9 | 0 |
| Konya BB meyve-sebze hali | ✅ okundu | 200, 68 | 0 |
| Resmî Gazete günlük fihrist | ❌ okunamadı — URLError: <urlopen error timed out> | - | 1 |

## Öneriler
- Yeni açılan: yok
- Daha önce açılmış (yeniden açılmadı): 3
- Bugün yeni bir işaret yok. Bu normaldir.

## Eşleşmeyen hal adları (hata değil; `toplayici/eslestirme.json`'a eklenebilir)
- izmir_balik: `SUDAK (TATLI) #TATLI`

Kaynak atfı: İzmir Büyükşehir Belediyesi Açık Veri Portalı (acikveri.bizizmir.com), CC BY 4.0 lisansıyla.
