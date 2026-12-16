# SakuSurvive

Aplikasi desktop pengelolaan keuangan pribadi untuk mahasiswa. SakuSurvive mencatat transaksi, memprediksi saldo akhir periode, menyimulasikan skenario, dan memberi rekomendasi pengeluaran, dengan maskot Peekaboo sebagai teman keuangan.

Proyek akhir mata kuliah Pemrograman Berorientasi Objek, S-1 Kecerdasan Artifisial, Universitas Negeri Surabaya.

## Anggota kelompok

| Anggota | Komponen |
|---|---|
| Nadhif Dafa Aditra | Financial Management |
| Azzahra Regita Cahyani | Prediction and Simulation |
| M Sakha Valencia Widianto | Spending Assistant |

## Fitur

**Setup awal.** Pengguna baru disambut tiga langkah: saldo awal, lama periode (7 hari, 30 hari, atau atur sendiri), dan dana cadangan. Pengaturan bisa diubah kapan saja lewat tombol di pojok kanan atas, yang juga menampilkan periode berjalan.

**Dasbor.** Saldo sekarang, batas aman belanja per hari, sisa hari, dan prediksi saldo akhir dengan status Aman, Waspada, atau Kritis. Ada kalender pengeluaran, grafik pengeluaran kumulatif (7, 14, atau 30 hari), rangkuman per kategori, transaksi terbaru, dan pilihan metode prediksi.

**Transaksi.** Catat pemasukan dan pengeluaran dengan kategori, tanggal, jumlah, dan keterangan. Riwayat tampil dalam tabel yang bisa digulir, dan transaksi terpilih bisa dihapus. Data tersimpan otomatis.

**Laporan Bulanan.** Pilih bulan untuk melihat total pemasukan, total pengeluaran, rata-rata harian, selisih, transaksi pengeluaran terbesar dan terkecil, serta distribusi per kategori.

**Simulasi.** Uji rencana pembelian, persentase penghematan, dan pemasukan tambahan. Hasil sebelum dan sesudah ditampilkan berdampingan, data asli tidak berubah.

**Asisten Pengeluaran.**
- Cek Sebelum Beli: evaluasi harga, diskon, dan prioritas. Barang bisa disimpan ke Wishlist atau dicatat sebagai transaksi setelah benar-benar dibeli.
- Masak atau Beli: bandingkan biaya memasak per porsi dengan harga makanan jadi.
- Saran Alokasi: pembagian dana bebas ke kategori tidak wajib sesuai kebiasaan pengeluaran.

## Persyaratan

- Python 3.10 atau lebih baru (Windows) dan VSCode.
- Paket: `customtkinter`, `matplotlib`, `Pillow` (lihat `requirements.txt`).

## Cara menjalankan (VSCode)

1. Buka folder proyek di VSCode.
2. Buka terminal VSCode (Terminal, New Terminal).
3. Pasang kebutuhan sekali saja:

```
pip install -r requirements.txt
```

4. Jalankan aplikasi:

```
python main.py
```

Aplikasi juga bisa dijalankan dengan membuka `main.py` lalu menekan tombol Run di VSCode.

Untuk mencoba dari awal, hapus `data/sakusurvive.json`. Jika file itu rusak, aplikasi memindahkannya menjadi `data/sakusurvive_rusak.json` lalu memulai dari data kosong.

### Font (opsional)

Judul memakai **Baloo 2** dan isi memakai **Nunito**. Pasang keduanya dari Google Fonts agar tampilan sesuai rancangan. Font tidak disertakan di repository; jika belum terpasang, aplikasi memakai font cadangan seperti Segoe UI.

## Pengujian

```bash
python -m unittest discover -v
```

Jalankan di terminal VSCode. Ada 43 unit test untuk logika inti (model, prediksi, rekomendasi, penyimpanan, laporan, wishlist, dan pemilihan font). Tampilan GUI belum punya test otomatis.

## Struktur proyek

