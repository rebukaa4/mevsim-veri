# Toplayıcı durumu

Son çalışma: **2026-12-02T00:50:57+03:00** (Türkiye saati)

| Kaynak | Durum | İstekler (HTTP, satır) | Üst üste hata |
|---|---|---|---|
| İzmir BB sebze-meyve hali | ✅ okundu | 204, 0; 200, 84 | 0 |
| İzmir BB balık hali | ✅ okundu | 204, 0; 204, 0; 200, 61 | 0 |
| Hal Kayıt Sistemi (Ticaret Bakanlığı), yalnızca ilk sayfa | ❌ okunamadı — KaynakHatasi: yapı değişmiş: bülten tarihi bulunamadı | 200, - | 2 |
| Konya BB meyve-sebze hali | ✅ okundu | 200, 108 | 0 |
| Resmî Gazete günlük fihrist | ✅ okundu | 200, 12; 200, 14 | 0 |

## Öneriler
- Yeni açılan: yok
- Daha önce açılmış (yeniden açılmadı): 0
- Bugün yeni bir işaret yok. Bu normaldir.

## Eşleşmeyen hal adları (hata değil; `toplayici/eslestirme.json`'a eklenebilir)
- izmir_balik: `TURNA (TATLI) #TATLI`

Kaynak atfı: İzmir Büyükşehir Belediyesi Açık Veri Portalı (acikveri.bizizmir.com), CC BY 4.0 lisansıyla.
