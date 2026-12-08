# SakuSurvive

Aplikasi desktop pengelolaan keuangan pribadi: mencatat transaksi, memprediksi saldo akhir periode, menyimulasikan skenario, dan memberi rekomendasi pengeluaran.

## Cara menjalankan

Butuh Python 3.10 atau lebih baru. Install CustomTkinter sekali saja:

```
pip install -r requirements.txt
python main.py
```

Menjalankan unit test:

```
python -m unittest
```

Data tersimpan otomatis di `data/sakusurvive.json`. Kalau file itu rusak, aplikasi memindahkannya ke `data/sakusurvive_rusak.json` lalu mulai dari awal.

## Struktur

| File | Isi |
|---|---|
| `main.py` | Memuat data, membuat Prediktor, lalu membuka aplikasi |
| `sakusurvive/errors.py` | SakuSurviveError, InputTidakValidError, DataRusakError |
| `sakusurvive/model.py` | Kategori, Transaksi, Pemasukan, Pengeluaran, PeriodeAnggaran, Dompet |
| `sakusurvive/prediksi.py` | AnalisisPengeluaran, MetodePrediksi, RataRata, RataRataBerbobot, HasilPrediksi, Prediktor, SimulasiSkenario |
| `sakusurvive/rekomendasi.py` | Saran, Rekomendasi, MasakVsBeli, EvaluasiPembelian, AlokasiAnggaran |
| `sakusurvive/penyimpanan.py` | PenyimpananData, PenyimpananJSON, EksporCSV |
| `sakusurvive/app.py` | AplikasiSakuSurvive (tampilan CustomTkinter) |
| `tests/` | Unit test |

## Aturan perhitungan

- Rata-rata harian (r) = total pengeluaran **tidak wajib** dibagi jumlah hari berjalan. Hari tanpa transaksi dihitung 0.
- Rata-rata berbobot memakai 7 hari terakhir dengan bobot 1 sampai 7 (hari terbaru bobot 7).
- Sisa hari dihitung dari hari ini sampai tanggal selesai, termasuk hari ini.
- Prediksi saldo akhir = saldo sekarang - r × sisa hari.
- Batas pengeluaran harian = (saldo sekarang - dana cadangan) / sisa hari, minimal 0.
- Status: **Kritis** jika prediksi saldo akhir < 0, **Waspada** jika < dana cadangan, selain itu **Aman**.
- Evaluasi pembelian: harga setelah diskon dikurangkan dari prediksi saldo akhir. Layak jika sisanya ≥ dana cadangan, Tunda jika 0 sampai di bawah cadangan, Jangan jika minus.
- Alokasi anggaran: (saldo - dana cadangan) dibagi ke kategori tidak wajib sesuai porsi riwayat, atau rata jika belum ada riwayat.

## Penggunaan AI
Digunakan untuk brainstorming

## Kontribusi Anggota Kelompok
1. Nadhif Dafa Aditra : mengerjakan modul financial management, meliputi model.py, penyimpanan.py, errors.py, tab Transaksi, bagian Dasbor, serta test_model.py
2. Azzahra Regita Cahyani : mengerjakan modul prediction and simulation, meliputi prediksi.py, tab Simulasi, status pada Dasbor, serta test_prediksi.py
3. Muhammad Sakha Valencia : mengerjakan modul spending assistant, meliputi rekomendasi.py, tab Asisten Pengeluaran, serta test_rekomendasi_penyimpanan.py
