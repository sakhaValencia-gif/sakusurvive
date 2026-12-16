import unittest
from datetime import date

from sakusurvive.laporan import AnalisisLaporan
from sakusurvive.model import Dompet, Kategori, PeriodeAnggaran, Pengeluaran, Pemasukan


class TestAnalisisLaporan(unittest.TestCase):
    def setUp(self):
        periode = PeriodeAnggaran(date(2026, 12, 1), date(2026, 12, 31), 2_000_000, 200_000)
        self.dompet = Dompet(periode)
        self.dompet.tambah(Pengeluaran(20_000, date(2026, 12, 1), Kategori("Makan"), "Sarapan"))
        self.dompet.tambah(Pengeluaran(50_000, date(2026, 12, 2), Kategori("Transportasi"), "Bensin"))
        self.dompet.tambah(Pengeluaran(10_000, date(2026, 12, 2), Kategori("Makan"), "Minum"))
        self.dompet.tambah(Pemasukan(100_000, date(2026, 12, 3), Kategori("Pemasukan"), "Uang saku"))
        self.analisis = AnalisisLaporan()

    def test_ringkasan_bulanan(self):
        hasil = self.analisis.ringkasan_bulanan(
            self.dompet, 2026, 12, tanggal_acuan=date(2026, 12, 3)
        )
        self.assertEqual(hasil.total_pengeluaran, 80_000)
        self.assertEqual(hasil.total_pemasukan, 100_000)
        self.assertEqual(hasil.selisih, 20_000)
        self.assertEqual(hasil.jumlah_hari_dihitung, 3)
        self.assertEqual(hasil.pengeluaran_terbesar.jumlah, 50_000)
        self.assertEqual(hasil.pengeluaran_terkecil.jumlah, 10_000)
        self.assertEqual(hasil.total_per_kategori["Makan"], 30_000)

    def test_data_kumulatif_menggabungkan_pengeluaran_di_tanggal_sama(self):
        hasil = self.analisis.data_kumulatif(
            self.dompet, date(2026, 12, 1), date(2026, 12, 3)
        )
        self.assertEqual(hasil, [
            (date(2026, 12, 1), 20_000, 20_000),
            (date(2026, 12, 2), 60_000, 80_000),
            (date(2026, 12, 3), 0, 80_000),
        ])

    def test_bulan_tanpa_transaksi(self):
        hasil = self.analisis.ringkasan_bulanan(
            self.dompet, 2026, 11, tanggal_acuan=date(2026, 12, 3)
        )
        self.assertEqual(hasil.total_pengeluaran, 0)
        self.assertIsNone(hasil.pengeluaran_terbesar)
        self.assertIsNone(hasil.pengeluaran_terkecil)


if __name__ == "__main__":
    unittest.main()
