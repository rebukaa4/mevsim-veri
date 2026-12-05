"""Yıllık üretim denetçisi testleri: ağ kullanmaz; sentetik FAOSTAT dosyası ve deponun kopyasıyla çalışır.

  python -m unittest discover -s toplayici/testler -v
"""
import io
import json
import shutil
import sys
import tempfile
import unittest
import zipfile
from datetime import date
from pathlib import Path

BURASI = Path(__file__).resolve().parent
TOP = BURASI.parent
KOK = TOP.parent
sys.path.insert(0, str(TOP))
sys.path.insert(0, str(KOK / "araclar"))

import kaynaklar as K  # noqa: E402
import uretim as U     # noqa: E402

GIRDI = json.loads((KOK / "araclar" / "uretim.json").read_text(encoding="utf-8"))
DEGISIM = "Wed, 23 Dec 2026 10:00:00 GMT"


def fao_zip(satirlar: dict, yillar=range(2019, 2026), ulke="223") -> bytes:
    """satirlar: {kalem_kodu: {yıl: (ton, bayrak)}} -> FAOSTAT biçiminde zip."""
    baslik = ["Area Code", "Area Code (M49)", "Area", "Item Code", "Item Code (CPC)", "Item", "Element Code", "Element", "Unit"]
    for y in yillar:
        baslik += [f"Y{y}", f"Y{y}F", f"Y{y}N"]
    cikti = [",".join(f'"{b}"' for b in baslik)]
    for kod, degerler in satirlar.items():
        for oge, birim, carpan in (("Area harvested", "ha", 0.1), ("Production", "t", 1)):
            s = [ulke, "'792", "Türkiye", kod, "'0", f"Kalem {kod}", "5510", oge, birim]
            for y in yillar:
                ton, bayrak = degerler.get(y, ("", ""))
                s += ["" if ton == "" else str(ton * carpan), bayrak, ""]
            cikti.append(",".join(f'"{x}"' for x in s))
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as z:
        z.writestr("Production_Crops_Livestock_E_Asia.csv", "\n".join(cikti).encode("latin-1", "replace"))
        z.writestr("Production_Crops_Livestock_E_Asia_NOFLAG.csv", "x")
        z.writestr("Production_Crops_Livestock_E_Flags.csv", "Flag,Description")
    return tampon.getvalue()


def mevcut_satirlar() -> dict:
    """Depodaki bugünkü rakamların aynısını taşıyan kaynak satırları."""
    s = {}
    for kayit in GIRDI["urunler"].values():
        s[U.kalem_kodu(kayit)] = {int(y): (m, "A") for y, m in kayit["yillar"].items()}
    return s


class SahteGitHub:
    def __init__(self, kok, onceden=(), pr_hatasi=None):
        self.kok, self.onceden, self.pr_hatasi = kok, set(onceden), pr_hatasi
        self.prler, self.issuelar = [], []

    def onceden_var_mi(self, kimlik):
        return kimlik in self.onceden

    def pr_ac(self, kimlik, yol, icerik, baslik, govde_uret, hazirla=None):
        if self.pr_hatasi:
            raise RuntimeError(self.pr_hatasi)
        degisen = hazirla(self.kok)
        self.prler.append((kimlik, baslik, govde_uret("kontrol geçti"), degisen))
        return "issue", 301

    def issue_ac(self, baslik, govde):
        self.issuelar.append((baslik, govde))
        return 401


class Ayristirma(unittest.TestCase):
    def test_yalnizca_ulkenin_ton_uretimi_okunur(self):
        govde = fao_zip({"560": {2024: (3468000, "A"), 2025: (3500000, "A")}})
        r = U.zip_ayristir(govde, "223")
        self.assertEqual(r["560"]["deger"][2025], 3500000)
        self.assertEqual(r["560"]["bayrak"][2024], "A")
        with self.assertRaises(K.KaynakHatasi):
            U.zip_ayristir(govde, "999")

    def test_bozuk_dosya_yapi_hatasi_verir(self):
        with self.assertRaises(K.KaynakHatasi):
            U.zip_ayristir(b"zip degil", "223")
        with self.assertRaises(K.KaynakHatasi):
            U.csv_ayristir(io.StringIO('"A","B"\n"1","2"\n'), "223")

    def test_resmi_pencere_en_yeni_tam_resmi_bes_yil(self):
        kalem = {"deger": {y: 100 + y for y in range(2019, 2026)}, "bayrak": {y: "A" for y in range(2019, 2026)}}
        self.assertEqual(list(U.resmi_pencere(kalem, 5)), ["2021", "2022", "2023", "2024", "2025"])
        kalem["bayrak"][2025] = "E"                      # son yıl tahmin: bir önceki resmî pencereye düşer
        self.assertEqual(list(U.resmi_pencere(kalem, 5)), ["2020", "2021", "2022", "2023", "2024"])
        kalem["bayrak"][2022] = "I"                      # ortada resmî olmayan yıl: 5 yıllık resmî dizi yok
        self.assertIsNone(U.resmi_pencere(kalem, 5))