| File | Isi |
|---|---|
| `main.py` | Memuat data, membuat `Prediktor`, lalu membuka aplikasi |
| `sakusurvive/errors.py` | `SakuSurviveError`, `InputTidakValidError`, `DataRusakError` |
| `sakusurvive/model.py` | `Kategori`, `Transaksi`, `Pemasukan`, `Pengeluaran`, `PeriodeAnggaran`, `Dompet` |
| `sakusurvive/prediksi.py` | `AnalisisPengeluaran`, `MetodePrediksi`, `RataRata`, `RataRataBerbobot`, `HasilPrediksi`, `Prediktor`, `SimulasiSkenario` |
| `sakusurvive/rekomendasi.py` | `Saran`, `Rekomendasi`, `MasakVsBeli`, `EvaluasiPembelian`, `AlokasiAnggaran` |
| `sakusurvive/laporan.py` | `AnalisisLaporan`, `RingkasanBulanan` |
| `sakusurvive/penyimpanan.py` | `PenyimpananData`, `PenyimpananJSON`, `EksporCSV` |
| `sakusurvive/wishlist.py` | `PenyimpananWishlist` (wishlist di memori) |
| `sakusurvive/tipografi.py` | Pemilihan font dengan cadangan |
| `sakusurvive/app.py` | `AplikasiSakuSurvive` dan seluruh tampilan CustomTkinter |
| `assets/` | Ilustrasi Peekaboo dan dekorasi |
| `tests/` | Unit test |
| `docs/` | UML Class Diagram |

## Rancangan OOP

![UML Class Diagram SakuSurvive](docs/uml_class_diagram.png)

- Class abstrak: `Transaksi`, `MetodePrediksi`, `Rekomendasi`, dan `PenyimpananData`.
- Pewarisan: `Pemasukan` dan `Pengeluaran` dari `Transaksi`; `RataRata` dan `RataRataBerbobot` dari `MetodePrediksi`; tiga rekomendasi dari `Rekomendasi`; semua error dari `SakuSurviveError`.
- Polimorfisme: `Prediktor` memanggil `rata_harian()` tanpa tahu metode mana yang dipakai, dan metode bisa diganti saat aplikasi berjalan.
- Enkapsulasi: atribut privat dengan properti, dan validasi input sebelum data disimpan.
- Logika perhitungan terpisah dari tampilan: `app.py` hanya menerima input dan menampilkan hasil.

## Aturan perhitungan

- Rata-rata harian = total pengeluaran tidak wajib dibagi jumlah hari berjalan. Hari tanpa transaksi dihitung 0. Tagihan dan Sewa/Kos dikecualikan karena sudah diperhitungkan lewat dana cadangan.
- Rata-rata berbobot memakai 7 hari terakhir dengan bobot 1 sampai 7 (hari terbaru berbobot paling besar).
- Sisa hari dihitung dari hari ini sampai tanggal selesai, termasuk hari ini.
- Prediksi saldo akhir = saldo sekarang - rata-rata harian × sisa hari.
- Batas pengeluaran harian = (saldo sekarang - dana cadangan) / sisa hari, minimal 0.
- Status: **Kritis** jika prediksi saldo akhir kurang dari 0, **Waspada** jika kurang dari dana cadangan, selain itu **Aman**.
- Evaluasi pembelian: harga setelah diskon dikurangkan dari prediksi saldo akhir. Layak jika sisanya sama dengan atau di atas dana cadangan, ditunda jika 0 sampai di bawah dana cadangan, jangan dibeli jika minus. Evaluasi tidak mengubah saldo.
- Alokasi anggaran: (saldo - dana cadangan) dibagi ke kategori tidak wajib sesuai porsi riwayat, atau rata jika belum ada riwayat.
- Laporan bulanan dan grafik kumulatif menampilkan seluruh pengeluaran, termasuk Tagihan dan Sewa/Kos.

## Penyimpanan

- Transaksi dan periode anggaran disimpan di `data/sakusurvive.json`.
- Wishlist hanya tersimpan di memori selama aplikasi berjalan, jadi daftarnya kosong lagi setelah aplikasi ditutup.
- Transaksi bisa diekspor ke CSV lewat tombol Ekspor CSV.

## Pembagian kontribusi

| | Nadhif Dafa Aditra | Azzahra Regita Cahyani | M Sakha Valencia Widianto |
|---|---|---|---|
| Modul kode | `model.py`, `penyimpanan.py`, `errors.py`, `laporan.py` | `prediksi.py`, `tipografi.py` | `rekomendasi.py`, `wishlist.py` |
| Tab dan GUI | Transaksi, Laporan Bulanan, Dasbor (kalender, grafik kumulatif, ringkasan kategori) | Simulasi, Dasbor (kartu status, batas harian, metode prediksi), sidebar, tema, Peekaboo | Asisten Pengeluaran, jendela Wishlist |
| Tes | `test_model.py`, `test_laporan.py`, bagian penyimpanan di `test_rekomendasi_penyimpanan.py` | `test_prediksi.py`, `test_tipografi.py` | `test_wishlist.py`, bagian rekomendasi di `test_rekomendasi_penyimpanan.py` |
| Dokumen akhir | README | UML Class Diagram | Laporan akhir dan dokumentasi penggunaan AI |

## Penggunaan AI
Digunakan untuk brainstorming
