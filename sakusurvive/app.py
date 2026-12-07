from datetime import date, timedelta
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk

from .errors import InputTidakValidError, SakuSurviveError
from .model import (DAFTAR_KATEGORI, KATEGORI_PEMASUKAN, Dompet, PeriodeAnggaran,
                    buat_transaksi, cek_angka, format_rupiah, format_tanggal)
from .penyimpanan import EksporCSV
from .prediksi import AnalisisPengeluaran, RataRata, RataRataBerbobot, SimulasiSkenario
from .rekomendasi import AlokasiAnggaran, EvaluasiPembelian, MasakVsBeli

UNGU = "#7E62B8"        # utama: tombol, tab aktif (cukup gelap untuk teks putih)
UNGU_TUA ="#684FA0"    # saat di-hover
PINK = "#F2A9C0"        # aksen: progress bar
KRIM = "#FAF3E3"        # base: latar jendela & tab
KARTU = "#FFFCF5"       # kartu, krem lebih terang
ABU = "#6B6275"         # teks label (abu hangat)
GARIS = "#E9DFD0"       # garis pinggir kartu
ABU_MUDA = "#F6E4EB"    # pink pucat: dropdown & latar progress bar
WARNA_STATUS = {"Aman": "#0E7A5F", "Waspada": "#B45309", "Kritis": "#C62828"}
PESAN_STATUS = {
    "Aman": "Kalau pola belanjamu tetap, uangnya cukup sampai akhir periode.",
    "Waspada": "Kalau pola belanjamu tetap, dana cadangan akan ikut terpakai.",
    "Kritis": "Kalau pola belanjamu tetap, uangnya habis sebelum periode selesai.",
}

ctk.set_appearance_mode("light")


def baca_angka(teks, nama, boleh_nol=False):
    # Titik dibuang supaya "15.000" terbaca 15000.
    teks = teks.strip().replace(".", "")
    if teks == "" and boleh_nol:
        return 0
    if not teks.isdigit():
        raise InputTidakValidError(f"{nama} harus berupa angka tanpa tanda minus.")
    return cek_angka(int(teks), nama, boleh_nol)


def baca_persen(teks, nama):
    teks = teks.strip().replace(",", ".")
    if teks == "":
        return 0
    try:
        nilai = float(teks)
    except ValueError:
        raise InputTidakValidError(f"{nama} harus berupa angka.")
    if nilai < 0 or nilai > 100:
        raise InputTidakValidError(f"{nama} harus antara 0 dan 100.")
    return nilai


def baca_tanggal(teks, nama="Tanggal"):
    try:
        return date.fromisoformat(teks.strip())
    except ValueError:
        raise InputTidakValidError(f"{nama} harus berformat TTTT-BB-HH, contoh 2026-12-01.")


def buat_isian(induk, label, petunjuk="", isi=""):
    ctk.CTkLabel(induk, text=label, text_color=ABU).pack(anchor="w", pady=(8, 0))
    entry = ctk.CTkEntry(induk, placeholder_text=petunjuk, height=34)
    entry.pack(fill="x")
    if isi != "":
        entry.insert(0, isi)
    return entry


def buat_tombol(induk, teks, perintah):
    return ctk.CTkButton(induk, text=teks, command=perintah, height=36,
                         fg_color=UNGU, hover_color=UNGU_TUA)