class Karsilastirma(unittest.TestCase):
    def fao(self, satirlar):
        return U.zip_ayristir(fao_zip(satirlar), "223")

    def test_ayni_rakamlar_degisiklik_uretmez(self):
        _, degisen, atlanan = U.karsilastir(GIRDI, self.fao(mevcut_satirlar()), 5)
        self.assertEqual((degisen, atlanan), ([], []))

    def test_yeni_yil_pencereyi_kaydirir(self):
        s = mevcut_satirlar()
        s["560"][2025] = (3600000, "A")
        yeni, degisen, _ = U.karsilastir(GIRDI, self.fao(s), 5)
        self.assertEqual([d["id"] for d in degisen], ["uzum"])
        self.assertTrue(degisen[0]["yeni_yil"])
        self.assertEqual(list(yeni["uzum"]["yillar"]), ["2021", "2022", "2023", "2024", "2025"])
        self.assertEqual(yeni["elma"], GIRDI["urunler"]["elma"])

    def test_resmi_olmayan_yeni_yil_alinmaz(self):
        s = mevcut_satirlar()
        s["560"][2025] = (3600000, "E")
        _, degisen, _ = U.karsilastir(GIRDI, self.fao(s), 5)
        self.assertEqual(degisen, [])

    def test_gecmis_yil_duzeltmesi_ve_olagandisi_isareti(self):
        s = mevcut_satirlar()
        s["560"][2023] = (3410000, "A")
        s["515"][2025] = (40000000, "A")                  # elma: bir önceki yılın 3 katından fazla
        _, degisen, _ = U.karsilastir(GIRDI, self.fao(s), 5)
        d = {x["id"]: x for x in degisen}
        self.assertEqual(d["uzum"]["duzeltilen"], ["2023"])
        self.assertFalse(d["uzum"]["yeni_yil"])
        self.assertTrue(d["elma"]["olagandisi"])

    def test_kaynakta_olmayan_kalem_eski_haliyle_kalir(self):
        s = mevcut_satirlar()
        del s["560"]
        yeni, degisen, atlanan = U.karsilastir(GIRDI, self.fao(s), 5)
        self.assertEqual(degisen, [])
        self.assertTrue(any(a.startswith("uzum:") for a in atlanan))
        self.assertEqual(yeni["uzum"], GIRDI["urunler"]["uzum"])


