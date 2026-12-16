import csv
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from sakusurvive.errors import DataRusakError, InputTidakValidError
from sakusurvive.model import Dompet, Kategori, Pemasukan, Pengeluaran, PeriodeAnggaran
from sakusurvive.penyimpanan import EksporCSV, PenyimpananJSON
from sakusurvive.prediksi import HasilPrediksi
from sakusurvive.rekomendasi import AlokasiAnggaran, EvaluasiPembelian, MasakVsBeli

def prediksi(saldo_akhir):
    return HasilPrediksi(0, 0, 0, saldo_akhir, 0, "Aman", "Rata-rata")

class TestRekomendasi(unittest.TestCase):
    def test_masak_vs_beli(self):
        self.assertEqual(MasakVsBeli(30_000, 3, 15_000).evaluasi().judul, "Masak sendiri lebih hemat")
        self.assertEqual(MasakVsBeli(60_000, 2, 15_000).evaluasi().judul, "Membeli lebih hemat")
        with self.assertRaises(InputTidakValidError):
            MasakVsBeli(30_000, 0, 15_000)

    def test_evaluasi_pembelian(self):
        #harga akhir 80.000
        self.assertEqual(EvaluasiPembelian(100_000, 20, prediksi(300_000), 100_000).evaluasi().judul,
                         "Layak dibeli")
        self.assertEqual(EvaluasiPembelian(100_000, 20, prediksi(150_000), 100_000).evaluasi().judul,
                         "Sebaiknya ditunda")
        self.assertEqual(EvaluasiPembelian(100_000, 20, prediksi(50_000), 100_000).evaluasi().judul,
                         "Jangan dibeli sekarang")

    def test_alokasi_sesuai_riwayat(self):
        alokasi = AlokasiAnggaran(100_000, {"Makan": 300, "Hiburan": 100}, ["Makan", "Hiburan"])
        self.assertEqual(alokasi.hitung_pembagian(), {"Makan": 75_000, "Hiburan": 25_000})

    def test_alokasi_rata_tanpa_riwayat(self):
        pembagian = AlokasiAnggaran(100, {}, ["A", "B", "C"]).hitung_pembagian()
        self.assertEqual(sum(pembagian.values()), 100)

class TestPenyimpanan(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "data.json"
        periode = PeriodeAnggaran(date(2026, 12, 1), date(2026, 12, 31), 500_000, 50_000)
        self.dompet = Dompet(periode)
        self.dompet.tambah(Pengeluaran(20_000, date(2026, 12, 2), Kategori("Makan"), "nasi"))
        self.dompet.tambah(Pemasukan(100_000, date(2026, 12, 5), Kategori("Pemasukan")))

    def tearDown(self):
        self.folder.cleanup()

    def test_simpan_lalu_muat(self):
        penyimpanan = PenyimpananJSON(self.path)
        self.assertIsNone(penyimpanan.muat())
        penyimpanan.simpan(self.dompet)
        hasil = penyimpanan.muat()
        self.assertEqual(hasil.saldo(), self.dompet.saldo())
        self.assertEqual(len(hasil.daftar_transaksi), 2)
        self.assertEqual(hasil.periode, self.dompet.periode)

    def test_file_rusak(self):
        self.path.write_text("{bukan json", encoding="utf-8")
        penyimpanan = PenyimpananJSON(self.path)
        with self.assertRaises(DataRusakError):
            penyimpanan.muat()

    def test_keterangan_otomatis_tetap_tersimpan_dan_muncul_setelah_dimuat(self):
        penyimpanan = PenyimpananJSON(self.path)
        periode = PeriodeAnggaran(date(2026, 12, 1), date(2026, 12, 31), 500_000, 50_000)
        dompet = Dompet(periode)
        dompet.tambah(Pengeluaran(25_000, date(2026, 12, 15), Kategori("Makan")))
        penyimpanan.simpan(dompet)
        hasil = penyimpanan.muat()
        self.assertEqual(len(hasil.daftar_transaksi), 1)
        self.assertEqual(hasil.daftar_transaksi[0].catatan, "Pengeluaran untuk Makan")

    def test_file_lama_tanpa_keterangan_tetap_dapat_dimuat(self):
        data_lama = {
            "periode": {
                "mulai": "2026-12-01",
                "selesai": "2026-12-31",
                "saldo_awal": 500000,
                "dana_cadangan": 50000,
            },
            "transaksi": [{
                "jenis": "pengeluaran",
                "jumlah": 15000,
                "tanggal": "2026-12-02",
                "kategori": "Makan",
                "wajib": False,
            }],
        }
        self.path.write_text(json.dumps(data_lama), encoding="utf-8")
        hasil = PenyimpananJSON(self.path).muat()
        self.assertEqual(hasil.daftar_transaksi[0].catatan, "Pengeluaran untuk Makan")

    def test_ekspor_csv(self):
        path = Path(self.folder.name) / "transaksi.csv"
        EksporCSV().ekspor(self.dompet, path)
        with open(path, encoding="utf-8-sig") as f:
            baris = list(csv.reader(f))
        self.assertEqual(baris[0], ["tanggal", "jenis", "kategori", "jumlah", "catatan"])
        self.assertEqual(len(baris), 3)

if __name__ == "__main__":
    unittest.main()
