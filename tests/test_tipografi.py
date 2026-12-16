import unittest

from sakusurvive.tipografi import pilih_keluarga_font, tentukan_keluarga_font


class TestTipografi(unittest.TestCase):
    def test_memilih_nunito_dan_baloo_dua(self):
        isi, judul = tentukan_keluarga_font(["Nunito", "Baloo 2", "Arial"])
        self.assertEqual(isi, "Nunito")
        self.assertEqual(judul, "Baloo 2")

    def test_pemilihan_tidak_sensitif_huruf_besar(self):
        hasil = pilih_keluarga_font(["nUnItO"], ["Nunito"], "Segoe UI")
        self.assertEqual(hasil, "nUnItO")

    def test_fallback_ketika_font_khusus_tidak_tersedia(self):
        isi, judul = tentukan_keluarga_font(["Segoe UI", "Arial"])
        self.assertEqual(isi, "Segoe UI")
        self.assertEqual(judul, "Segoe UI")

    def test_judul_dapat_fallback_ke_nunito(self):
        isi, judul = tentukan_keluarga_font(["Nunito", "Arial"])
        self.assertEqual(isi, "Nunito")
        self.assertEqual(judul, "Nunito")


if __name__ == "__main__":
    unittest.main()
