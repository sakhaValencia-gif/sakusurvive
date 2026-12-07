import unittest
from datetime import date

from sakusurvive.errors import InputTidakValidError
from sakusurvive.model import Dompet, Kategori, Pengeluaran, PeriodeAnggaran
from sakusurvive.prediksi import (
    AnalisisPengeluaran, Prediktor, RataRata, RataRataBerbobot, SimulasiSkenario,
)

AMAN, WASPADA, KRITIS = "Aman", "Waspada", "Kritis"

MAKAN = Kategori("Makan")
KOS = Kategori("Sewa/Kos", wajib=True)


def buat_dompet():
    periode = PeriodeAnggaran(date(2026, 12, 1), date(2026, 12, 10), 1_000_000, 100_000)
    dompet = Dompet(periode)
    dompet.tambah(Pengeluaran(50_000, date(2026, 12, 1), MAKAN))
    dompet.tambah(Pengeluaran(30_000, date(2026, 12, 3), MAKAN))
    dompet.tambah(Pengeluaran(500_000, date(2026, 12, 2), KOS))
    return dompet


class TestMetode(unittest.TestCase):
    def test_rata_rata(self):
        self.assertEqual(RataRata().rata_harian([10, 20, 30]), 20)
        self.assertEqual(RataRata().rata_harian([]), 0)

    def test_rata_rata_berbobot(self):
        # (10x1 + 20x2 + 30x3) / 6 = 23.33
        self.assertAlmostEqual(RataRataBerbobot().rata_harian([10, 20, 30]), 140 / 6)
        # Hanya 2 hari terakhir: (20x1 + 30x2) / 3
        self.assertAlmostEqual(RataRataBerbobot(2).rata_harian([10, 20, 30]), 80 / 3)

    def test_jendela_tidak_valid(self):
        with self.assertRaises(InputTidakValidError):
            RataRataBerbobot(0)


class TestPrediktor(unittest.TestCase):
    def setUp(self):
        self.dompet = buat_dompet()
        self.prediktor = Prediktor(RataRata(), AnalisisPengeluaran())

    def test_pengeluaran_wajib_tidak_masuk_rata_rata(self):
        harian = AnalisisPengeluaran().total_harian(self.dompet, date(2026, 12, 4))
        self.assertEqual(harian, [50_000, 0, 30_000, 0])

    def test_prediksi(self):
        hasil = self.prediktor.prediksi(self.dompet, date(2026, 12, 4))
        # saldo 420.000, rata 80.000/4 = 20.000, sisa 7 hari
        self.assertEqual(hasil.saldo_sekarang, 420_000)
        self.assertEqual(hasil.sisa_hari, 7)
        self.assertEqual(hasil.saldo_akhir, 280_000)
        self.assertEqual(hasil.batas_harian, (420_000 - 100_000) // 7)
        self.assertEqual(hasil.status, AMAN)

    def test_status(self):
        self.assertEqual(Prediktor.tentukan_status(-1, 100), KRITIS)
        self.assertEqual(Prediktor.tentukan_status(50, 100), WASPADA)
        self.assertEqual(Prediktor.tentukan_status(100, 100), AMAN)

    def test_ganti_metode(self):
        self.prediktor.metode = RataRataBerbobot()
        self.assertEqual(self.prediktor.prediksi(self.dompet, date(2026, 12, 4)).metode,
                         "Rata-rata berbobot")


class TestSimulasi(unittest.TestCase):
    def test_simulasi_tidak_mengubah_data_asli(self):
        dompet = buat_dompet()
        simulasi = SimulasiSkenario(Prediktor(RataRata(), AnalisisPengeluaran()))
        sebelum, sesudah = simulasi.simulasikan(dompet, date(2026, 12, 4), beli=300_000)
        self.assertEqual(len(dompet.daftar_transaksi), 3)
        self.assertEqual(sesudah.saldo_sekarang, sebelum.saldo_sekarang - 300_000)
        self.assertEqual(sesudah.rata_harian, sebelum.rata_harian)

    def test_simulasi_hemat(self):
        dompet = buat_dompet()
        simulasi = SimulasiSkenario(Prediktor(RataRata(), AnalisisPengeluaran()))
        sebelum, sesudah = simulasi.simulasikan(dompet, date(2026, 12, 4), hemat_persen=50)
        self.assertAlmostEqual(sesudah.rata_harian, sebelum.rata_harian / 2)


if __name__ == "__main__":
    unittest.main()
