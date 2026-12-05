#!/usr/bin/env python3
"""Yıllık üretim rakamı denetçisi: FAOSTAT toplu dosyası yenilenmiş mi?

Her çalışmada yalnızca dosyanın "son değişiklik" tarihine bakar (tek, gövdesiz istek).
Tarih değişmişse dosyayı indirir, Türkiye satırlarını okur ve `araclar/uretim.json`
içindeki ürünlerin son yıllarını karşılaştırır. Fark varsa ÖNERİ açar (öneri dalı +
Pull Request ya da Issue); hiçbir şeyi kendisi yayınlamaz.

Kurallar:
- Yalnızca yıl penceresinin tamamı "A — Official figure" bayraklı kalemler alınır;
  yeni yılın rakamı resmî değilse o ürün eski hâliyle kalır.
- Rakam yorumlanmaz: fiyat ya da neden-sonuç cümlesi üretilmez.
- Ağ hatası çalışmayı düşürmez; art arda hata sayısı durum dosyasına yazılır ve
  eşik aşılınca bir kez uyarı kaydı (Issue) açılır.

  python toplayici/uretim.py --durum-dizini _durum/durum [--kuru]
Yalnızca Python standart kütüphanesi kullanılır.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import urllib.error
import urllib.request
import zipfile
from datetime import date
from email.utils import parsedate_to_datetime
from pathlib import Path

BURASI = Path(__file__).resolve().parent
KOK = BURASI.parent
sys.path.insert(0, str(BURASI))
sys.path.insert(0, str(KOK / "araclar"))

import kaynaklar as K   # noqa: E402
import toplayici as T   # noqa: E402

DURUM_DOSYASI = "uretim.json"
GIRDI = Path("araclar") / "uretim.json"
AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


# --------------------------------------------------------------------------
# Ağ
# --------------------------------------------------------------------------
def son_degisim(url: str, ayar: dict) -> str:
    """Dosyanın Last-Modified başlığı (gövde indirilmez)."""
    istek = urllib.request.Request(url, method="HEAD", headers={"User-Agent": ayar["kullanici_araci"]})
    with urllib.request.urlopen(istek, timeout=ayar["zaman_asimi_sn"]) as r:
        deger = r.headers.get("Last-Modified")
    if not deger:
        raise K.KaynakHatasi("yapı değişmiş: Last-Modified başlığı yok")
    return deger


def dosya_indir(url: str, ayar: dict) -> bytes:
    istek = urllib.request.Request(url, headers={"User-Agent": ayar["kullanici_araci"]})
    with urllib.request.urlopen(istek, timeout=max(120, ayar["zaman_asimi_sn"])) as r:
        return r.read()


# --------------------------------------------------------------------------
# Ayrıştırma (ağdan bağımsız)
# --------------------------------------------------------------------------
def zip_ayristir(govde: bytes, alan_kodu: str) -> dict[str, dict]:
    """Toplu dosyadan ülkenin üretim (ton) satırları: {kalem_kodu: {"ad", "deger": {yıl: ton}, "bayrak": {yıl: harf}}}."""
    try:
        arsiv = zipfile.ZipFile(io.BytesIO(govde))
    except zipfile.BadZipFile:
        raise K.KaynakHatasi("yapı değişmiş: dosya zip değil") from None
    adlar = [a for a in arsiv.namelist() if a.lower().endswith(".csv") and "noflag" not in a.lower()
             and not any(x in a for x in ("AreaCodes", "ItemCodes", "Elements", "Flags"))]
    if len(adlar) != 1:
        raise K.KaynakHatasi(f"yapı değişmiş: beklenen tek veri dosyası bulunamadı ({len(adlar)} aday)")
    with arsiv.open(adlar[0]) as f:
        return csv_ayristir(io.TextIOWrapper(f, encoding="latin-1", newline=""), alan_kodu)


def csv_ayristir(akis, alan_kodu: str) -> dict[str, dict]:
    okur = csv.DictReader(akis)
    gerekli = {"Area Code", "Item Code", "Item", "Element", "Unit"}
    if not gerekli <= set(okur.fieldnames or []):
        raise K.KaynakHatasi("yapı değişmiş: beklenen sütunlar yok")
    yil_sutunlari = sorted(int(a[1:]) for a in okur.fieldnames if len(a) == 5 and a[0] == "Y" and a[1:].isdigit())
    if not yil_sutunlari:
        raise K.KaynakHatasi("yapı değişmiş: yıl sütunu yok")
    sonuc: dict[str, dict] = {}
    for s in okur:
        if s["Area Code"].strip() != alan_kodu or s["Element"].strip() != "Production" or s["Unit"].strip() != "t":
            continue
        deger, bayrak = {}, {}
        for y in yil_sutunlari:
            v = (s.get(f"Y{y}") or "").strip()
            if v:
                try:
                    deger[y] = round(float(v))
                except ValueError:
                    continue
                bayrak[y] = (s.get(f"Y{y}F") or "").strip()
        sonuc[s["Item Code"].strip()] = {"ad": s["Item"].strip(), "deger": deger, "bayrak": bayrak}
    if not sonuc:
        raise K.KaynakHatasi(f"yapı değişmiş ya da ülke yok: alan kodu {alan_kodu} için üretim satırı bulunamadı")
    return sonuc


def resmi_pencere(kalem: dict, yil_sayisi: int) -> dict[str, int] | None:
    """Tamamı resmî (A) bayraklı, art arda en yeni `yil_sayisi` yıl; yoksa None."""
    for son in sorted(kalem["deger"], reverse=True):
        yillar = range(son - yil_sayisi + 1, son + 1)
        if all(kalem["bayrak"].get(y) == "A" and y in kalem["deger"] for y in yillar):
            return {str(y): kalem["deger"][y] for y in yillar}
    return None


def kalem_kodu(kayit: dict) -> str:
    return str(kayit["fao_kalem"]).split()[0]


def karsilastir(girdi: dict, fao: dict[str, dict], yil_sayisi: int) -> tuple[dict, list[dict], list[str]]:
    """(yeni ürün sözlüğü, değişiklik listesi, atlananlar). Mevcut pencere daha yeniyse geri gidilmez."""
    yeni, degisen, atlanan = {}, [], []
    for uid, kayit in girdi["urunler"].items():
        yeni[uid] = kayit
        kalem = fao.get(kalem_kodu(kayit))
        if kalem is None:
            atlanan.append(f"{uid}: kaynakta kalem bulunamadı ({kayit['fao_kalem']})")
            continue
        pencere = resmi_pencere(kalem, yil_sayisi)
        if pencere is None:
            atlanan.append(f"{uid}: {yil_sayisi} yıllık resmî rakam dizisi yok")
            continue
        eski = kayit["yillar"]
        if pencere == eski:
            continue
        if max(pencere) < max(eski):
            atlanan.append(f"{uid}: kaynaktaki son resmî yıl ({max(pencere)}) mevcut veriden eski")
            continue
        yeni[uid] = {**kayit, "yillar": pencere}
        ortak = sorted(set(pencere) & set(eski))
        son, onceki = pencere[max(pencere)], pencere[str(int(max(pencere)) - 1)]
        degisen.append({
            "id": uid, "eski": eski, "yeni": pencere, "yeni_yil": max(pencere) > max(eski),
            "duzeltilen": [y for y in ortak if pencere[y] != eski[y]],
            "olagandisi": onceki > 0 and not (1 / 3 <= son / onceki <= 3),
        })
    return yeni, degisen, atlanan


# --------------------------------------------------------------------------
# Dosyalara uygulama (araclar/icerik_aktar.py ile aynı alan düzeni)
# --------------------------------------------------------------------------
def urun_alani(girdi: dict, kayit: dict) -> dict:
    return {
        "birim": girdi["birim"], "kapsam": kayit.get("kapsam"),
        "yillar": [{"yil": int(y), "miktar": m} for y, m in sorted(kayit["yillar"].items())],
        "kaynak_adi": girdi["kaynak_adi"], "kaynak_link": girdi["kaynak_link"],
        "arastirma_tarihi": girdi["arastirma_tarihi"],
    }


def _yaz(yol: Path, veri) -> None:
    yol.write_text(json.dumps(veri, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def uygula(kok: Path, girdi: dict) -> list[str]:
    """Girdi dosyasını ve ürün dosyalarındaki `uretim` alanını yazar; değişen ürün dosyalarını döndürür."""
    _yaz(kok / GIRDI, girdi)
    degisen = []
    for uid, kayit in girdi["urunler"].items():
        yol = kok / "kaynak" / "urunler" / f"{uid}.json"
        urun = json.loads(yol.read_text(encoding="utf-8"))
        alan = urun_alani(girdi, kayit)
        if urun.get("uretim") != alan:
            urun["uretim"] = alan
            _yaz(yol, urun)
            degisen.append(uid)
    return degisen


# --------------------------------------------------------------------------
# Öneri metni
# --------------------------------------------------------------------------
def _ton(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def oneri_metni(degisen: list[dict], atlanan: list[str], adlar: dict, dosya_tarihi: date, url: str, kontrol: str) -> str:
    s = [f"FAOSTAT üretim dosyası yenilendi (dosya tarihi: {dosya_tarihi.day} {AYLAR[dosya_tarihi.month - 1]} {dosya_tarihi.year}). "
         f"**{len(degisen)} üründe** Türkiye üretim rakamı değişti.", "",
         "| Ürün | Değişiklik | Önceki son yıl | Yeni son yıl |", "|---|---|---|---|"]
    for d in degisen:
        e_son, y_son = max(d["eski"]), max(d["yeni"])
        tur = []
        if d["yeni_yil"]:
            tur.append(f"yeni yıl: {y_son}")
        if d["duzeltilen"]:
            tur.append("düzeltilen yıl: " + ", ".join(d["duzeltilen"]))
        if d["olagandisi"]:
            tur.append("⚠ bir önceki yıla göre 3 kattan fazla fark")
        s.append(f"| {adlar.get(d['id'], d['id'])} | {'; '.join(tur) or 'yıl penceresi'} | "
                 f"{e_son}: {_ton(d['eski'][e_son])} t | {y_son}: {_ton(d['yeni'][y_son])} t |")
    if atlanan:
        s += ["", "Değiştirilmeyenler (eski rakamlarıyla kaldı):"] + [f"- {a}" for a in atlanan]
    s += ["", "## Kaynak ve kural",
          f"- Kaynak: FAO, FAOSTAT — Crops and livestock products, toplu dosya: {url}",
          "- Yalnızca yıl penceresinin tamamı \"A — Official figure\" (ülkenin resmî bildirimi) bayraklı kalemler alındı.",
          "- Rakam yorumlanmadı; fiyat ya da neden-sonuç cümlesi yok.",
          "", "## Ne yapmalısın?",
          "Kaynak resmî olduğu için bu öneri, kontrol geçtiyse birleştirilebilir (Claude'dan yapmasını isteyebilirsin). "
          "\"⚠\" işaretli satır varsa birleştirmeden önce o rakama bakılmalı.",
          "", kontrol,
          "", "_Bu öneri toplayıcı tarafından kurallara göre açıldı (yapay zekâ kullanılmadı)._"]
    return "\n".join(s)


# --------------------------------------------------------------------------
# Ana akış
# --------------------------------------------------------------------------
def calistir(durum_dizini: Path, kuru: bool, bugun: date, github=None, kok: Path = KOK,
             ayar_yolu: Path = BURASI / "ayarlar.json", baslik_oku=son_degisim, indir=dosya_indir, cikti=print) -> dict:
    tum_ayar = json.loads(Path(ayar_yolu).read_text(encoding="utf-8"))
    ayar, istek = tum_ayar["uretim"], tum_ayar["istek"]
    durum = T.json_oku(durum_dizini / DURUM_DOSYASI, {})
    rapor = {"calisma_zamani": T.simdi(), "sonuc": None, "ayrinti": None}

    def bitir(sonuc: str, ayrinti: str | None = None, **ek) -> dict:
        rapor.update(sonuc=sonuc, ayrinti=ayrinti)
        durum.update(son_calisma=rapor["calisma_zamani"], son_sonuc=sonuc, son_ayrinti=ayrinti, **ek)
        if not kuru:
            T.json_yaz(durum_dizini / DURUM_DOSYASI, durum)
        cikti(f"Üretim rakamları: {sonuc}" + (f" — {ayrinti}" if ayrinti else ""))
        return rapor

    if not ayar.get("acik", True):
        return bitir("kapali")
    try:
        degisim = baslik_oku(ayar["url"], istek)
        if degisim == durum.get("dosya_degisim"):
            return bitir("degisiklik_yok", f"dosya aynı ({degisim})", ardisik_hata=0)
        fao = zip_ayristir(indir(ayar["url"], istek), str(ayar["alan_kodu"]))
        dosya_tarihi = parsedate_to_datetime(degisim).date()
    except (K.KaynakHatasi, urllib.error.URLError, TimeoutError, ConnectionError, OSError, ValueError) as e:
        sayi = durum.get("ardisik_hata", 0) + 1
        esik = ayar.get("uyari_ardisik_hata", 7)
        if sayi == esik and github is not None and not kuru:
            try:
                github.issue_ac(f"Üretim rakamı kaynağı {esik} gündür okunamıyor [uretim_okunamiyor_{bugun:%Y%m}]",
                                f"FAOSTAT toplu dosyası art arda {esik} çalışmada okunamadı.\n\nSon hata: `{str(e)[:300]}`\n\n"
                                f"Adres: {ayar['url']}\n\nUygulamadaki üretim rakamları eski hâliyle kalır; takvim etkilenmez.")
            except Exception:
                pass
        return bitir("hata", str(e)[:300], ardisik_hata=sayi)

    girdi = json.loads((kok / GIRDI).read_text(encoding="utf-8"))
    urunler, degisen, atlanan = karsilastir(girdi, fao, int(ayar["yil_sayisi"]))
    if not degisen:
        return bitir("guncel", f"dosya yenilenmiş ama Türkiye rakamları aynı ({len(atlanan)} ürün atlandı)",
                     ardisik_hata=0, dosya_degisim=degisim)

    yeni_girdi = {**girdi, "urunler": urunler, "arastirma_tarihi": bugun.isoformat(),
                  "kaynak_adi": ayar["kaynak_adi"].format(surum=f"{dosya_tarihi.day} {AYLAR[dosya_tarihi.month - 1]} {dosya_tarihi.year}")}
    son_yil = max(max(d["yeni"]) for d in degisen)
    ilk_yil = int(son_yil) - int(ayar["yil_sayisi"]) + 1
    kimlik = f"uretim_{son_yil}_{dosya_tarihi:%Y%m%d}"
    baslik = f"Türkiye üretim rakamları güncellendi ({ilk_yil}–{son_yil}, {len(degisen)} ürün)"
    adlar = {}
    for d in degisen:
        try:
            adlar[d["id"]] = json.loads((kok / "kaynak" / "urunler" / f"{d['id']}.json").read_text(encoding="utf-8"))["ad"]
        except (OSError, ValueError, KeyError):
            pass

    def govde(kontrol: str) -> str:
        return oneri_metni(degisen, atlanan, adlar, dosya_tarihi, ayar["url"], kontrol)

    if kuru or github is None:
        cikti(f"\n=== KURU: açılacak öneri ===\nBaşlık: Öneri: {baslik} [{kimlik}]\n"
              f"{govde('(kuru çalıştırma: doğrulama öneri açılırken yapılır)')}\n=== son ===")
        return bitir("kuru_gosterildi", f"{len(degisen)} ürün")
    try:
        if github.onceden_var_mi(kimlik):
            return bitir("zaten_var", kimlik, ardisik_hata=0, dosya_degisim=degisim)
        tur, no = github.pr_ac(kimlik, str(GIRDI).replace("\\", "/"), yeni_girdi, baslik, govde,
                               hazirla=lambda agac: uygula(agac, yeni_girdi))
    except Exception as e:                      # öneri açılamadı: dosya tarihi kaydedilmez, yarın yeniden denenir
        return bitir("hata", f"öneri açılamadı: {e}"[:300], ardisik_hata=durum.get("ardisik_hata", 0) + 1)
    return bitir("oneri_acildi", f"{tur} #{no}: {len(degisen)} ürün", ardisik_hata=0, dosya_degisim=degisim,
                 son_oneri={"kimlik": kimlik, "tur": tur, "no": no, "tarih": bugun.isoformat()})


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Yıllık üretim rakamı denetçisi (öneri açar, asla yayınlamaz).")
    p.add_argument("--kuru", action="store_true", help="Kuru çalıştırma: öneri açma, durum yazma")
    p.add_argument("--durum-dizini", type=Path, default=KOK / "durum")
    p.add_argument("--bugun", default=None, help="YYYY-MM-DD (deneme için)")
    a = p.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    bugun = date.fromisoformat(a.bugun) if a.bugun else K.bugun_tr()
    calistir(a.durum_dizini, a.kuru, bugun, github=None if a.kuru else T.GitHub(KOK))
    return 0


if __name__ == "__main__":
    sys.exit(main())