class Akis(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="uretim_"))
        self.kok = self.tmp / "depo"
        (self.kok / "araclar").mkdir(parents=True)
        shutil.copy(KOK / "araclar" / "uretim.json", self.kok / "araclar" / "uretim.json")
        shutil.copytree(KOK / "kaynak", self.kok / "kaynak")
        self.durum = self.tmp / "durum"
        self.durum.mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def calis(self, satirlar=None, degisim=DEGISIM, gh=None, kuru=False, baslik_hatasi=None):
        indirilen = []

        def baslik(url, ayar):
            if baslik_hatasi:
                raise baslik_hatasi
            return degisim

        def indir(url, ayar):
            indirilen.append(url)
            return fao_zip(satirlar if satirlar is not None else mevcut_satirlar())

        gh = gh or SahteGitHub(self.kok)
        r = U.calistir(self.durum, kuru, date(2026, 12, 24), github=gh, kok=self.kok,
                       baslik_oku=baslik, indir=indir, cikti=lambda *_: None)
        return r, gh, indirilen

    def durum_oku(self):
        return json.loads((self.durum / U.DURUM_DOSYASI).read_text(encoding="utf-8"))

    def test_uygula_bugunku_veriyi_aynen_uretir(self):
        """Toplayıcının yazdığı alan, icerik_aktar.py'nin yazdığıyla bayt bayt aynı olmalı."""
        self.assertEqual(U.uygula(self.kok, GIRDI), [])
        for uid in GIRDI["urunler"]:
            self.assertEqual((self.kok / "kaynak" / "urunler" / f"{uid}.json").read_bytes(),
                             (KOK / "kaynak" / "urunler" / f"{uid}.json").read_bytes(), uid)

    def test_dosya_ayniysa_indirilmez(self):
        self.calis()
        r, gh, indirilen = self.calis()
        self.assertEqual(r["sonuc"], "degisiklik_yok")
        self.assertEqual(indirilen, [])
        self.assertEqual(gh.prler, [])

    def test_dosya_yenilenmis_ama_rakam_ayni(self):
        r, gh, indirilen = self.calis()
        self.assertEqual(r["sonuc"], "guncel")
        self.assertEqual(len(indirilen), 1)
        self.assertEqual(self.durum_oku()["dosya_degisim"], DEGISIM)

    def test_yeni_yil_oneri_acar_ve_dosyalari_gunceller(self):
        s = mevcut_satirlar()
        s["560"][2025] = (3600000, "A")
        r, gh, _ = self.calis(s)
        self.assertEqual(r["sonuc"], "oneri_acildi")
        kimlik, baslik, govde, degisen_dosyalar = gh.prler[0]
        self.assertEqual(kimlik, "uretim_2025_20261223")
        self.assertIn("2021–2025", baslik)
        self.assertIn("| Üzüm | yeni yıl: 2025 | 2024: 3.468.000 t | 2025: 3.600.000 t |", govde)
        self.assertNotIn("fiyat arttı", govde.lower())
        urun = json.loads((self.kok / "kaynak" / "urunler" / "uzum.json").read_text(encoding="utf-8"))
        self.assertEqual(urun["uretim"]["yillar"][-1], {"yil": 2025, "miktar": 3600000})
        self.assertEqual(len(urun["uretim"]["yillar"]), 5)
        self.assertIn("23 Aralık 2026 sürümü", urun["uretim"]["kaynak_adi"])
        self.assertEqual(urun["uretim"]["arastirma_tarihi"], "2026-12-24")
        # kaynak adı ve araştırma tarihi ortak olduğu için 57 ürünün hepsi yeniden yazılır
        self.assertEqual(len(degisen_dosyalar), len(GIRDI["urunler"]))
        import derle
        _, hatalar, _ = derle.derle(self.kok / "kaynak", KOK / "sema" / "v1.schema.json", 1, None)
        self.assertEqual(hatalar, [])
        self.assertEqual(self.durum_oku()["son_oneri"]["no"], 301)

    def test_kuru_calisma_hicbir_sey_yazmaz(self):
        s = mevcut_satirlar()
        s["560"][2025] = (3600000, "A")
        r, gh, _ = self.calis(s, kuru=True)
        self.assertEqual(r["sonuc"], "kuru_gosterildi")
        self.assertEqual(gh.prler, [])
        self.assertFalse((self.durum / U.DURUM_DOSYASI).exists())
        self.assertEqual((self.kok / "kaynak" / "urunler" / "uzum.json").read_bytes(),
                         (KOK / "kaynak" / "urunler" / "uzum.json").read_bytes())

    def test_oneri_acilamazsa_ertesi_gun_yeniden_denenir(self):
        s = mevcut_satirlar()
        s["560"][2025] = (3600000, "A")
        r, _, _ = self.calis(s, gh=SahteGitHub(self.kok, pr_hatasi="push reddedildi"))
        self.assertEqual(r["sonuc"], "hata")
        self.assertNotIn("dosya_degisim", self.durum_oku())
        r, gh, _ = self.calis(s)
        self.assertEqual(r["sonuc"], "oneri_acildi")

    def test_ayni_oneri_iki_kez_acilmaz(self):
        s = mevcut_satirlar()
        s["560"][2025] = (3600000, "A")
        r, gh, _ = self.calis(s, gh=SahteGitHub(self.kok, onceden={"uretim_2025_20261223"}))
        self.assertEqual(r["sonuc"], "zaten_var")
        self.assertEqual(gh.prler, [])

    def test_ag_hatasi_calismayi_dusurmez_esikte_bir_kez_uyarir(self):
        gh = SahteGitHub(self.kok)
        for i in range(1, 9):
            r, _, _ = self.calis(gh=gh, baslik_hatasi=TimeoutError("zaman aşımı"))
            self.assertEqual(r["sonuc"], "hata")
            self.assertEqual(self.durum_oku()["ardisik_hata"], i)
        self.assertEqual(len(gh.issuelar), 1)
        self.assertIn("uretim_okunamiyor_202612", gh.issuelar[0][0])
        r, _, _ = self.calis(gh=gh)
        self.assertEqual(self.durum_oku()["ardisik_hata"], 0)


if __name__ == "__main__":
    unittest.main()
