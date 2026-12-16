import unittest
from datetime import date

from sakusurvive.errors import InputTidakValidError
from sakusurvive.model import Dompet, Kategori, Pemasukan, Pengeluaran, PeriodeAnggaran, format_rupiah

MAKAN = Kategori("Makan")

class TestModel(unittest.TestCase):
    def setUp(self):
        self.periode = PeriodeAnggaran(date(2026, 12, 1), date(2026, 12, 31), 1_000_000, 100_000)
        self.dompet = Dompet(self.periode)

    def test_saldo_memakai_polymorphism(self):
        self.dompet.tambah(Pemasukan(200_000, date(2026, 12, 2), Kategori("Pemasukan")))
        self.dompet.tambah(Pengeluaran(50_000, date(2026, 12, 3), MAKAN))
        self.assertEqual(self.dompet.saldo(), 1_150_000)

    def test_jumlah_nol_atau_negatif_ditolak(self):
        for jumlah in (0, -5, 1.5, True):
            with self.assertRaises(InputTidakValidError):
                Pengeluaran(jumlah, date(2026, 12, 1), MAKAN)

    def test_tanggal_di_luar_periode_ditolak(self):
        with self.assertRaises(InputTidakValidError):
            self.dompet.tambah(Pengeluaran(10_000, date(2027, 1, 1), MAKAN))

    def test_hapus_indeks_salah_ditolak(self):
        with self.assertRaises(InputTidakValidError):
            self.dompet.hapus(0)

    def test_periode_terbalik_ditolak(self):
        with self.assertRaises(InputTidakValidError):
            PeriodeAnggaran(date(2026, 12, 31), date(2026, 12, 1), 0)

    def test_sisa_dan_hari_berjalan(self):
        self.assertEqual(self.periode.hari_berjalan(date(2026, 12, 10)), 10)
        self.assertEqual(self.periode.sisa_hari(date(2026, 12, 10)), 22)
        self.assertEqual(self.periode.sisa_hari(date(2027, 1, 5)), 0)

    def test_atribut_private(self):
        t = Pengeluaran(10_000, date(2026, 12, 1), MAKAN)
        with self.assertRaises(AttributeError):
            t.jumlah = 5

    def test_keterangan_otomatis_jika_catatan_kosong(self):
        pengeluaran = Pengeluaran(10_000, date(2026, 12, 1), MAKAN)
        pemasukan = Pemasukan(100_000, date(2026, 12, 2), Kategori("Pemasukan"))
        self.assertEqual(pengeluaran.catatan, "Pengeluaran untuk Makan")
        self.assertEqual(pemasukan.catatan, "Pemasukan diterima")

    def test_keterangan_manual_tetap_dipertahankan(self):
        transaksi = Pengeluaran(10_000, date(2026, 12, 1), MAKAN, "Makan siang di kantin")
        self.assertEqual(transaksi.catatan, "Makan siang di kantin")

    def test_format_rupiah(self):
        self.assertEqual(format_rupiah(1500000), "Rp1.500.000")
        self.assertEqual(format_rupiah(-2500), "-Rp2.500")

if __name__ == "__main__":
    unittest.main()
