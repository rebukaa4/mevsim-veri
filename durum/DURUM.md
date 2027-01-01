# Toplayıcı durumu

Son çalışma: **2027-01-01T14:42:14+03:00** (Türkiye saati)

| Kaynak | Durum | İstekler (HTTP, satır) | Üst üste hata |
|---|---|---|---|
| İzmir BB sebze-meyve hali | ✅ okundu | 204, 0 | 0 |
| İzmir BB balık hali | ✅ okundu | 204, 0; 204, 0 | 0 |
| Hal Kayıt Sistemi (Ticaret Bakanlığı), yalnızca ilk sayfa | ❌ okunamadı — URLError: <urlopen error _ssl.c:994: The handshake operation timed out> | - | 2 |
| Konya BB meyve-sebze hali | ✅ okundu | 200, 100 | 0 |
| Resmî Gazete günlük fihrist | ❌ okunamadı — KaynakHatasi: yapı değişmiş ya da sayı yayımlanmamış: fihristte başlık bulunamadı | 200, - | 1 |

## Öneriler
- Yeni açılan: 27 (enginar_erken_ic_anadolu_2027)
- Daha önce açılmış (yeniden açılmadı): 6

Kaynak atfı: İzmir Büyükşehir Belediyesi Açık Veri Portalı (acikveri.bizizmir.com), CC BY 4.0 lisansıyla.
