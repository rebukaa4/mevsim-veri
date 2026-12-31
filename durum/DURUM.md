# Toplayıcı durumu

Son çalışma: **2026-12-31T14:27:28+03:00** (Türkiye saati)

| Kaynak | Durum | İstekler (HTTP, satır) | Üst üste hata |
|---|---|---|---|
| İzmir BB sebze-meyve hali | ✅ okundu | 200, 84 | 0 |
| İzmir BB balık hali | ✅ okundu | 204, 0; 200, 70 | 0 |
| Hal Kayıt Sistemi (Ticaret Bakanlığı), yalnızca ilk sayfa | ❌ okunamadı — URLError: <urlopen error _ssl.c:994: The handshake operation timed out> | - | 1 |
| Konya BB meyve-sebze hali | ✅ okundu | 200, 100 | 0 |
| Resmî Gazete günlük fihrist | ✅ okundu | 200, 30 | 0 |

## Öneriler
- Yeni açılan: yok
- Daha önce açılmış (yeniden açılmadı): 6
- Bugün yeni bir işaret yok. Bu normaldir.

## Eşleşmeyen hal adları (hata değil; `toplayici/eslestirme.json`'a eklenebilir)
- izmir_balik: `CUCUNA`

Kaynak atfı: İzmir Büyükşehir Belediyesi Açık Veri Portalı (acikveri.bizizmir.com), CC BY 4.0 lisansıyla.