class AplikasiSakuSurvive(ctk.CTk):
    def __init__(self, dompet, prediktor, penyimpanan):
        super().__init__()
        self.title("SakuSurvive")
        self.geometry("1100x700")
        self.configure(fg_color=KRIM)

        self.__dompet = dompet
        self.__prediktor = prediktor
        self.__penyimpanan = penyimpanan
        self.__analisis = AnalisisPengeluaran()
        self.__simulasi = SimulasiSkenario(prediktor)
        self.__ekspor = EksporCSV()
        self.__daftar_metode = {"Rata-rata": RataRata(), "Rata-rata berbobot": RataRataBerbobot()}

        self.__tab = ctk.CTkTabview(self, fg_color=KRIM,
                                    segmented_button_selected_color=UNGU,
                                    segmented_button_selected_hover_color=UNGU_TUA)
        self.__tab.pack(fill="both", expand=True, padx=16, pady=(4, 16))
        self.buat_tab_dasbor(self.__tab.add("Dasbor"))
        self.buat_tab_transaksi(self.__tab.add("Transaksi"))
        self.buat_tab_simulasi(self.__tab.add("Simulasi"))
        self.buat_tab_asisten(self.__tab.add("Asisten Pengeluaran"))

        self.tampilkan_dasbor()
        if self.__dompet is None:
            self.after(300, self.atur_periode)

    def tampilkan_error(self, error):
        messagebox.showerror("SakuSurvive", str(error), parent=self)

    def ambil_dompet(self):
        if self.__dompet is None:
            raise InputTidakValidError("Atur periode anggaran terlebih dahulu.")
        return self.__dompet

    # Tab Dasbor

    def buat_tab_dasbor(self, tab):
        atas = ctk.CTkFrame(tab, fg_color=KARTU, border_width=1, border_color=GARIS)
        atas.pack(fill="x", pady=(4, 12))

        kiri = ctk.CTkFrame(atas, fg_color="transparent")
        kiri.pack(side="left", fill="x", expand=True, padx=24, pady=20)
        self.__label_periode = ctk.CTkLabel(kiri, text="", text_color=ABU)
        self.__label_periode.pack(anchor="w")
        ctk.CTkLabel(kiri, text="Batas aman belanja per hari",
                     font=ctk.CTkFont(size=15)).pack(anchor="w", pady=(6, 0))
        self.__label_batas = ctk.CTkLabel(kiri, text="-", font=ctk.CTkFont(size=40, weight="bold"))
        self.__label_batas.pack(anchor="w")
        self.__label_status = ctk.CTkLabel(kiri, text="", font=ctk.CTkFont(size=14, weight="bold"),
                                           justify="left")
        self.__label_status.pack(anchor="w")

        kanan = ctk.CTkFrame(atas, fg_color="transparent")
        kanan.pack(side="right", padx=24, pady=20, anchor="n")
        buat_tombol(kanan, "Atur Periode", self.atur_periode).pack(fill="x")
        ctk.CTkButton(kanan, text="Ekspor CSV", command=self.ekspor_csv, height=36,
                      fg_color=KARTU, text_color="black", border_width=1, border_color=GARIS,
                      hover_color="#F1F3F6").pack(fill="x", pady=(8, 0))
        ctk.CTkLabel(kanan, text="Metode prediksi", text_color=ABU).pack(anchor="w", pady=(12, 0))
        self.__pilih_metode = ctk.CTkOptionMenu(kanan, values=list(self.__daftar_metode),
                                                command=self.ganti_metode, fg_color=ABU_MUDA,
                                                button_color=GARIS, button_hover_color="#CFD6DE",
                                                text_color="black")
        self.__pilih_metode.pack(fill="x")

        bawah = ctk.CTkFrame(tab, fg_color="transparent")
        bawah.pack(fill="both", expand=True)

        ringkasan = ctk.CTkFrame(bawah, fg_color=KARTU, border_width=1, border_color=GARIS, width=360)
        ringkasan.pack(side="left", fill="y", padx=(0, 12))
        ringkasan.pack_propagate(False)
        ctk.CTkLabel(ringkasan, text="Ringkasan", font=ctk.CTkFont(size=16, weight="bold")).pack(
            anchor="w", padx=20, pady=(16, 4))
        self.__label_ringkasan = {}
        for nama in ["Saldo sekarang", "Saldo awal", "Dana cadangan",
                     "Rata-rata pengeluaran harian", "Prediksi saldo akhir", "Sisa hari"]:
            baris = ctk.CTkFrame(ringkasan, fg_color="transparent")
            baris.pack(fill="x", padx=20, pady=3)
            ctk.CTkLabel(baris, text=nama, text_color=ABU).pack(side="left")
            nilai = ctk.CTkLabel(baris, text="-", font=ctk.CTkFont(weight="bold"))
            nilai.pack(side="right")
            self.__label_ringkasan[nama] = nilai
        ctk.CTkLabel(ringkasan, text="Tagihan dan Sewa/Kos tidak dihitung dalam rata-rata harian "
                                     "karena sudah ditutup dana cadangan.",
                     text_color=ABU, wraplength=310, justify="left").pack(anchor="w", padx=20, pady=12)

        kategori = ctk.CTkFrame(bawah, fg_color=KARTU, border_width=1, border_color=GARIS)
        kategori.pack(side="left", fill="both", expand=True)
        ctk.CTkLabel(kategori, text="Uangmu habis untuk apa?",
                     font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=20, pady=(16, 4))
        self.__daftar_kategori = ctk.CTkScrollableFrame(kategori, fg_color=KARTU,
                                                         scrollbar_button_color=GARIS)
        self.__daftar_kategori.pack(fill="both", expand=True, padx=8, pady=(0, 8))

    def ganti_metode(self, nama_metode):
        self.__prediktor.metode = self.__daftar_metode[nama_metode]
        self.tampilkan_dasbor()

    def tampilkan_dasbor(self):
        for widget in self.__daftar_kategori.winfo_children():
            widget.destroy()
        for baris in self.__tabel.get_children():
            self.__tabel.delete(baris)

        if self.__dompet is None:
            self.__label_periode.configure(text="Periode anggaran belum diatur")
            self.__label_batas.configure(text="-")
            self.__label_status.configure(text="Klik Atur Periode untuk mulai.", text_color=ABU)
            for label in self.__label_ringkasan.values():
                label.configure(text="-")
            return

        periode = self.__dompet.periode
        hasil = self.__prediktor.prediksi(self.__dompet, date.today())

        self.__label_periode.configure(
            text=f"Periode {format_tanggal(periode.mulai)} - {format_tanggal(periode.selesai)}")
        self.__label_batas.configure(text=format_rupiah(hasil.batas_harian))
        self.__label_status.configure(text=f"{hasil.status}. {PESAN_STATUS[hasil.status]}",
                                      text_color=WARNA_STATUS[hasil.status])

        self.__label_ringkasan["Saldo sekarang"].configure(text=format_rupiah(hasil.saldo_sekarang))
        self.__label_ringkasan["Saldo awal"].configure(text=format_rupiah(periode.saldo_awal))
        self.__label_ringkasan["Dana cadangan"].configure(text=format_rupiah(periode.dana_cadangan))
        self.__label_ringkasan["Rata-rata pengeluaran harian"].configure(text=format_rupiah(hasil.rata_harian))
        self.__label_ringkasan["Prediksi saldo akhir"].configure(text=format_rupiah(hasil.saldo_akhir))
        self.__label_ringkasan["Sisa hari"].configure(text=f"{hasil.sisa_hari} hari")

        total = self.__analisis.total_per_kategori(self.__dompet)
        persen = self.__analisis.persentase_per_kategori(self.__dompet)
        if len(total) == 0:
            ctk.CTkLabel(self.__daftar_kategori, text="Belum ada pengeluaran. "
                         "Catat di tab Transaksi untuk melihat rinciannya.",
                         text_color=ABU).pack(pady=24)
        for nama, nilai in total.items():
            baris = ctk.CTkFrame(self.__daftar_kategori, fg_color="transparent")
            baris.pack(fill="x", padx=10, pady=6)
            ctk.CTkLabel(baris, text=nama).pack(side="left")
            ctk.CTkLabel(baris, text=f"{format_rupiah(nilai)}  ({persen[nama]:.0f}%)").pack(side="right")
            batang = ctk.CTkProgressBar(self.__daftar_kategori, progress_color=PINK, fg_color=ABU_MUDA, height=8)
            batang.pack(fill="x", padx=10)
            batang.set(persen[nama] / 100)

        self.isi_tabel_transaksi()

    def ekspor_csv(self):
        try:
            dompet = self.ambil_dompet()
            path = filedialog.asksaveasfilename(parent=self, defaultextension=".csv",
                                                filetypes=[("CSV", "*.csv")],
                                                initialfile="transaksi_sakusurvive.csv")
            if path:
                self.__ekspor.ekspor(dompet, path)
                messagebox.showinfo("SakuSurvive", f"Transaksi diekspor ke:\n{path}", parent=self)
        except SakuSurviveError as e:
            self.tampilkan_error(e)

    def atur_periode(self):
        jendela = ctk.CTkToplevel(self)
        jendela.title("Atur Periode Anggaran")
        self.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - 360) // 2
        y = self.winfo_rooty() + 80
        jendela.geometry(f"360x420+{x}+{y}")
        jendela.transient(self)

        isi = ctk.CTkFrame(jendela, fg_color="transparent")
        isi.pack(fill="both", expand=True, padx=20, pady=16)

        lama = None
        if self.__dompet is not None:
            lama = self.__dompet.periode
        hari_ini = date.today()

        if lama:
            entry_mulai = buat_isian(isi, "Tanggal mulai (TTTT-BB-HH)", isi=lama.mulai.isoformat())
            entry_selesai = buat_isian(isi, "Tanggal selesai (TTTT-BB-HH)", isi=lama.selesai.isoformat())
            entry_saldo = buat_isian(isi, "Saldo awal (Rp)", isi=str(lama.saldo_awal))
            entry_cadangan = buat_isian(isi, "Dana cadangan (Rp)", isi=str(lama.dana_cadangan))
        else:
            entry_mulai = buat_isian(isi, "Tanggal mulai (TTTT-BB-HH)", isi=hari_ini.isoformat())
            entry_selesai = buat_isian(isi, "Tanggal selesai (TTTT-BB-HH)",
                                       isi=(hari_ini + timedelta(days=29)).isoformat())
            entry_saldo = buat_isian(isi, "Saldo awal (Rp)", "contoh 1.500.000")
            entry_cadangan = buat_isian(isi, "Dana cadangan (Rp)", "uang yang tidak boleh terpakai")

        def simpan():
            try:
                periode = PeriodeAnggaran(baca_tanggal(entry_mulai.get(), "Tanggal mulai"),
                                          baca_tanggal(entry_selesai.get(), "Tanggal selesai"),
                                          baca_angka(entry_saldo.get(), "Saldo awal", True),
                                          baca_angka(entry_cadangan.get(), "Dana cadangan", True))
                dompet_baru = Dompet(periode)
                if self.__dompet is not None:
                    for transaksi in self.__dompet.daftar_transaksi:
                        dompet_baru.tambah(transaksi)
                self.__dompet = dompet_baru
                self.__penyimpanan.simpan(self.__dompet)
                jendela.destroy()
                self.tampilkan_dasbor()
            except SakuSurviveError as e:
                self.tampilkan_error(e)

        buat_tombol(isi, "Simpan", simpan).pack(fill="x", pady=(16, 0))
        jendela.after(200, jendela.grab_set)

    # Tab Transaksi

    def buat_tab_transaksi(self, tab):
        form = ctk.CTkFrame(tab, fg_color=KARTU, border_width=1, border_color=GARIS, width=300)
        form.pack(side="left", fill="y", padx=(0, 12), pady=4)
        form.pack_propagate(False)
        isi = ctk.CTkFrame(form, fg_color="transparent")
        isi.pack(fill="both", expand=True, padx=20, pady=16)

        ctk.CTkLabel(isi, text="Catat transaksi", font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w")
        self.__pilih_jenis = ctk.CTkSegmentedButton(isi, values=["Pengeluaran", "Pemasukan"],
                                                    command=self.ganti_jenis, selected_color=UNGU,
                                                    selected_hover_color=UNGU_TUA)
        self.__pilih_jenis.set("Pengeluaran")
        self.__pilih_jenis.pack(fill="x", pady=(10, 0))
        self.__entry_jumlah = buat_isian(isi, "Jumlah (Rp)", "contoh 15.000")
        self.__entry_tanggal = buat_isian(isi, "Tanggal (TTTT-BB-HH)", isi=date.today().isoformat())
        ctk.CTkLabel(isi, text="Kategori", text_color=ABU).pack(anchor="w", pady=(8, 0))
        self.__pilih_kategori = ctk.CTkOptionMenu(isi, values=[""], fg_color=ABU_MUDA,
                                                  button_color=GARIS, button_hover_color="#CFD6DE",
                                                  text_color="black")
        self.__pilih_kategori.pack(fill="x")
        self.__entry_catatan = buat_isian(isi, "Catatan (boleh kosong)", "contoh makan siang")
        buat_tombol(isi, "Simpan Transaksi", self.simpan_transaksi).pack(fill="x", pady=(16, 0))
        self.ganti_jenis("Pengeluaran")

        daftar = ctk.CTkFrame(tab, fg_color=KARTU, border_width=1, border_color=GARIS)
        daftar.pack(side="left", fill="both", expand=True, pady=4)
        atas = ctk.CTkFrame(daftar, fg_color="transparent")
        atas.pack(fill="x", padx=16, pady=(12, 8))
        ctk.CTkLabel(atas, text="Riwayat transaksi", font=ctk.CTkFont(size=16, weight="bold")).pack(side="left")
        ctk.CTkButton(atas, text="Hapus yang dipilih", command=self.hapus_transaksi, width=140,
                      fg_color=KARTU, text_color="#C62828", border_width=1,
                      border_color="#E8B4B4", hover_color="#FBEAEA").pack(side="right")

        style = ttk.Style()
        style.configure("Treeview", rowheight=28, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))
        self.__tabel = ttk.Treeview(daftar, columns=("tanggal", "jenis", "kategori", "jumlah", "catatan"),
                                    show="headings", selectmode="browse")
        for kolom, judul, lebar in [("tanggal", "Tanggal", 110), ("jenis", "Jenis", 100),
                                    ("kategori", "Kategori", 120), ("jumlah", "Jumlah", 110),
                                    ("catatan", "Catatan", 200)]:
            self.__tabel.heading(kolom, text=judul)
            self.__tabel.column(kolom, width=lebar)
        self.__tabel.column("jumlah", anchor="e")
        self.__tabel.pack(fill="both", expand=True, padx=16, pady=(0, 16))

    def ganti_jenis(self, jenis):
        if jenis == "Pemasukan":
            nama_kategori = [KATEGORI_PEMASUKAN.nama]
        else:
            nama_kategori = [k.nama for k in DAFTAR_KATEGORI]
        self.__pilih_kategori.configure(values=nama_kategori)
        self.__pilih_kategori.set(nama_kategori[0])

    def cari_kategori(self, nama):
        if nama == KATEGORI_PEMASUKAN.nama:
            return KATEGORI_PEMASUKAN
        for kategori in DAFTAR_KATEGORI:
            if kategori.nama == nama:
                return kategori
        raise InputTidakValidError("Pilih kategori terlebih dahulu.")

    def isi_tabel_transaksi(self):
        # Transaksi terbaru di atas. iid diisi indeks asli supaya hapus tetap tepat.
        daftar = list(enumerate(self.__dompet.daftar_transaksi))
        daftar.sort(key=lambda item: item[1].tanggal, reverse=True)
        for indeks, t in daftar:
            self.__tabel.insert("", "end", iid=str(indeks), values=(
                format_tanggal(t.tanggal), t.jenis.capitalize(), t.kategori.nama,
                format_rupiah(t.jumlah), t.catatan))

    def simpan_transaksi(self):
        try:
            dompet = self.ambil_dompet()
            transaksi = buat_transaksi(self.__pilih_jenis.get().lower(),
                                       baca_angka(self.__entry_jumlah.get(), "Jumlah"),
                                       baca_tanggal(self.__entry_tanggal.get()),
                                       self.cari_kategori(self.__pilih_kategori.get()),
                                       self.__entry_catatan.get())
            dompet.tambah(transaksi)
            self.__penyimpanan.simpan(dompet)
            self.__entry_jumlah.delete(0, "end")
            self.__entry_catatan.delete(0, "end")
            self.tampilkan_dasbor()
        except SakuSurviveError as e:
            self.tampilkan_error(e)

    def hapus_transaksi(self):
        try:
            dompet = self.ambil_dompet()
            pilihan = self.__tabel.selection()
            if len(pilihan) == 0:
                raise InputTidakValidError("Pilih transaksi yang ingin dihapus.")
            if messagebox.askyesno("SakuSurvive", "Hapus transaksi ini?", parent=self):
                dompet.hapus(int(pilihan[0]))
                self.__penyimpanan.simpan(dompet)
                self.tampilkan_dasbor()
        except SakuSurviveError as e:
            self.tampilkan_error(e)

    # Tab Simulasi

    def buat_tab_simulasi(self, tab):
        form = ctk.CTkFrame(tab, fg_color=KARTU, border_width=1, border_color=GARIS, width=320)
        form.pack(side="left", fill="y", padx=(0, 12), pady=4)
        form.pack_propagate(False)
        isi = ctk.CTkFrame(form, fg_color="transparent")
        isi.pack(fill="both", expand=True, padx=20, pady=16)
        ctk.CTkLabel(isi, text="Coba skenario", font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(isi, text="Data aslimu tidak berubah.", text_color=ABU).pack(anchor="w")
        self.__entry_beli = buat_isian(isi, "Rencana pembelian (Rp)", "contoh 300.000")
        self.__entry_hemat = buat_isian(isi, "Kurangi pengeluaran harian (%)", "contoh 20")
        self.__entry_masuk = buat_isian(isi, "Pemasukan tambahan (Rp)", "contoh 100.000")
        buat_tombol(isi, "Simulasikan", self.jalankan_simulasi).pack(fill="x", pady=(16, 0))

        hasil = ctk.CTkFrame(tab, fg_color=KARTU, border_width=1, border_color=GARIS)
        hasil.pack(side="left", fill="x", expand=True, anchor="n", pady=4)
        tabel = ctk.CTkFrame(hasil, fg_color="transparent")
        tabel.pack(fill="x", padx=20, pady=16)
        tabel.columnconfigure(0, weight=1)
        ctk.CTkLabel(tabel, text="Sebelum", text_color=ABU, width=140, anchor="e").grid(row=0, column=1)
        ctk.CTkLabel(tabel, text="Sesudah", text_color=ABU, width=140, anchor="e").grid(row=0, column=2)

        self.__hasil_simulasi = []
        nama_baris = ["Saldo sekarang", "Rata-rata pengeluaran harian", "Prediksi saldo akhir",
                      "Batas aman per hari", "Status"]
        for i in range(len(nama_baris)):
            ctk.CTkLabel(tabel, text=nama_baris[i], anchor="w").grid(row=i + 1, column=0, sticky="w", pady=6)
            label_sebelum = ctk.CTkLabel(tabel, text="-", width=140, anchor="e",
                                         font=ctk.CTkFont(weight="bold"))
            label_sebelum.grid(row=i + 1, column=1)
            label_sesudah = ctk.CTkLabel(tabel, text="-", width=140, anchor="e",
                                         font=ctk.CTkFont(weight="bold"))
            label_sesudah.grid(row=i + 1, column=2)
            self.__hasil_simulasi.append((label_sebelum, label_sesudah))

    def jalankan_simulasi(self):
        try:
            sebelum, sesudah = self.__simulasi.simulasikan(
                self.ambil_dompet(), date.today(),
                beli=baca_angka(self.__entry_beli.get(), "Rencana pembelian", True),
                hemat_persen=baca_persen(self.__entry_hemat.get(), "Persentase hemat"),
                pemasukan=baca_angka(self.__entry_masuk.get(), "Pemasukan tambahan", True))
        except SakuSurviveError as e:
            self.tampilkan_error(e)
            return

        semua_hasil = [sebelum, sesudah]
        for kolom in range(2):
            h = semua_hasil[kolom]
            nilai = [format_rupiah(h.saldo_sekarang), format_rupiah(h.rata_harian),
                     format_rupiah(h.saldo_akhir), format_rupiah(h.batas_harian), h.status]
            for baris in range(len(nilai)):
                self.__hasil_simulasi[baris][kolom].configure(text=nilai[baris], text_color="black")
            self.__hasil_simulasi[4][kolom].configure(text_color=WARNA_STATUS[h.status])

    # Tab Asisten Pengeluaran

    def buat_kotak_asisten(self, tab, judul, keterangan):
        kotak = ctk.CTkFrame(tab, fg_color=KARTU, border_width=1, border_color=GARIS)
        kotak.pack(side="left", fill="both", expand=True, padx=4, pady=4)
        isi = ctk.CTkFrame(kotak, fg_color="transparent")
        isi.pack(fill="both", expand=True, padx=16, pady=16)
        ctk.CTkLabel(isi, text=judul, font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(isi, text=keterangan, text_color=ABU, wraplength=280, justify="left").pack(anchor="w")
        return isi

    def buat_label_hasil(self, induk):
        label = ctk.CTkLabel(induk, text="", wraplength=280, justify="left")
        label.pack(anchor="w", pady=(14, 0))
        return label

    def buat_tab_asisten(self, tab):
        kotak_masak = self.buat_kotak_asisten(tab, "Masak atau beli?",
                                              "Bandingkan biaya masak per porsi dengan harga beli.")
        self.__entry_bahan = buat_isian(kotak_masak, "Biaya bahan (Rp)", "contoh 30.000")
        self.__entry_porsi = buat_isian(kotak_masak, "Jumlah porsi", isi="1")
        self.__entry_lain = buat_isian(kotak_masak, "Biaya lain per porsi (Rp)", "gas, minyak (boleh kosong)")
        self.__entry_harga_beli = buat_isian(kotak_masak, "Harga beli per porsi (Rp)", "contoh 15.000")
        buat_tombol(kotak_masak, "Bandingkan", self.cek_masak_beli).pack(fill="x", pady=(14, 0))
        self.__hasil_masak = self.buat_label_hasil(kotak_masak)

        kotak_beli = self.buat_kotak_asisten(tab, "Evaluasi pembelian",
                                             "Cek apakah barang ini aman dibeli sekarang.")
        self.__entry_harga = buat_isian(kotak_beli, "Harga barang (Rp)", "contoh 250.000")
        self.__entry_diskon = buat_isian(kotak_beli, "Diskon (%)", "boleh kosong")
        buat_tombol(kotak_beli, "Evaluasi", self.cek_pembelian).pack(fill="x", pady=(14, 0))
        self.__hasil_beli = self.buat_label_hasil(kotak_beli)

        kotak_alokasi = self.buat_kotak_asisten(tab, "Saran alokasi anggaran",
                                                "Membagi saldo di atas dana cadangan ke kategori "
                                                "tidak wajib, sesuai kebiasaan pengeluaranmu.")
        buat_tombol(kotak_alokasi, "Buat Saran", self.cek_alokasi).pack(fill="x", pady=(14, 0))
        self.__hasil_alokasi = self.buat_label_hasil(kotak_alokasi)

    def tampilkan_saran(self, label, saran, warna):
        label.configure(text=f"{saran.judul}\n\n{saran.alasan}", text_color=warna)

    def cek_masak_beli(self):
        try:
            saran = MasakVsBeli(baca_angka(self.__entry_bahan.get(), "Biaya bahan"),
                                baca_angka(self.__entry_porsi.get(), "Jumlah porsi"),
                                baca_angka(self.__entry_harga_beli.get(), "Harga beli"),
                                baca_angka(self.__entry_lain.get(), "Biaya lain", True)).evaluasi()
            self.tampilkan_saran(self.__hasil_masak, saran, "black")
        except SakuSurviveError as e:
            self.tampilkan_error(e)

    def cek_pembelian(self):
        try:
            dompet = self.ambil_dompet()
            hasil = self.__prediktor.prediksi(dompet, date.today())
            saran = EvaluasiPembelian(baca_angka(self.__entry_harga.get(), "Harga"),
                                      baca_persen(self.__entry_diskon.get(), "Diskon"),
                                      hasil, dompet.periode.dana_cadangan).evaluasi()
            if saran.judul == "Layak dibeli":
                warna = WARNA_STATUS["Aman"]
            elif saran.judul == "Sebaiknya ditunda":
                warna = WARNA_STATUS["Waspada"]
            else:
                warna = WARNA_STATUS["Kritis"]
            self.tampilkan_saran(self.__hasil_beli, saran, warna)
        except SakuSurviveError as e:
            self.tampilkan_error(e)

    def cek_alokasi(self):
        try:
            dompet = self.ambil_dompet()
            kategori_bebas = [k.nama for k in DAFTAR_KATEGORI if not k.wajib]
            saran = AlokasiAnggaran(dompet.saldo() - dompet.periode.dana_cadangan,
                                    self.__analisis.total_per_kategori(dompet),
                                    kategori_bebas).evaluasi()
            self.tampilkan_saran(self.__hasil_alokasi, saran, "black")
        except SakuSurviveError as e:
            self.tampilkan_error(e)
