from datetime import date, timedelta
import json
import uuid
from pathlib import Path

from PIL import Image
import tkinter as tk
from tkinter import filedialog, messagebox
from tkinter import font as tkfont
import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

from .errors import InputTidakValidError, SakuSurviveError
from .laporan import AnalisisLaporan
from .model import (
    DAFTAR_KATEGORI, KATEGORI_PEMASUKAN, Pemasukan, Pengeluaran,
    Dompet, PeriodeAnggaran, buat_transaksi, cek_angka, format_rupiah,
    format_tanggal, NAMA_BULAN,
)
from .penyimpanan import EksporCSV
from .prediksi import AnalisisPengeluaran, RataRata, RataRataBerbobot, SimulasiSkenario
from .rekomendasi import AlokasiAnggaran, EvaluasiPembelian, MasakVsBeli, Saran
from .wishlist import PenyimpananWishlist
from .tipografi import tentukan_keluarga_font

UNGU = "#7E62B8"
UNGU_TUA = "#684FA0"
PINK = "#F2A9C0"
KRIM = "#F8EEDB"
KARTU = "#FFF8EA"
INPUT_KRIM = "#FFFDF6"
ABU = "#6B6275"
GARIS = "#E9DFD0"
ABU_MUDA = "#F6E4EB"
PUTIH = "#FFFFFF"
WARNA_STATUS = {"Aman": "#0E7A5F", "Waspada": "#B45309", "Kritis": "#C62828"}
PESAN_STATUS = {
    "Aman": "Kondisi keuanganmu masih dalam batas aman.",
    "Waspada": "Pengeluaran perlu dijaga agar dana cadangan tidak terpakai.",
    "Kritis": "Pola pengeluaran saat ini berisiko menghabiskan saldo sebelum periode selesai.",
}

ctk.set_appearance_mode("light")

FONT_BODY = "Nunito"
FONT_DISPLAY = "Baloo 2"
FONT_UI = FONT_BODY
HOVER_KARTU = "#FFF7FB"


def siapkan_tipografi(root):
    global FONT_BODY, FONT_DISPLAY, FONT_UI
    try:
        tersedia = tkfont.families(root)
    except Exception:
        tersedia = ()

    FONT_BODY, FONT_DISPLAY = tentukan_keluarga_font(tersedia)
    FONT_UI = FONT_BODY

    try:
        import matplotlib
        matplotlib.rcParams["font.family"] = FONT_BODY
    except Exception:
        pass


def font_ui(*args, **kwargs):
    kwargs.setdefault("family", FONT_BODY)
    return ctk.CTkFont(*args, **kwargs)


def font_heading(*args, **kwargs):
    kwargs.setdefault("family", FONT_DISPLAY)
    kwargs.setdefault("weight", "bold")
    return ctk.CTkFont(*args, **kwargs)


def _campur_warna(warna_awal, warna_akhir, fraksi):
    awal = tuple(int(warna_awal[i:i + 2], 16) for i in (1, 3, 5))
    akhir = tuple(int(warna_akhir[i:i + 2], 16) for i in (1, 3, 5))
    hasil = tuple(round(a + (b - a) * fraksi) for a, b in zip(awal, akhir))
    return "#" + "".join(f"{nilai:02X}" for nilai in hasil)


def pasang_hover_kartu(kartu, warna_normal=KARTU, garis_normal=GARIS):
    if getattr(kartu, "_saku_hover_attached", False):
        return

    keadaan = {"cek": None}

    def pointer_masih_di_kartu():
        try:
            root = kartu.winfo_toplevel()
            target = root.winfo_containing(root.winfo_pointerx(), root.winfo_pointery())
            while target is not None:
                if target == kartu:
                    return True
                target = getattr(target, "master", None)
        except Exception:
            pass
        return False

    def masuk(_event=None):
        if keadaan["cek"] is not None:
            try:
                kartu.after_cancel(keadaan["cek"])
            except Exception:
                pass
            keadaan["cek"] = None
        try:
            kartu.configure(fg_color=HOVER_KARTU, border_color=PINK)
        except Exception:
            pass

    def keluar(_event=None):
        def pulihkan():
            keadaan["cek"] = None
            if not pointer_masih_di_kartu():
                try:
                    kartu.configure(fg_color=warna_normal, border_color=garis_normal)
                except Exception:
                    pass
        if keadaan["cek"] is not None:
            try:
                kartu.after_cancel(keadaan["cek"])
            except Exception:
                pass
        keadaan["cek"] = kartu.after(70, pulihkan)

    def pasang(widget):
        if getattr(widget, "_saku_hover_child_attached", False):
            return
        try:
            widget._saku_hover_child_attached = True
            widget.bind("<Enter>", masuk, add="+")
            widget.bind("<Leave>", keluar, add="+")
            for anak in widget.winfo_children():
                pasang(anak)
        except Exception:
            return

    kartu._saku_hover_attached = True
    pasang(kartu)


def baca_angka(teks, nama, boleh_nol=False):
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


def buat_tombol(induk, teks, perintah, lebar=None, sekunder=False):
    opsi = {
        "text": teks,
        "command": perintah,
        "height": 43,
        "fg_color": KARTU if sekunder else UNGU,
        "hover_color": ABU_MUDA if sekunder else UNGU_TUA,
        "text_color": UNGU_TUA if sekunder else PUTIH,
        "border_width": 1 if sekunder else 0,
        "border_color": GARIS if sekunder else UNGU,
        "corner_radius": 15,
        "font": font_ui(size=13, weight="bold"),
    }
    if lebar is not None:
        opsi["width"] = lebar
    return ctk.CTkButton(induk, **opsi)


def buat_isian(induk, label, petunjuk="", isi=""):
    ctk.CTkLabel(induk, text=label, text_color=ABU,
                 font=font_ui(size=12, weight="bold")).pack(anchor="w", pady=(11, 5))
    entry = ctk.CTkEntry(
        induk, placeholder_text=petunjuk, height=43, corner_radius=14,
        border_color=GARIS, fg_color=INPUT_KRIM, text_color=UNGU_TUA,
        font=font_ui(size=12), placeholder_text_color="#A79BAE",
    )
    entry.pack(fill="x")
    if isi != "":
        entry.insert(0, isi)
    return entry


def buat_kartu(induk, judul, nilai="-", keterangan="", aksen=UNGU):
    kartu = ctk.CTkFrame(induk, fg_color=KARTU, border_width=1,
                         border_color=GARIS, corner_radius=20)
    ikon_judul = {
        "Saldo sekarang": "💜",
        "Pengeluaran bulan ini": "🛍️",
        "Pemasukan bulan ini": "🌷",
        "Batas aman per hari": "☀️",
        "Batas harian": "☀️",
        "Sisa hari": "🗓️",
        "Prediksi saldo akhir": "🔮",
        "Total pengeluaran": "🛍️",
        "Total pemasukan": "🌷",
        "Rata-rata per hari": "🗓️",
        "Selisih pemasukan": "✨",
    }
    kepala = ctk.CTkFrame(kartu, fg_color="transparent")
    kepala.pack(fill="x", padx=16, pady=(15, 7))
    ikon = ctk.CTkLabel(
        kepala, text=ikon_judul.get(judul, "✦"), width=38, height=38,
        corner_radius=13, fg_color=ABU_MUDA, text_color=UNGU_TUA,
        font=font_ui(size=17),
    )
    ikon.pack(side="left")
    ctk.CTkLabel(kepala, text=judul, text_color=ABU,
                 font=font_ui(size=12, weight="bold"),
                 wraplength=170, justify="left").pack(side="left", padx=(10, 0))
    isi = ctk.CTkFrame(kartu, fg_color="transparent")
    isi.pack(fill="both", expand=True, padx=17, pady=(0, 15))
    label_nilai = ctk.CTkLabel(isi, text=nilai, text_color=UNGU_TUA,
                               font=font_ui(size=21, weight="bold"))
    label_nilai.pack(anchor="w", pady=(1, 3))
    label_keterangan = ctk.CTkLabel(isi, text=keterangan, text_color=ABU,
                                    font=font_ui(size=11), wraplength=220,
                                    justify="left")
    label_keterangan.pack(anchor="w")
    garis_aksen = ctk.CTkFrame(kartu, fg_color=aksen, height=4, corner_radius=3)
    garis_aksen.pack(fill="x", padx=17, pady=(0, 12))
    pasang_hover_kartu(kartu)
    return kartu, label_nilai, label_keterangan

class PilihanKartu:
    def __init__(self, induk, values, command=None, tinggi=40, ukuran_font=11):
        self._frame = ctk.CTkFrame(
            induk, fg_color="#F1E8F3", corner_radius=14,
            border_width=1, border_color=GARIS,
        )
        self._values = list(values)
        self._command = command
        self._tinggi = tinggi
        self._ukuran_font = ukuran_font
        self._nilai = self._values[0] if self._values else ""
        self._tombol = {}
        for kolom, nilai in enumerate(self._values):
            self._frame.grid_columnconfigure(kolom, weight=1, uniform="pilihan")
            tombol = ctk.CTkButton(
                self._frame, text=nilai, height=tinggi, corner_radius=11,
                fg_color=KARTU, hover_color="#F8E2EC", text_color=UNGU_TUA,
                border_width=1, border_color="#E6D8E8",
                font=font_ui(size=ukuran_font, weight="bold"),
                command=lambda v=nilai: self._pilih(v, panggil=True),
            )
            tombol.grid(row=0, column=kolom, sticky="ew", padx=3, pady=3)
            self._tombol[nilai] = tombol
        self._perbarui_tampilan()

    def _perbarui_tampilan(self):
        for nilai, tombol in self._tombol.items():
            aktif = nilai == self._nilai
            tombol.configure(
                text=(f"✓  {nilai}" if aktif else nilai),
                fg_color=UNGU if aktif else KARTU,
                hover_color=UNGU_TUA if aktif else "#F8E2EC",
                text_color=PUTIH if aktif else UNGU_TUA,
                border_color=PINK if aktif else "#E6D8E8",
                border_width=2 if aktif else 1,
            )

    def _pilih(self, nilai, panggil=False):
        if nilai not in self._tombol:
            return
        self._nilai = nilai
        self._perbarui_tampilan()
        if panggil and callable(self._command):
            self._command(nilai)

    def set(self, nilai):
        self._pilih(nilai, panggil=False)

    def get(self):
        return self._nilai

    def configure(self, **kwargs):
        if "values" in kwargs:
            nilai_sebelumnya = self._nilai
            self._values = list(kwargs.pop("values"))
            for tombol in self._tombol.values():
                tombol.destroy()
            self._tombol.clear()
            for kolom, nilai in enumerate(self._values):
                self._frame.grid_columnconfigure(kolom, weight=1, uniform="pilihan")
                tombol = ctk.CTkButton(
                    self._frame, text=nilai, height=self._tinggi, corner_radius=11,
                    fg_color=KARTU, hover_color="#F8E2EC", text_color=UNGU_TUA,
                    border_width=1, border_color="#E6D8E8",
                    font=font_ui(size=self._ukuran_font, weight="bold"),
                    command=lambda v=nilai: self._pilih(v, panggil=True),
                )
                tombol.grid(row=0, column=kolom, sticky="ew", padx=3, pady=3)
                self._tombol[nilai] = tombol
            self._nilai = nilai_sebelumnya if nilai_sebelumnya in self._tombol else (self._values[0] if self._values else "")
            self._perbarui_tampilan()
        if "command" in kwargs:
            self._command = kwargs.pop("command")
        if kwargs:
            self._frame.configure(**kwargs)

    def pack(self, *args, **kwargs):
        return self._frame.pack(*args, **kwargs)

    def grid(self, *args, **kwargs):
        return self._frame.grid(*args, **kwargs)

    def place(self, *args, **kwargs):
        return self._frame.place(*args, **kwargs)


class PanelHasilSaran(ctk.CTkFrame):
    def __init__(self, induk):
        super().__init__(induk, fg_color=ABU_MUDA, corner_radius=17,
                         border_width=1, border_color="#EAD4E2")
        self._judul = ctk.CTkLabel(
            self, text="Hasil rekomendasi akan tampil di sini.",
            text_color=UNGU_TUA, font=font_heading(size=16),
            justify="left", anchor="w", wraplength=490,
        )
        self._judul.pack(fill="x", padx=16, pady=(13, 3), anchor="w")
        self._alasan = ctk.CTkLabel(
            self, text="Isi data lalu pilih tombol untuk melihat saran Peekaboo.",
            text_color=ABU, font=font_ui(size=13),
            justify="left", anchor="w", wraplength=490,
        )
        self._alasan.pack(fill="x", padx=16, pady=(0, 14), anchor="w")

    def tampilkan(self, saran, warna=UNGU_TUA):
        self._judul.configure(text=saran.judul, text_color=warna)
        self._alasan.configure(text=saran.alasan)


class TabelTransaksiSaku(ctk.CTkFrame):

    TINGGI_HEADER = 36
    TINGGI_BARIS = 38
    MAKS_BARIS_TERLIHAT = 4

    def __init__(self, induk, transaksi, tinggi=6, ringkas=False):
        super().__init__(induk, fg_color="transparent", corner_radius=12)
        self._terpilih = None
        self._baris = {}
        self._canvas = None
        self._scrollbar_tampil = False
        self._sedang_atur = False
        self._kolom = (
            [("Tanggal", 1), ("Jenis", 1), ("Kategori", 1), ("Jumlah", 1)]
            if ringkas else
            [("Tanggal", 1), ("Jenis", 1), ("Kategori", 1), ("Jumlah", 1), ("Keterangan", 2)]
        )

        data = list(enumerate(transaksi))
        data.sort(key=lambda item: item[1].tanggal, reverse=True)

        kepala = ctk.CTkFrame(
            self, fg_color="#EDE2F2", corner_radius=9,
            border_width=1, border_color="#D8C8E4",
            height=self.TINGGI_HEADER
        )
        kepala.pack(fill="x", pady=(0, 4))
        kepala.configure(height=self.TINGGI_HEADER)
        kepala.pack_propagate(False)
        kepala.grid_propagate(False)
        kepala.grid_rowconfigure(0, weight=1)
        for i, (judul, bobot) in enumerate(self._kolom):
            kepala.grid_columnconfigure(i, weight=bobot, uniform="kolom_transaksi")
            sel = ctk.CTkFrame(kepala, fg_color="transparent", corner_radius=0)
            sel.grid(row=0, column=i, sticky="nsew", padx=(0, 1))
            if i < len(self._kolom) - 1:
                ctk.CTkFrame(sel, fg_color="#D8C8E4", width=1).pack(
                    side="right", fill="y", pady=5
                )
            ctk.CTkLabel(
                sel, text=judul, text_color=UNGU_TUA,
                font=font_ui(size=10, weight="bold"),
                anchor="center"
            ).pack(fill="both", expand=True, padx=4)

        if not data:
            tinggi_area = 62
        else:
            tinggi_area = min(
                len(data), self.MAKS_BARIS_TERLIHAT
            ) * (self.TINGGI_BARIS + 2) + 6

        badan = ctk.CTkFrame(
            self, fg_color=KARTU, corner_radius=10,
            border_width=1, border_color=GARIS,
            height=tinggi_area
        )
        badan.pack(fill="x", expand=False)
        badan.configure(height=tinggi_area)
        badan.pack_propagate(False)
        badan.grid_rowconfigure(0, weight=1)
        badan.grid_columnconfigure(0, weight=1)

        self._canvas = tk.Canvas(
            badan, height=int(self._apply_widget_scaling(tinggi_area)), bg=KARTU,
            highlightthickness=0, bd=0, relief="flat"
        )
        self._canvas.grid(row=0, column=0, sticky="nsew", padx=(4, 0), pady=3)

        self._isi = ctk.CTkFrame(
            self._canvas, fg_color=KARTU, corner_radius=0
        )
        self._jendela = self._canvas.create_window(
            (0, 0), window=self._isi, anchor="nw"
        )

        self._scrollbar = ctk.CTkScrollbar(
            badan, orientation="vertical",
            command=self._canvas.yview, width=11, height=1,
            fg_color=KARTU, button_color=PINK,
            button_hover_color=UNGU
        )
        self._canvas.configure(yscrollcommand=self._atur_scrollbar)

        self._canvas.bind("<Configure>", self._saat_canvas_berubah)
        self._isi.bind("<Configure>", self._saat_isi_berubah)
        self._canvas.bind("<MouseWheel>", self._gulir_mouse, add="+")
        self._canvas.bind("<Button-4>", self._gulir_mouse, add="+")
        self._canvas.bind("<Button-5>", self._gulir_mouse, add="+")
        self.after(150, self._sinkronkan_scrollbar)

        if not data:
            ctk.CTkLabel(
                self._isi,
                text="Belum ada transaksi. Yuk catat transaksi pertamamu! 🌷",
                text_color=ABU, font=font_ui(size=11),
                height=52, fg_color="#F8F0F5", corner_radius=9,
            ).grid(
                row=0, column=0, columnspan=len(self._kolom),
                sticky="ew", padx=5, pady=4
            )
            self._isi.grid_columnconfigure(0, weight=1)
            return

        for i, (_, bobot) in enumerate(self._kolom):
            self._isi.grid_columnconfigure(i, weight=bobot, uniform="kolom_transaksi")

        for urutan, (indeks, item) in enumerate(data):
            values = [
                format_tanggal(item.tanggal),
                ("↑ Pemasukan" if item.jenis == "pemasukan" else "↓ Pengeluaran"),
                item.kategori.nama,
                format_rupiah(item.jumlah),
            ]
            if not ringkas:
                keterangan = (item.catatan or "").strip()
                if not keterangan:
                    keterangan = (
                        "Pemasukan diterima" if item.jenis == "pemasukan"
                        else f"Pengeluaran untuk {item.kategori.nama}"
                    )
                values.append(keterangan)

            warna = KARTU if urutan % 2 == 0 else "#FFF5F8"
            baris = ctk.CTkFrame(
                self._isi, fg_color=warna, corner_radius=6,
                border_width=1, border_color="#E8DCE8",
                height=self.TINGGI_BARIS
            )
            baris.grid(
                row=urutan, column=0, columnspan=len(self._kolom),
                sticky="ew", padx=2, pady=1
            )
            baris.configure(height=self.TINGGI_BARIS)
            baris.grid_propagate(False)
            baris.grid_rowconfigure(0, weight=1)
            self._baris[str(indeks)] = (baris, warna)

            for col, ((judul, bobot), nilai) in enumerate(zip(self._kolom, values)):
                baris.grid_columnconfigure(col, weight=bobot, uniform="kolom_transaksi")
                sel = ctk.CTkFrame(baris, fg_color="transparent", corner_radius=0)
                sel.grid(row=0, column=col, sticky="nsew", padx=(0, 1), pady=1)
                warna_teks = (
                    "#16805D" if item.jenis == "pemasukan" and judul == "Jenis" else
                    "#B85D78" if item.jenis == "pengeluaran" and judul == "Jenis" else
                    UNGU_TUA if judul == "Jumlah" else ABU
                )
                label = ctk.CTkLabel(
                    sel, text=str(nilai), text_color=warna_teks,
                    font=font_ui(
                        size=10,
                        weight="bold" if judul in ("Jenis", "Jumlah") else "normal"
                    ),
                    anchor="e" if judul == "Jumlah" else "w",
                    justify="left",
                    wraplength=190 if judul == "Keterangan" else 115,
                )
                if col < len(self._kolom) - 1:
                    ctk.CTkFrame(sel, fg_color="#E8DCE8", width=1).pack(
                        side="right", fill="y", pady=5
                    )
                label.pack(fill="both", expand=True, padx=7)
                for target in (baris, sel, label):
                    target.bind(
                        "<Button-1>",
                        lambda _e, key=str(indeks): self.pilih(key), add="+"
                    )
                    target.bind(
                        "<Enter>",
                        lambda _e, key=str(indeks): self._hover(key, True), add="+"
                    )
                    target.bind(
                        "<Leave>",
                        lambda _e, key=str(indeks): self._hover(key, False), add="+"
                    )
                    target.bind("<MouseWheel>", self._gulir_mouse, add="+")
                    target.bind("<Button-4>", self._gulir_mouse, add="+")
                    target.bind("<Button-5>", self._gulir_mouse, add="+")

            baris.bind("<MouseWheel>", self._gulir_mouse, add="+")
            baris.bind("<Button-4>", self._gulir_mouse, add="+")
            baris.bind("<Button-5>", self._gulir_mouse, add="+")

    def _saat_canvas_berubah(self, event):
        self._canvas.itemconfigure(self._jendela, width=event.width)
        self.after_idle(self._sinkronkan_scrollbar)

    def _saat_isi_berubah(self, _event):
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))
        self.after_idle(self._sinkronkan_scrollbar)

    def _perlu_gulir(self):
        return self._isi.winfo_reqheight() > self._canvas.winfo_height() + 2

    def _atur_scrollbar(self, awal, akhir):
        if self._sedang_atur:
            return
        self._sedang_atur = True
        try:
            self._scrollbar.set(awal, akhir)
        finally:
            self._sedang_atur = False

    def _sinkronkan_scrollbar(self):
        if self._scrollbar is None or not self.winfo_exists():
            return
        perlu = self._perlu_gulir()
        if perlu == self._scrollbar_tampil:
            return
        self._scrollbar_tampil = perlu
        if perlu:
            self._scrollbar.grid(row=0, column=1, sticky="ns", padx=(2, 4), pady=4)
        else:
            self._scrollbar.grid_forget()
            self._canvas.yview_moveto(0)

    def _gulir_mouse(self, event):
        if self._canvas is None or not self._perlu_gulir():
            return
        if getattr(event, "num", None) == 4:
            langkah = -1
        elif getattr(event, "num", None) == 5:
            langkah = 1
        else:
            delta = getattr(event, "delta", 0)
            langkah = -1 if delta > 0 else 1
        self._canvas.yview_scroll(langkah, "units")
        return "break"

    def _hover(self, key, aktif):
        if key == self._terpilih:
            return
        data = self._baris.get(key)
        if data:
            frame, normal = data
            try:
                frame.configure(
                    fg_color="#F9EDF4" if aktif else normal,
                    border_color=PINK if aktif else "#E8DCE8"
                )
            except Exception:
                pass

    def pilih(self, key):
        sebelumnya = self._baris.get(self._terpilih)
        if sebelumnya:
            sebelumnya[0].configure(
                fg_color=sebelumnya[1], border_color="#E8DCE8"
            )
        self._terpilih = key
        sekarang = self._baris.get(key)
        if sekarang:
            sekarang[0].configure(
                fg_color="#EADDF5", border_color=UNGU
            )

    def selection(self):
        return (self._terpilih,) if self._terpilih is not None else ()


class AplikasiSakuSurvive(ctk.CTk):
    def __init__(self, dompet, prediktor, penyimpanan):
        super().__init__()
        siapkan_tipografi(self)
        self.title("SakuSurvive | Personal Finance")
        self.geometry("1240x760")
        self.minsize(1040, 650)
        self.configure(fg_color=KRIM)

        self.__dompet = dompet
        self.__prediktor = prediktor
        self.__penyimpanan = penyimpanan
        self.__analisis = AnalisisPengeluaran()
        self.__laporan = AnalisisLaporan()
        self.__simulasi = SimulasiSkenario(prediktor)
        self.__ekspor = EksporCSV()
        self.__daftar_metode = {
            "Rata-rata": RataRata(),
            "Rata-rata berbobot": RataRataBerbobot(),
        }
        self.__halaman_aktif = "Dasbor"
        self.__rentang_grafik = "14 hari"
        self.__tanggal_kalender_terpilih = None
        self.__tombol_kalender = {}
        self.__warna_kalender = {}
        self.__bulan_laporan = date.today().replace(day=1)
        self.__asset_dir = Path(__file__).resolve().parent.parent / "assets" / "peekaboo"
        self.__decor_dir = Path(__file__).resolve().parent.parent / "assets" / "decor"
        self.__image_cache = {}
        self.__dekor_gambar = []
        self.__pembelian_terakhir = None
        self.__wishlist_item_terpilih = None
        self.__jendela_wishlist = None
        self.__prioritas_beli = "Dapat ditunda"
        self.__tombol_prioritas_beli = {}

        self.__wishlist_store = PenyimpananWishlist()
        self.__wishlist = self._muat_wishlist()

        self.__sidebar = ctk.CTkFrame(self, width=232, fg_color=UNGU_TUA, corner_radius=0)
        self.__sidebar.pack(side="left", fill="y")
        self.__sidebar.pack_propagate(False)
        self.__area_utama = ctk.CTkFrame(self, fg_color=KRIM, corner_radius=0)
        self.__area_utama.pack(side="left", fill="both", expand=True)
        self._pasang_dekorasi_bunga()

        self.buat_sidebar()
        self.buat_header()
        self.__konten = ctk.CTkFrame(self.__area_utama, fg_color="transparent")
        self.__konten.pack(fill="both", expand=True, padx=(68, 68), pady=(0, 26))
        self.buka_halaman("Dasbor")

        if self.__dompet is None:
            self.after(350, self.atur_periode)

    def _pasang_dekorasi_bunga(self):
        kiri_path = self.__decor_dir / "floral_vine_left.png"
        kanan_path = self.__decor_dir / "floral_vine_right.png"
        bawah_path = self.__decor_dir / "floral_meadow.png"
        try:
            if bawah_path.exists():
                taman = Image.open(bawah_path).convert("RGBA")
                gambar_taman = ctk.CTkImage(
                    light_image=taman, dark_image=taman, size=(1080, 190)
                )
                self.__dekor_gambar.append(gambar_taman)
                label_taman = ctk.CTkLabel(
                    self.__area_utama, text="", image=gambar_taman,
                    fg_color="transparent",
                )
                label_taman.place(relx=0.5, rely=1.0, anchor="s")
            for path, sisi in ((kiri_path, "kiri"), (kanan_path, "kanan")):
                if not path.exists():
                    continue
                bunga = Image.open(path).convert("RGBA")
                gambar = ctk.CTkImage(
                    light_image=bunga,
                    dark_image=bunga,
                    size=(68, 610),
                )
                self.__dekor_gambar.append(gambar)
                label = ctk.CTkLabel(
                    self.__area_utama,
                    text="",
                    image=gambar,
                    fg_color="transparent",
                )
                if sisi == "kiri":
                    label.place(relx=0.0, rely=0.53, anchor="w")
                else:
                    label.place(relx=1.0, rely=0.53, anchor="e")

        except Exception:
            return

    def buat_sidebar(self):
        logo = ctk.CTkFrame(self.__sidebar, fg_color="transparent")
        logo.pack(fill="x", padx=18, pady=(25, 28))
        logo_gambar = self.gambar_peekaboo("happy", 54)
        if logo_gambar:
            ctk.CTkLabel(logo, text="", image=logo_gambar, fg_color="transparent").pack(side="left")
        else:
            ctk.CTkLabel(logo, text="S", width=46, height=46, corner_radius=16,
                         fg_color=PINK, text_color=UNGU_TUA,
                         font=font_ui(size=24, weight="bold")).pack(side="left")
        nama = ctk.CTkFrame(logo, fg_color="transparent")
        nama.pack(side="left", padx=8)
        ctk.CTkLabel(nama, text="SakuSurvive", text_color=PUTIH,
                     font=font_heading(size=17)).pack(anchor="w")
        ctk.CTkLabel(nama, text="Your little money buddy", text_color="#E6DDF4",
                     font=font_ui(size=10)).pack(anchor="w")

        ctk.CTkLabel(self.__sidebar, text="MENU UTAMA", text_color="#D8CDEA",
                     font=font_ui(size=10, weight="bold")).pack(
            anchor="w", padx=22, pady=(0, 8)
        )
        self.__tombol_nav = {}
        menu = [
            ("Dasbor", "🏠"),
            ("Transaksi", "🧾"),
            ("Asisten Pengeluaran", "💡"),
            ("Simulasi", "🪄"),
            ("Laporan Bulanan", "📊"),
        ]
        for nama_halaman, ikon in menu:
            tombol = ctk.CTkButton(
                self.__sidebar, text=f"{ikon}    {nama_halaman}", anchor="w",
                height=47, corner_radius=20, fg_color="transparent",
                hover_color="#8A73B7", text_color="#F7F0FC",
                font=font_ui(size=13, weight="bold"),
                command=lambda n=nama_halaman: self.buka_halaman(n),
            )
            tombol.pack(fill="x", padx=12, pady=3)
            self.__tombol_nav[nama_halaman] = tombol

        bagian_bawah = ctk.CTkFrame(
            self.__sidebar, fg_color=KRIM, corner_radius=30, height=222
        )
        bagian_bawah.pack(side="bottom", fill="x", padx=0, pady=0)
        bagian_bawah.pack_propagate(False)

        isi_sudut_bawah = ctk.CTkFrame(
            bagian_bawah, fg_color=KRIM, corner_radius=0, height=30
        )
        isi_sudut_bawah.place(
            relx=0, rely=1.0, relwidth=1.0, anchor="sw"
        )

        meadow_path = self.__decor_dir / "floral_meadow.png"
        if meadow_path.exists():
            try:
                meadow = Image.open(meadow_path).convert("RGBA")
                meadow_image = ctk.CTkImage(
                    light_image=meadow, dark_image=meadow, size=(232, 76)
                )
                self.__dekor_gambar.append(meadow_image)
                ctk.CTkLabel(
                    bagian_bawah, text="", image=meadow_image,
                    fg_color="transparent"
                ).place(relx=0.5, rely=1.0, anchor="s")
            except Exception:
                pass

        isi_footer = ctk.CTkFrame(bagian_bawah, fg_color="transparent")
        isi_footer.pack(fill="x", padx=16, pady=(12, 84))

        teman = ctk.CTkFrame(isi_footer, fg_color="#EEE5F7", corner_radius=16)
        teman.pack(fill="x", pady=(0, 12))
        mini = self.gambar_peekaboo("encouraging", 48)
        if mini:
            ctk.CTkLabel(teman, text="", image=mini, fg_color="transparent").pack(
                side="left", padx=(7, 2), pady=5
            )
        ctk.CTkLabel(
            teman, text="Peekaboo siap\nbantu kamu!", text_color=UNGU_TUA,
            font=font_ui(size=10, weight="bold"), justify="left"
        ).pack(side="left", padx=4)
        ctk.CTkLabel(
            isi_footer, text="KEUANGAN LEBIH TERARAH", text_color=UNGU_TUA,
            font=font_ui(size=9, weight="bold")
        ).pack(anchor="w")
        ctk.CTkLabel(
            isi_footer, text="Atur uang, atur hidup", text_color=ABU,
            font=font_ui(size=10)
        ).pack(anchor="w", pady=(4, 0))

    def gambar_peekaboo(self, ekspresi="happy", ukuran=96):
        kunci = (ekspresi, ukuran)
        if kunci in self.__image_cache:
            return self.__image_cache[kunci]
        path = self.__asset_dir / f"{ekspresi}.png"
        if not path.exists():
            path = self.__asset_dir / "happy.png"
        try:
            gambar = Image.open(path).convert("RGBA")
            hasil = ctk.CTkImage(light_image=gambar, dark_image=gambar, size=(ukuran, ukuran))
            self.__image_cache[kunci] = hasil
            return hasil
        except Exception:
            return None

    def _buat_peekaboo_banner(self, induk, judul, pesan, ekspresi="happy", ukuran=112):
        banner = ctk.CTkFrame(
            induk, fg_color="#F2EAF7", border_width=1,
            border_color="#E6D8EF", corner_radius=22
        )
        banner.pack(fill="x", pady=(0, 14))
        kiri = ctk.CTkFrame(banner, fg_color="transparent")
        kiri.pack(side="left", fill="both", expand=True, padx=(19, 6), pady=15)
        ctk.CTkLabel(
            kiri, text="PEEKABOO'S COZY CORNER  ✦", text_color="#9A7DB6",
            font=font_ui(size=9, weight="bold")
        ).pack(anchor="w", pady=(0, 4))
        ctk.CTkLabel(
            kiri, text=judul, text_color=UNGU_TUA,
            font=font_heading(size=18), wraplength=670, justify="left"
        ).pack(anchor="w")
        ctk.CTkLabel(
            kiri, text=pesan, text_color=ABU, font=font_ui(size=11),
            wraplength=720, justify="left"
        ).pack(anchor="w", pady=(4, 0))
        dekor = ctk.CTkFrame(banner, fg_color="transparent")
        dekor.pack(side="right", padx=(0, 16), pady=3)
        ctk.CTkLabel(dekor, text="☁  ✿  ✦", text_color="#C5B2D8",
                     font=font_ui(size=17)).pack(anchor="e")
        gambar = self.gambar_peekaboo(ekspresi, ukuran)
        if gambar:
            ctk.CTkLabel(dekor, text="", image=gambar, fg_color="transparent").pack()
        else:
            ctk.CTkLabel(dekor, text="🌱", font=font_ui(size=42)).pack()
        return banner

    def _muat_wishlist(self):
        return self.__wishlist_store.muat()

    def _jumlah_wishlist_aktif(self):
        return sum(
            1 for item in self.__wishlist
            if item.get("status") not in ("Diarsipkan", "Sudah dibeli")
        )

    def _simpan_daftar_wishlist(self, daftar):
        self.__wishlist_store.simpan(daftar)
        self.__wishlist = self.__wishlist_store.muat()
        tombol = getattr(self, "_AplikasiSakuSurvive__tombol_lihat_wishlist", None)
        if tombol is not None:
            tombol.configure(text=f"Wishlist ♡ ({self._jumlah_wishlist_aktif()})")

    def simpan_ke_wishlist(self):
        try:
            nama = self.__entry_nama_barang.get().strip() or "Barang tanpa nama"
            harga = baca_angka(self.__entry_harga.get(), "Harga")
            diskon = baca_persen(self.__entry_diskon.get(), "Diskon")
            harga_akhir = round(harga * (100 - diskon) / 100)
            item = {
                "id": uuid.uuid4().hex,
                "nama": nama,
                "kategori": self.__pilih_kategori_barang.get(),
                "prioritas": self.__prioritas_beli,
                "harga_asli": harga,
                "diskon": diskon,
                "harga_akhir": harga_akhir,
                "tanggal_disimpan": date.today().isoformat(),
                "status": "Dalam Wishlist",
            }

            nama_kunci = nama.casefold().strip()
            item_sama = next((
                data for data in reversed(self.__wishlist)
                if data.get("status") not in ("Diarsipkan", "Sudah dibeli")
                and str(data.get("nama", "")).casefold().strip() == nama_kunci
                and data.get("kategori") == item["kategori"]
                and int(data.get("harga_akhir", -1)) == harga_akhir
            ), None)
            if item_sama:
                self.__wishlist_item_terpilih = item_sama.get("id")
                pesan_simpan = f"{nama} sudah ada di Wishlist. Item tersebut dipilih untuk evaluasi pembelian."
            else:
                daftar_baru = [*self.__wishlist, item]
                self._simpan_daftar_wishlist(daftar_baru)
                self.__wishlist_item_terpilih = item["id"]
                pesan_simpan = (
                    f"{nama} disimpan ke Wishlist untuk sesi aplikasi ini. "
                    "Daftar akan kosong kembali setelah aplikasi ditutup."
                )
            messagebox.showinfo(
                "Wishlist Peekaboo",
                pesan_simpan,
                parent=self,
            )
        except SakuSurviveError as error:
            self.tampilkan_error(error)
        except (TypeError, ValueError) as error:
            self.tampilkan_error(f"Wishlist tidak dapat diperbarui: {error}")

    def lihat_wishlist(self):
        self.__wishlist = self.__wishlist_store.muat()
        items_aktif = [
            item for item in self.__wishlist
            if item.get("status") not in ("Diarsipkan", "Sudah dibeli")
        ]
        jendela_lama = getattr(self, "_AplikasiSakuSurvive__jendela_wishlist", None)
        if jendela_lama is not None:
            try:
                if jendela_lama.winfo_exists():
                    jendela_lama.destroy()
            except Exception:
                pass

        jendela = ctk.CTkToplevel(self)
        self.__jendela_wishlist = jendela
        jendela.title("Wishlist - Peekaboo")
        jendela.geometry("590x610")
        jendela.minsize(520, 440)
        jendela.configure(fg_color=KRIM)
        jendela.transient(self)

        kepala = ctk.CTkFrame(jendela, fg_color="transparent")
        kepala.pack(fill="x", padx=20, pady=(18, 8))
        kiri = ctk.CTkFrame(kepala, fg_color="transparent")
        kiri.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(
            kiri, text="Wishlist Peekaboo  ♡", text_color=UNGU_TUA,
            font=font_heading(size=21)
        ).pack(anchor="w")
        jumlah_aktif = len(items_aktif)
        ctk.CTkLabel(
            kiri,
            text=f"{jumlah_aktif} barang masih diinginkan dalam sesi ini",
            text_color=ABU, font=font_ui(size=11)
        ).pack(anchor="w", pady=(2, 0))
        mini = self.gambar_peekaboo("wallet", 70)
        if mini:
            ctk.CTkLabel(kepala, text="", image=mini, fg_color="transparent").pack(side="right")

        daftar = ctk.CTkScrollableFrame(
            jendela, fg_color="transparent", scrollbar_button_color=PINK,
            scrollbar_button_hover_color=UNGU
        )
        daftar.pack(fill="both", expand=True, padx=15, pady=(0, 15))
        if not items_aktif:
            kosong = ctk.CTkFrame(daftar, fg_color=KARTU, corner_radius=18)
            kosong.pack(fill="x", pady=12)
            gambar = self.gambar_peekaboo("encouraging", 100)
            if gambar:
                ctk.CTkLabel(kosong, text="", image=gambar, fg_color="transparent").pack(pady=(15, 0))
            ctk.CTkLabel(
                kosong, text="Wishlist masih kosong.\nSimpan barang yang ingin kamu pertimbangkan nanti!",
                text_color=UNGU_TUA, font=font_ui(size=12), justify="center"
            ).pack(padx=15, pady=(4, 18))
            return

        for item in reversed(items_aktif):
            kartu = ctk.CTkFrame(
                daftar, fg_color=KARTU, corner_radius=17,
                border_width=1, border_color=GARIS
            )
            kartu.pack(fill="x", pady=5, padx=2)
            baris_atas = ctk.CTkFrame(kartu, fg_color="transparent")
            baris_atas.pack(fill="x", padx=13, pady=(10, 3))
            ctk.CTkLabel(
                baris_atas, text=item.get("nama", "Barang"), text_color=UNGU_TUA,
                font=font_ui(size=14, weight="bold")
            ).pack(side="left", anchor="w")
            status = "Dalam Wishlist"
            ctk.CTkLabel(
                baris_atas, text=status, fg_color=ABU_MUDA,
                text_color=UNGU_TUA, corner_radius=10,
                font=font_ui(size=9, weight="bold")
            ).pack(side="right", padx=8, pady=4)
            tanggal = item.get("tanggal_disimpan", "-")
            detail = (
                f"{item.get('kategori', '-')}  ·  {item.get('prioritas', '-')}\n"
                f"Disimpan: {tanggal}  ·  Harga: {format_rupiah(item.get('harga_akhir', 0))}"
            )
            ctk.CTkLabel(
                kartu, text=detail, text_color=ABU,
                font=font_ui(size=10), justify="left"
            ).pack(anchor="w", padx=13, pady=(0, 8))
            tombol = ctk.CTkFrame(kartu, fg_color="transparent")
            tombol.pack(fill="x", padx=12, pady=(0, 10))
            buat_tombol(
                tombol, "Muat ke Cek Sebelum Beli",
                lambda data=dict(item), win=jendela: self._muat_item_wishlist(data, win),
                sekunder=True
            ).pack(side="left", padx=(0, 7))
            buat_tombol(
                tombol, "Hapus dari Wishlist",
                lambda item_id=item.get("id"), win=jendela: self._arsipkan_wishlist(item_id, win),
                lebar=150
            ).pack(side="left")

    def _muat_item_wishlist(self, item, jendela=None):
        try:
            self.__entry_nama_barang.delete(0, "end")
            self.__entry_nama_barang.insert(0, item.get("nama", ""))
            harga_asli = item.get("harga_asli", item.get("harga_akhir", 0))
            self.__entry_harga.delete(0, "end")
            self.__entry_harga.insert(0, str(int(harga_asli)))
            self.__entry_diskon.delete(0, "end")
            diskon = item.get("diskon", 0)
            if diskon:
                self.__entry_diskon.insert(0, str(diskon))
            kategori = item.get("kategori", "")
            if kategori in self.__pilih_kategori_barang.cget("values"):
                self.__pilih_kategori_barang.set(kategori)
            prioritas = item.get("prioritas", "Dapat ditunda")
            if prioritas in ("Mendesak", "Dapat ditunda", "Keinginan"):
                self._pilih_prioritas_beli(prioritas, reset=False)
            self._reset_evaluasi_beli()
            self.__wishlist_item_terpilih = item.get("id")
            if jendela is not None:
                jendela.destroy()
                self.__jendela_wishlist = None
            messagebox.showinfo(
                "Peekaboo", "Item dimuat kembali. Tekan 'Periksa Pembelian' untuk memperbarui evaluasinya.",
                parent=self
            )
        except (AttributeError, ValueError, TypeError) as error:
            self.tampilkan_error(f"Item wishlist tidak dapat dimuat ke formulir: {error}")

    def _arsipkan_wishlist(self, item_id, jendela=None):
        daftar_baru = [
            dict(item) for item in self.__wishlist
            if item.get("id") != item_id
        ]
        if len(daftar_baru) == len(self.__wishlist):
            return
        if self.__wishlist_item_terpilih == item_id:
            self.__wishlist_item_terpilih = None
        try:
            self._simpan_daftar_wishlist(daftar_baru)
            if jendela is not None:
                jendela.destroy()
                self.__jendela_wishlist = None
            self.lihat_wishlist()
        except (OSError, TypeError, ValueError) as error:
            self.tampilkan_error(f"Item tidak dapat dihapus dari Wishlist: {error}")

    def _cari_item_wishlist_terkait(self, data):
        id_pilihan = self.__wishlist_item_terpilih
        if id_pilihan and any(item.get("id") == id_pilihan for item in self.__wishlist):
            return id_pilihan

        nama = str(data.get("nama", "")).casefold().strip()
        kategori = data.get("kategori")
        harga_akhir = int(data.get("harga_akhir", 0))
        kandidat = [
            item for item in self.__wishlist
            if item.get("status") not in ("Diarsipkan", "Sudah dibeli")
            and str(item.get("nama", "")).casefold().strip() == nama
            and item.get("kategori") == kategori
        ]
        cocok_harga = [
            item for item in kandidat
            if int(item.get("harga_akhir", -1)) == harga_akhir
        ]
        pilihan = cocok_harga or (kandidat if len(kandidat) == 1 else [])
        return pilihan[-1].get("id") if pilihan else None

    def catat_pembelian_terpilih(self):
        if not self.__pembelian_terakhir:
            messagebox.showinfo("Peekaboo", "Evaluasi pembelian dulu sebelum mencatat barang.", parent=self)
            return
        try:
            dompet = self.ambil_dompet()
            data = self.__pembelian_terakhir
            tanggal = dompet.periode.tanggal_acuan(date.today())
            kategori = self.cari_kategori(data["kategori"])
            transaksi = Pengeluaran(
                data["harga_akhir"], tanggal, kategori,
                f"Pembelian: {data['nama']}"
            )
            dompet.tambah(transaksi)
            self.__penyimpanan.simpan(dompet)
            id_wishlist_dibeli = self._cari_item_wishlist_terkait(data)
            item_wishlist_dibeli = bool(id_wishlist_dibeli)
            if item_wishlist_dibeli:
                daftar_baru = [
                    dict(item) for item in self.__wishlist
                    if item.get("id") != id_wishlist_dibeli
                ]
                self._simpan_daftar_wishlist(daftar_baru)
            self.__wishlist_item_terpilih = None
            self.__pembelian_terakhir = None
            pesan = "Pembelian berhasil dicatat ke riwayat transaksi!"
            if item_wishlist_dibeli:
                pesan += " Barang tersebut sudah dihapus dari Wishlist."
            jendela_wishlist = getattr(self, "_AplikasiSakuSurvive__jendela_wishlist", None)
            if jendela_wishlist is not None:
                try:
                    if jendela_wishlist.winfo_exists():
                        jendela_wishlist.destroy()
                except Exception:
                    pass
                self.__jendela_wishlist = None
            messagebox.showinfo("Peekaboo", pesan, parent=self)
            self.refresh()
        except SakuSurviveError as error:
            self.tampilkan_error(error)

    def buat_header(self):
        header = ctk.CTkFrame(self.__area_utama, fg_color="transparent")
        header.pack(fill="x", padx=(68, 68), pady=(25, 18))
        kiri = ctk.CTkFrame(header, fg_color="transparent")
        kiri.pack(side="left", fill="x", expand=True)
        self.__judul_halaman = ctk.CTkLabel(
            kiri, text="Dasbor", text_color=UNGU_TUA,
            font=font_heading(size=27)
        )
        self.__judul_halaman.pack(anchor="w")
        self.__subjudul_halaman = ctk.CTkLabel(
            kiri, text="Cek uang masuk, uang keluar, dan batas amanmu.",
            text_color=ABU, font=font_ui(size=12)
        )
        self.__subjudul_halaman.pack(anchor="w", pady=(3, 0))
        kanan = ctk.CTkFrame(header, fg_color="transparent")
        kanan.pack(side="right")
        sekarang = date.today()
        tanggal_label = f"🌷  {sekarang.day} {NAMA_BULAN[sekarang.month - 1]} {sekarang.year}"
        self.__chip_periode = ctk.CTkLabel(
            kanan, text=tanggal_label, fg_color=ABU_MUDA, text_color=UNGU_TUA,
            corner_radius=14, height=38, font=font_ui(size=11, weight="bold")
        )
        self.__chip_periode.pack(side="left", padx=(0, 8), ipadx=12)
        self.__tombol_saldo = buat_tombol(kanan, "+ Isi Saldo", self.atur_periode, lebar=140)
        self.__tombol_saldo.pack(side="left", padx=5)
        buat_tombol(kanan, "Ekspor CSV", self.ekspor_csv, lebar=112, sekunder=True).pack(side="left", padx=5)

    def _perbarui_header(self):
        dompet = self.__dompet
        if dompet is None:
            hari_ini = date.today()
            self.__chip_periode.configure(
                text=f"🌷  {hari_ini.day} {NAMA_BULAN[hari_ini.month - 1]} {hari_ini.year}")
            self.__tombol_saldo.configure(text="+ Isi Saldo")
            return
        periode = dompet.periode
        total = (periode.selesai - periode.mulai).days + 1
        ke = min(max((date.today() - periode.mulai).days + 1, 1), total)
        mulai = f"{periode.mulai.day} {NAMA_BULAN[periode.mulai.month - 1][:3]}"
        selesai = f"{periode.selesai.day} {NAMA_BULAN[periode.selesai.month - 1][:3]}"
        self.__chip_periode.configure(text=f"🌷  {mulai} - {selesai} · hari ke-{ke} dari {total}")
        self.__tombol_saldo.configure(text="Ubah Saldo")

    def buka_halaman(self, nama):
        self.__halaman_aktif = nama
        judul = {
            "Dasbor": ("Dasbor", "Cek uang masuk, uang keluar, dan batas amanmu."),
            "Transaksi": ("Transaksi", "Catat setiap uang masuk dan keluar dengan praktis."),
            "Laporan Bulanan": ("Laporan Bulanan", "Kenali pola belanja dan lihat ke mana uangmu pergi."),
            "Simulasi": ("Simulasi Keuangan", "Coba beberapa pilihan sebelum mengubah rencana uangmu."),
            "Asisten Pengeluaran": ("Asisten Pengeluaran", "Pikirkan pembelian dengan bantuan saran sederhana."),
        }
        self.__judul_halaman.configure(text=judul[nama][0])
        self.__subjudul_halaman.configure(text=judul[nama][1])
        for item, tombol in self.__tombol_nav.items():
            tombol.configure(
                fg_color=PINK if item == nama else "transparent",
                text_color=UNGU_TUA if item == nama else "#F7F0FC",
                hover_color="#EBA0B9" if item == nama else "#8A73B7",
            )
        for widget in self.__konten.winfo_children():
            widget.destroy()

        pembuat = {
            "Dasbor": self.buat_halaman_dasbor,
            "Transaksi": self.buat_halaman_transaksi,
            "Laporan Bulanan": self.buat_halaman_laporan,
            "Simulasi": self.buat_halaman_simulasi,
            "Asisten Pengeluaran": self.buat_halaman_asisten,
        }
        pembuat[nama]()
        self._perbarui_header()

    def refresh(self):
        self.buka_halaman(self.__halaman_aktif)

    def tampilkan_error(self, error):
        messagebox.showerror("SakuSurvive", str(error), parent=self)

    def ambil_dompet(self):
        if self.__dompet is None:
            raise InputTidakValidError("Atur periode anggaran terlebih dahulu.")
        return self.__dompet

    def buat_judul_bagian(self, induk, judul, keterangan=None):
        area = ctk.CTkFrame(induk, fg_color="transparent")
        area.pack(fill="x", padx=2, pady=(0, 10))
        ctk.CTkLabel(area, text=judul, text_color=UNGU_TUA,
                     font=font_heading(size=18)).pack(anchor="w")
        if keterangan:
            ctk.CTkLabel(area, text=keterangan, text_color=ABU,
                         font=font_ui(size=11)).pack(anchor="w", pady=(3, 0))
        return area

    def buat_area_scroll(self):
        area = ctk.CTkScrollableFrame(
            self.__konten, fg_color="transparent", corner_radius=0,
            scrollbar_button_color=PINK, scrollbar_button_hover_color=UNGU,
        )
        area.pack(fill="both", expand=True)
        return area


    def buat_halaman_dasbor(self):
        area = self.buat_area_scroll()
        if self.__dompet is None:
            self._buat_peekaboo_banner(area, "Yuk mulai perjalanan keuanganmu!",
                                      "Atur saldo awal dan periode anggaran dulu. Aku akan menemanimu mengelola uang.",
                                      "waving", 112)
            kartu = ctk.CTkFrame(area, fg_color=KARTU, border_width=1,
                                 border_color=GARIS, corner_radius=20)
            kartu.pack(fill="x", pady=(0, 14))
            pasang_hover_kartu(kartu)
            ctk.CTkLabel(kartu, text="Mulai kelola keuanganmu", text_color=UNGU_TUA,
                         font=font_heading(size=20)).pack(anchor="w", padx=22, pady=(20, 5))
            ctk.CTkLabel(kartu, text="Atur saldo awal, periode anggaran, dan dana cadangan terlebih dahulu.",
                         text_color=ABU, font=font_ui(size=11)).pack(anchor="w", padx=22, pady=(0, 16))
            buat_tombol(kartu, "Atur Anggaran Sekarang", self.atur_periode, lebar=210).pack(
                anchor="w", padx=22, pady=(0, 20)
            )
            self._buat_kartu_grafik(area, data_kosong=True)
            return

        dompet = self.__dompet
        prediksi = self.__prediktor.prediksi(dompet, date.today())
        ekspresi = "happy" if prediksi.status == "Aman" else "worried"
        pesan = ("Keuanganmu masih aman. Yuk pertahankan kebiasaan baik ini!"
                 if prediksi.status == "Aman" else
                 "Kita jaga pengeluaran berikutnya agar dana cadangan tetap terlindungi.")
        self._buat_peekaboo_banner(area, "Hai, selamat datang kembali!", pesan, ekspresi, 112)

        kartu_area = ctk.CTkFrame(area, fg_color="transparent")
        kartu_area.pack(fill="x", pady=(0, 15))
        kartu_area.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="kartu")
        data_kartu = [
            ("Saldo sekarang", format_rupiah(prediksi.saldo_sekarang),
             "Sisa uang setelah transaksi", UNGU),
            ("Batas harian", format_rupiah(prediksi.batas_harian),
             "Panduan belanja harian", PINK),
            ("Sisa hari", f"{prediksi.sisa_hari} hari",
             "Sampai akhir periode anggaran", UNGU),
            ("Prediksi saldo akhir", format_rupiah(prediksi.saldo_akhir),
             f"Kondisi: {prediksi.status}", WARNA_STATUS[prediksi.status]),
        ]
        self.__kartu_dasbor = []
        for kolom, data in enumerate(data_kartu):
            kartu, nilai, ket = buat_kartu(kartu_area, *data)
            kartu.grid(row=0, column=kolom, sticky="nsew", padx=5)
            self.__kartu_dasbor.append((nilai, ket))

        self._buat_kalender_pengeluaran(area)
        self._buat_kartu_grafik(area, full_width=True)
        self._buat_kartu_kategori(area, full_width=True)

        detail = ctk.CTkFrame(area, fg_color=KARTU, border_width=1,
                              border_color=GARIS, corner_radius=20)
        detail.pack(fill="x", pady=(14, 4))
        bar = ctk.CTkFrame(detail, fg_color="transparent")
        bar.pack(fill="x", padx=17, pady=(13, 8))
        ctk.CTkLabel(bar, text="Transaksi terbaru", text_color=UNGU_TUA,
                     font=font_heading(size=16)).pack(side="left")
        ctk.CTkButton(bar, text="Lihat semua", width=95, height=28,
                      fg_color=ABU_MUDA, hover_color=PINK, text_color=UNGU_TUA,
                      font=font_ui(size=10, weight="bold"),
                      command=lambda: self.buka_halaman("Transaksi")).pack(side="right")
        transaksi_terbaru = sorted(
            dompet.daftar_transaksi, key=lambda item: item.tanggal, reverse=True
        )[:5]
        self._buat_tabel_transaksi(detail, transaksi_terbaru, tinggi=5, ringkas=True)

        catatan = ctk.CTkFrame(area, fg_color=ABU_MUDA, corner_radius=16)
        catatan.pack(fill="x", pady=(12, 8))
        ctk.CTkLabel(catatan, text=f"{prediksi.status}: {PESAN_STATUS[prediksi.status]}",
                     text_color=UNGU_TUA, font=font_ui(size=12, weight="bold"),
                     wraplength=850, justify="left").pack(anchor="w", padx=16, pady=12)

    @staticmethod
    def _format_pendek_rupiah(nilai):
        if nilai <= 0:
            return "—"
        if nilai >= 1_000_000:
            return f"{nilai / 1_000_000:.1f} jt".replace(".0", "")
        if nilai >= 1_000:
            return f"{nilai / 1_000:.0f} rb"
        return f"{nilai:,}".replace(",", ".")

    @staticmethod
    def _warna_intensitas_harian(nilai, maksimum):
        if nilai <= 0:
            return "#F8F2F5", ABU
        rasio = nilai / maksimum if maksimum else 0
        if rasio < 0.20:
            return "#F2E6F1", UNGU_TUA
        if rasio < 0.40:
            return "#E6D8EF", UNGU_TUA
        if rasio < 0.60:
            return "#D4C3E8", UNGU_TUA
        if rasio < 0.80:
            return "#B49DD8", UNGU_TUA
        return UNGU, PUTIH

    def _buat_kalender_pengeluaran(self, induk):
        dompet = self.__dompet
        periode = dompet.periode
        mulai, selesai = periode.mulai, periode.selesai
        total_hari = (selesai - mulai).days + 1

        transaksi_harian = {}
        for transaksi in dompet.daftar_transaksi:
            if isinstance(transaksi, Pengeluaran) and mulai <= transaksi.tanggal <= selesai:
                transaksi_harian[transaksi.tanggal] = (
                    transaksi_harian.get(transaksi.tanggal, 0) + transaksi.jumlah
                )

        maksimum = max(transaksi_harian.values(), default=0)
        total = sum(transaksi_harian.values())
        hari_tercatat = sum(1 for nilai in transaksi_harian.values() if nilai > 0)
        terbesar = max(transaksi_harian.values(), default=0)

        kartu = ctk.CTkFrame(
            induk, fg_color=KARTU, border_width=1,
            border_color=GARIS, corner_radius=22
        )
        kartu.pack(fill="x", pady=(0, 13))
        pasang_hover_kartu(kartu)

        kepala = ctk.CTkFrame(kartu, fg_color="transparent")
        kepala.pack(fill="x", padx=18, pady=(15, 4))
        kiri = ctk.CTkFrame(kepala, fg_color="transparent")
        kiri.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(
            kiri, text="Kalender pengeluaran  ✦", text_color=UNGU_TUA,
            font=font_heading(size=18)
        ).pack(anchor="w")
        ctk.CTkLabel(
            kiri,
            text=f"{format_tanggal(mulai)}  sampai  {format_tanggal(selesai)}",
            text_color=ABU, font=font_ui(size=11)
        ).pack(anchor="w", pady=(2, 0))

        legenda = ctk.CTkFrame(kepala, fg_color=ABU_MUDA, corner_radius=12)
        legenda.pack(side="right", padx=(8, 0), pady=2)
        ctk.CTkLabel(
            legenda, text="Makin ungu, makin besar", text_color=UNGU_TUA,
            font=font_ui(size=10, weight="bold")
        ).pack(padx=11, pady=7)

        ringkasan = ctk.CTkFrame(kartu, fg_color="transparent")
        ringkasan.pack(fill="x", padx=15, pady=(8, 9))
        info = [
            ("Total tercatat", format_rupiah(total)),
            ("Hari ada transaksi", f"{hari_tercatat} hari"),
            ("Terbesar dalam sehari", format_rupiah(terbesar)),
        ]
        for kolom, (label, nilai) in enumerate(info):
            ringkasan.grid_columnconfigure(kolom, weight=1, uniform="ringkas_harian")
            kotak_info = ctk.CTkFrame(
                ringkasan, fg_color=ABU_MUDA if kolom == 0 else "#FFF8F6",
                corner_radius=13
            )
            kotak_info.grid(row=0, column=kolom, sticky="ew", padx=3)
            ctk.CTkLabel(
                kotak_info, text=label, text_color=ABU,
                font=font_ui(size=10)
            ).pack(anchor="w", padx=11, pady=(7, 1))
            ctk.CTkLabel(
                kotak_info, text=nilai, text_color=UNGU_TUA,
                font=font_ui(size=12, weight="bold")
            ).pack(anchor="w", padx=11, pady=(0, 7))

        grid = ctk.CTkFrame(kartu, fg_color="transparent")
        grid.pack(fill="x", padx=14, pady=(0, 9))
        jumlah_kolom = 10
        for kolom in range(jumlah_kolom):
            grid.grid_columnconfigure(kolom, weight=1, uniform="hari_kalender")

        self.__tombol_kalender = {}
        self.__warna_kalender = {}
        kandidat_terpilih = self.__tanggal_kalender_terpilih
        hari_ini = date.today()
        if kandidat_terpilih is None or not (mulai <= kandidat_terpilih <= selesai):
            kandidat_terpilih = min(max(hari_ini, mulai), selesai)
        self.__tanggal_kalender_terpilih = kandidat_terpilih

        for urutan in range(total_hari):
            tanggal = mulai + timedelta(days=urutan)
            jumlah = transaksi_harian.get(tanggal, 0)
            warna, warna_teks = self._warna_intensitas_harian(jumlah, maksimum)
            terpilih = tanggal == kandidat_terpilih
            teks = f"{urutan + 1}\n{self._format_pendek_rupiah(jumlah)}"
            tombol = ctk.CTkButton(
                grid, text=teks, height=58, corner_radius=13,
                fg_color=warna, hover_color=_campur_warna(warna, PINK, 0.20),
                text_color=warna_teks,
                border_width=2 if terpilih else 1,
                border_color=PINK if terpilih else GARIS,
                font=font_ui(size=11, weight="bold"),
                command=lambda t=tanggal: self._pilih_hari_kalender(t),
            )
            baris, kolom = divmod(urutan, jumlah_kolom)
            tombol.grid(row=baris, column=kolom, sticky="nsew", padx=3, pady=3)
            self.__tombol_kalender[tanggal] = tombol
            self.__warna_kalender[tanggal] = (warna, warna_teks)

        panel_detail = ctk.CTkFrame(kartu, fg_color=ABU_MUDA, corner_radius=15)
        panel_detail.pack(fill="x", padx=17, pady=(0, 15))
        self.__label_kalender_detail = ctk.CTkLabel(
            panel_detail, text="", text_color=UNGU_TUA,
            font=font_ui(size=11, weight="bold"), justify="left",
            anchor="w", wraplength=900
        )
        self.__label_kalender_detail.pack(fill="x", padx=14, pady=10)
        self._perbarui_detail_kalender(kandidat_terpilih)

    def _pilih_hari_kalender(self, tanggal):
        sebelumnya = self.__tanggal_kalender_terpilih
        if sebelumnya in self.__tombol_kalender:
            tombol_lama = self.__tombol_kalender[sebelumnya]
            tombol_lama.configure(border_width=1, border_color=GARIS)
        self.__tanggal_kalender_terpilih = tanggal
        tombol_baru = self.__tombol_kalender.get(tanggal)
        if tombol_baru is not None:
            tombol_baru.configure(border_width=2, border_color=PINK)
        self._perbarui_detail_kalender(tanggal)

    def _perbarui_detail_kalender(self, tanggal):
        transaksi = [
            item for item in self.__dompet.daftar_transaksi
            if isinstance(item, Pengeluaran) and item.tanggal == tanggal
        ]
        total = sum(item.jumlah for item in transaksi)
        hari_ke = (tanggal - self.__dompet.periode.mulai).days + 1
        if not transaksi:
            detail = (
                f"Hari ke-{hari_ke}  •  {format_tanggal(tanggal)}  •  "
                "Belum ada pengeluaran tercatat."
            )
        else:
            kategori = []
            for item in transaksi:
                if item.kategori.nama not in kategori:
                    kategori.append(item.kategori.nama)
            detail = (
                f"Hari ke-{hari_ke}  •  {format_tanggal(tanggal)}  •  "
                f"{len(transaksi)} transaksi  •  Total {format_rupiah(total)}  •  "
                f"Kategori: {', '.join(kategori)}"
            )
        self.__label_kalender_detail.configure(text=detail)

    def _buat_kartu_grafik(self, induk, data_kosong=False, full_width=False):
        kartu = ctk.CTkFrame(induk, fg_color=KARTU, border_width=1,
                             border_color=GARIS, corner_radius=20)
        if data_kosong or full_width:
            kartu.pack(fill="x", pady=(0, 13))
        else:
            kartu.grid(row=0, column=0, sticky="nsew", padx=(0, 7), pady=2)
        pasang_hover_kartu(kartu)
        atas = ctk.CTkFrame(kartu, fg_color="transparent")
        atas.pack(fill="x", padx=17, pady=(14, 4))
        kiri = ctk.CTkFrame(atas, fg_color="transparent")
        kiri.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(kiri, text="Pengeluaran kumulatif", text_color=UNGU_TUA,
                     font=font_heading(size=18)).pack(anchor="w")
        ctk.CTkLabel(kiri, text="Lihat perkembangan total uang yang sudah kamu keluarkan.",
                     text_color=ABU, font=font_ui(size=11)).pack(anchor="w", pady=(2, 0))
        self.__pilih_rentang = PilihanKartu(
            atas, ["7 hari", "14 hari", "30 hari"],
            command=self.ganti_rentang_grafik, tinggi=39, ukuran_font=11,
        )
        self.__pilih_rentang.pack(side="right", padx=(8, 0))
        self.__pilih_rentang.set(self.__rentang_grafik)
        self.__label_info_grafik = ctk.CTkLabel(
            kartu, text="👆  Geser kursor ke titik grafik untuk melihat detail.",
            text_color=UNGU_TUA, fg_color=ABU_MUDA, corner_radius=11,
            font=font_ui(size=10, weight="bold"), height=30,
        )
        self.__label_info_grafik.pack(anchor="w", padx=18, pady=(6, 0), ipadx=12)
        area_grafik = ctk.CTkFrame(kartu, fg_color="transparent", height=245)
        area_grafik.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        area_grafik.pack_propagate(False)
        if data_kosong or self.__dompet is None:
            ctk.CTkLabel(area_grafik, text="Grafik akan muncul setelah transaksi dicatat.",
                         text_color=ABU, font=font_ui(size=11)).pack(expand=True)
        else:
            self._gambar_grafik_kumulatif(area_grafik)
        pasang_hover_kartu(kartu)

    def ganti_rentang_grafik(self, nilai):
        self.__rentang_grafik = nilai
        self.refresh()

    def _gambar_grafik_kumulatif(self, induk):
        dompet = self.__dompet
        periode = dompet.periode
        akhir = min(max(date.today(), periode.mulai), periode.selesai)
        jumlah_hari = int(self.__rentang_grafik.split()[0])
        awal = max(periode.mulai, akhir - timedelta(days=jumlah_hari - 1))
        data = self.__laporan.data_kumulatif(dompet, awal, akhir)
        tanggal = [item[0] for item in data]
        kumulatif = [item[2] for item in data]
        if data:
            self.__label_info_grafik.configure(
                text=(f"Akumulasi sampai {tanggal[-1].strftime('%d %b')}: "
                      f"{format_rupiah(kumulatif[-1])}  •  Geser kursor ke titik untuk detail.")
            )

        figur = Figure(figsize=(7.2, 2.55), dpi=100, facecolor=KARTU)
        sumbu = figur.add_subplot(111)
        sumbu.set_facecolor(KARTU)
        posisi = list(range(len(tanggal)))
        sumbu.plot(posisi, kumulatif, color=UNGU, linewidth=3.2,
                   solid_capstyle="round", marker="o", markersize=5.5,
                   markerfacecolor=PINK, markeredgecolor=UNGU,
                   markeredgewidth=1.1, zorder=3)
        sumbu.fill_between(posisi, kumulatif, 0, color=PINK, alpha=0.22)
        sumbu.set_ylim(bottom=0)
        sumbu.grid(axis="y", color=GARIS, linewidth=0.8)
        sumbu.set_axisbelow(True)
        for sisi in ("top", "right", "left"):
            sumbu.spines[sisi].set_visible(False)
        sumbu.spines["bottom"].set_color(GARIS)
        sumbu.tick_params(axis="y", length=0, labelsize=8, colors=ABU)
        sumbu.tick_params(axis="x", length=0, labelsize=8, colors=ABU)
        sumbu.yaxis.set_major_formatter(FuncFormatter(self._format_sumbu_rupiah))
        if len(tanggal) > 10:
            langkah = max(1, len(tanggal) // 7)
            tanda = list(range(0, len(tanggal), langkah))
            if tanda[-1] != len(tanggal) - 1:
                tanda.append(len(tanggal) - 1)
        else:
            tanda = posisi
        sumbu.set_xticks(tanda)
        sumbu.set_xticklabels([tanggal[i].strftime("%d %b") for i in tanda])
        figur.subplots_adjust(left=0.10, right=0.98, top=0.94, bottom=0.18)

        penanda = sumbu.annotate(
            "", xy=(0, 0), xytext=(12, 13), textcoords="offset points",
            bbox={"boxstyle": "round,pad=0.4", "fc": INPUT_KRIM, "ec": GARIS},
            fontsize=8, color=UNGU_TUA,
        )
        penanda.set_visible(False)
        garis_kursor = sumbu.axvline(0, color=PINK, linewidth=1.1, linestyle="--", alpha=0.9)
        garis_kursor.set_visible(False)
        titik_aktif = sumbu.scatter([], [], s=78, color=PINK, edgecolor=UNGU,
                                    linewidth=1.4, zorder=5)
        canvas = FigureCanvasTkAgg(figur, master=induk)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)

        def saat_diarahkan(event):
            if event.inaxes != sumbu or event.xdata is None or not tanggal:
                if penanda.get_visible():
                    penanda.set_visible(False)
                    garis_kursor.set_visible(False)
                    titik_aktif.set_visible(False)
                    canvas.draw_idle()
                return
            index = round(event.xdata)
            if 0 <= index < len(tanggal):
                penanda.xy = (index, kumulatif[index])
                garis_kursor.set_xdata([index, index])
                garis_kursor.set_visible(True)
                titik_aktif.set_offsets([[index, kumulatif[index]]])
                titik_aktif.set_visible(True)
                penanda.set_text(
                    f"{tanggal[index].strftime('%d %b')}\n"
                    f"Hari ini: {format_rupiah(data[index][1])}\n"
                    f"Total: {format_rupiah(kumulatif[index])}"
                )
                penanda.set_visible(True)
                self.__label_info_grafik.configure(
                    text=(f"{tanggal[index].strftime('%d %b')}: "
                          f"{format_rupiah(data[index][1])} hari ini  •  "
                          f"Kumulatif {format_rupiah(kumulatif[index])}")
                )
                canvas.draw_idle()

        canvas.mpl_connect("motion_notify_event", saat_diarahkan)

    @staticmethod
    def _format_sumbu_rupiah(nilai, _posisi):
        nilai = int(nilai)
        if abs(nilai) >= 1_000_000:
            return f"Rp{nilai / 1_000_000:g} jt"
        if abs(nilai) >= 1_000:
            return f"Rp{nilai / 1_000:g} rb"
        return f"Rp{nilai}"

    def _buat_kartu_kategori(self, induk, full_width=False):
        kartu = ctk.CTkFrame(induk, fg_color=KARTU, border_width=1,
                             border_color=GARIS, corner_radius=20)
        if full_width:
            kartu.pack(fill="x", pady=(0, 13))
        else:
            kartu.grid(row=0, column=1, sticky="nsew", padx=(7, 0), pady=2)
        pasang_hover_kartu(kartu)
        ctk.CTkLabel(kartu, text="Pengeluaran per kategori", text_color=UNGU_TUA,
                     font=font_heading(size=16)).pack(anchor="w", padx=17, pady=(16, 4))
        ctk.CTkLabel(kartu, text="Ringkasan selama periode anggaran.",
                     text_color=ABU, font=font_ui(size=11)).pack(anchor="w", padx=17, pady=(0, 9))
        daftar = self.__analisis.total_per_kategori(self.__dompet)
        total = sum(daftar.values())
        if not daftar:
            ctk.CTkLabel(kartu, text="Belum ada pengeluaran.", text_color=ABU, font=font_ui(size=11)).pack(pady=30)
            return
        for nama, nilai in list(daftar.items())[:6]:
            baris = ctk.CTkFrame(kartu, fg_color="transparent")
            baris.pack(fill="x", padx=17, pady=(5, 1))
            ctk.CTkLabel(baris, text=nama, text_color=ABU,
                         font=font_ui(size=11)).pack(side="left")
            ctk.CTkLabel(baris, text=f"{nilai / total * 100:.0f}%",
                         text_color=UNGU_TUA, font=font_ui(size=11, weight="bold")).pack(side="right")
            batang = ctk.CTkProgressBar(kartu, height=8, progress_color=PINK,
                                        fg_color=ABU_MUDA, corner_radius=6)
            batang.pack(fill="x", padx=17, pady=(0, 5))
            batang.set(nilai / total if total else 0)
        pasang_hover_kartu(kartu)
        ctk.CTkLabel(kartu, text=f"Total: {format_rupiah(total)}", text_color=UNGU_TUA,
                     font=font_ui(size=11, weight="bold")).pack(anchor="w", padx=17, pady=(8, 14))

    def _buat_tabel_transaksi(self, induk, transaksi, tinggi=10, ringkas=False, dengan_hapus=False):
        wadah = ctk.CTkFrame(induk, fg_color="transparent")
        wadah.pack(fill="x", expand=False, padx=14, pady=(0, 14))
        tabel = TabelTransaksiSaku(wadah, transaksi, tinggi=tinggi, ringkas=ringkas)
        tabel.pack(fill="x", expand=False)
        return tabel

    def buat_halaman_transaksi(self):
        try:
            dompet_tersimpan = self.__penyimpanan.muat()
            if dompet_tersimpan is not None:
                self.__dompet = dompet_tersimpan
        except SakuSurviveError as error:
            self.tampilkan_error(error)
        area = ctk.CTkFrame(self.__konten, fg_color="transparent")
        area.pack(fill="both", expand=True)
        self._buat_peekaboo_banner(
            area, "Yuk catat uang masuk dan keluar!",
            "Catatan kecil hari ini membantu Peekaboo memahami kebiasaan keuanganmu.",
            "waving", 82
        )

        kolom = ctk.CTkFrame(area, fg_color="transparent")
        kolom.pack(fill="both", expand=True)
        kolom.grid_columnconfigure(0, weight=2, minsize=330)
        kolom.grid_columnconfigure(1, weight=5, minsize=480)
        kolom.grid_rowconfigure(0, weight=1)

        form = ctk.CTkFrame(
            kolom, fg_color=KARTU, border_width=1,
            border_color=GARIS, corner_radius=20
        )
        form.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        form.grid_rowconfigure(0, weight=1)
        form.grid_columnconfigure(0, weight=1)
        pasang_hover_kartu(form)

        isi = ctk.CTkFrame(form, fg_color="transparent")
        isi.pack(fill="both", expand=True, padx=16, pady=14)
        ctk.CTkLabel(
            isi, text="Catat transaksi", text_color=UNGU_TUA,
            font=font_heading(size=19)
        ).pack(anchor="w")
        ctk.CTkLabel(
            isi, text="Isi detailnya, lalu simpan transaksi.",
            text_color=ABU, font=font_ui(size=11)
        ).pack(anchor="w", pady=(2, 0))

        bidang = ctk.CTkScrollableFrame(
            isi, fg_color="transparent", corner_radius=12,
            scrollbar_button_color=PINK,
            scrollbar_button_hover_color=UNGU,
        )
        bidang.pack(fill="both", expand=True, pady=(8, 8))

        self.__pilih_jenis = PilihanKartu(
            bidang, ["Pengeluaran", "Pemasukan"], command=self.ganti_jenis,
            tinggi=40, ukuran_font=11,
        )
        self.__pilih_jenis.set("Pengeluaran")
        self.__pilih_jenis.pack(fill="x", pady=(3, 2))
        self.__entry_jumlah = buat_isian(bidang, "Jumlah (Rp)", "Contoh: 25.000")
        self.__entry_tanggal = buat_isian(
            bidang, "Tanggal (TTTT-BB-HH)", isi=date.today().isoformat()
        )
        ctk.CTkLabel(
            bidang, text="Kategori", text_color=ABU,
            font=font_ui(size=12, weight="bold")
        ).pack(anchor="w", pady=(11, 5))
        self.__pilih_kategori = ctk.CTkOptionMenu(
            bidang, values=[k.nama for k in DAFTAR_KATEGORI], height=44,
            font=font_ui(size=12), fg_color="#F7EAF0",
            button_color=PINK, button_hover_color="#E995B3",
            text_color=UNGU_TUA, dropdown_fg_color=KARTU,
            dropdown_hover_color=ABU_MUDA,
            dropdown_text_color=UNGU_TUA,
            dropdown_font=font_ui(size=12),
        )
        self.__pilih_kategori.pack(fill="x")
        self.__entry_catatan = buat_isian(
            bidang, "Keterangan transaksi",
            "Contoh: makan siang di kantin (opsional)"
        )

        footer = ctk.CTkFrame(isi, fg_color="transparent")
        footer.pack(fill="x", side="bottom")
        self.__tombol_simpan_transaksi = buat_tombol(
            footer, "Simpan Transaksi  ✓", self.simpan_transaksi
        )
        self.__tombol_simpan_transaksi.pack(fill="x", pady=(2, 4))
        ctk.CTkLabel(
            footer, text="Riwayat akan diperbarui setelah tombol ini ditekan.",
            text_color=ABU, font=font_ui(size=10), wraplength=310,
            justify="center",
        ).pack(fill="x")
        self.ganti_jenis("Pengeluaran")

        daftar = ctk.CTkFrame(
            kolom, fg_color=KARTU, border_width=1,
            border_color=GARIS, corner_radius=20
        )
        daftar.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        daftar.grid_rowconfigure(1, weight=1)
        daftar.grid_columnconfigure(0, weight=1)
        atas = ctk.CTkFrame(daftar, fg_color="transparent")
        atas.pack(fill="x", padx=16, pady=(15, 8))
        jumlah_riwayat = len(self.__dompet.daftar_transaksi)
        self.__label_jumlah_riwayat = ctk.CTkLabel(
            atas, text=f"Riwayat transaksi ({jumlah_riwayat})",
            text_color=UNGU_TUA, font=font_heading(size=18)
        )
        self.__label_jumlah_riwayat.pack(side="left")
        ctk.CTkLabel(
            atas, text="Klik baris untuk memilih transaksi", text_color=ABU,
            font=font_ui(size=10)
        ).pack(side="left", padx=12)
        buat_tombol(
            atas, "Hapus transaksi terpilih", self.hapus_transaksi,
            lebar=175, sekunder=True
        ).pack(side="right")
        self.__tabel = self._buat_tabel_transaksi(
            daftar, self.__dompet.daftar_transaksi, tinggi=6, ringkas=False
        )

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

    def simpan_transaksi(self):
        try:
            dompet_lama = self.ambil_dompet()
            jenis = self.__pilih_jenis.get().strip().lower()
            kategori = self.cari_kategori(self.__pilih_kategori.get())
            transaksi = buat_transaksi(
                jenis,
                baca_angka(self.__entry_jumlah.get(), "Jumlah"),
                baca_tanggal(self.__entry_tanggal.get()),
                kategori,
                self.__entry_catatan.get(),
            )

            dompet_baru = Dompet(dompet_lama.periode)
            for transaksi_lama in dompet_lama.daftar_transaksi:
                dompet_baru.tambah(transaksi_lama)
            dompet_baru.tambah(transaksi)
            jumlah_diharapkan = len(dompet_baru.daftar_transaksi)

            self.__penyimpanan.simpan(dompet_baru)
            dompet_terverifikasi = self.__penyimpanan.muat()
            if (dompet_terverifikasi is None or
                    len(dompet_terverifikasi.daftar_transaksi) != jumlah_diharapkan):
                raise SakuSurviveError(
                    "Transaksi belum dapat diverifikasi di file penyimpanan. "
                    "Silakan coba simpan kembali."
                )

            self.__dompet = dompet_terverifikasi
            self.refresh()
            messagebox.showinfo(
                "SakuSurvive",
                f"Transaksi berhasil disimpan dan muncul di riwayat.\n"
                f"{format_tanggal(transaksi.tanggal)} • "
                f"{format_rupiah(transaksi.jumlah)} • {transaksi.kategori.nama}",
                parent=self,
            )
        except SakuSurviveError as error:
            self.tampilkan_error(error)

    def hapus_transaksi(self):
        try:
            dompet = self.ambil_dompet()
            pilihan = self.__tabel.selection()
            if not pilihan:
                raise InputTidakValidError("Pilih transaksi yang ingin dihapus.")
            if messagebox.askyesno("SakuSurvive", "Hapus transaksi yang dipilih?", parent=self):
                dompet.hapus(int(pilihan[0]))
                self.__penyimpanan.simpan(dompet)
                self.refresh()
        except SakuSurviveError as error:
            self.tampilkan_error(error)

    def buat_halaman_laporan(self):
        area = self.buat_area_scroll()
        if self.__dompet is None:
            self._pesan_belum_ada_anggaran(area)
            return
        bulan_tersedia = self._daftar_bulan_laporan()
        if not bulan_tersedia:
            self._pesan_belum_ada_anggaran(area)
            return
        if self.__bulan_laporan not in bulan_tersedia:
            self.__bulan_laporan = bulan_tersedia[-1]

        ringkasan = self.__laporan.ringkasan_bulanan(
            self.__dompet, self.__bulan_laporan.year, self.__bulan_laporan.month
        )
        ekspresi_laporan = "celebrating" if ringkasan.selisih >= 0 else "curious"
        pesan_laporan = (
            "Pemasukan bulan ini masih lebih besar dari pengeluaran. Pertahankan, ya!"
            if ringkasan.selisih >= 0 else
            "Yuk lihat kategori yang paling banyak menggunakan uangmu bulan ini."
        )
        self._buat_peekaboo_banner(area, "Mari lihat cerita keuangan bulan ini!",
                                  pesan_laporan, ekspresi_laporan, 96)

        toolbar = ctk.CTkFrame(area, fg_color=KARTU, border_width=1,
                               border_color=GARIS, corner_radius=16)
        toolbar.pack(fill="x", pady=(0, 13))
        ctk.CTkLabel(toolbar, text="Pilih bulan laporan", text_color=ABU,
                     font=font_ui(size=11, weight="bold")).pack(side="left", padx=(16, 8), pady=12)
        self.__pilih_bulan = ctk.CTkOptionMenu(
            toolbar, values=[self._label_bulan(b) for b in bulan_tersedia],
            command=self.ganti_bulan_laporan, height=40, width=180, font=font_ui(size=12),
            fg_color="#F7EAF0", button_color=PINK, button_hover_color="#E995B3",
            text_color=UNGU_TUA,
            dropdown_fg_color=KARTU, dropdown_hover_color=ABU_MUDA,
            dropdown_text_color=UNGU_TUA, dropdown_font=font_ui(size=12),
        )
        self.__pilih_bulan.pack(side="left", pady=8)
        self.__pilih_bulan.set(self._label_bulan(self.__bulan_laporan))
        ctk.CTkLabel(toolbar, text="Data berdasarkan transaksi yang tersimpan pada periode anggaran.",
                     text_color=ABU, font=font_ui(size=11)).pack(side="left", padx=14)

        kartu_area = ctk.CTkFrame(area, fg_color="transparent")
        kartu_area.pack(fill="x", pady=(0, 14))
        kartu_area.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="laporan")
        data_kartu = [
            ("Total pengeluaran", format_rupiah(ringkasan.total_pengeluaran),
             f"{ringkasan.jumlah_transaksi} transaksi", PINK),
            ("Total pemasukan", format_rupiah(ringkasan.total_pemasukan),
             "Uang yang masuk pada bulan ini", UNGU),
            ("Rata-rata per hari", format_rupiah(ringkasan.rata_rata_harian),
             f"Berdasarkan {ringkasan.jumlah_hari_dihitung} hari", UNGU),
            ("Selisih pemasukan", format_rupiah(ringkasan.selisih),
             "Pemasukan dikurangi pengeluaran", WARNA_STATUS["Aman"] if ringkasan.selisih >= 0 else WARNA_STATUS["Kritis"]),
        ]
        for kolom, data in enumerate(data_kartu):
            kartu, _, _ = buat_kartu(kartu_area, *data)
            kartu.grid(row=0, column=kolom, sticky="nsew", padx=5)

        bagian_dua = ctk.CTkFrame(area, fg_color="transparent")
        bagian_dua.pack(fill="x", pady=(0, 14))
        bagian_dua.grid_columnconfigure((0, 1), weight=1, uniform="detail")
        self._kartu_pengeluaran_ekstrem(bagian_dua, "Pengeluaran terbesar",
                                        ringkasan.pengeluaran_terbesar, PINK, 0)
        self._kartu_pengeluaran_ekstrem(bagian_dua, "Pengeluaran terkecil",
                                        ringkasan.pengeluaran_terkecil, UNGU, 1)

        kategori = ctk.CTkFrame(area, fg_color=KARTU, border_width=1,
                                border_color=GARIS, corner_radius=20)
        kategori.pack(fill="x", pady=(0, 14))
        pasang_hover_kartu(kategori)
        ctk.CTkLabel(kategori, text="Pengeluaran berdasarkan kategori", text_color=UNGU_TUA,
                     font=font_heading(size=16)).pack(anchor="w", padx=18, pady=(15, 3))
        ctk.CTkLabel(kategori, text="Lihat kategori mana yang paling banyak menggunakan uangmu.",
                     text_color=ABU, font=font_ui(size=11)).pack(anchor="w", padx=18, pady=(0, 7))
        if ringkasan.total_per_kategori:
            total = ringkasan.total_pengeluaran
            for nama, nilai in ringkasan.total_per_kategori.items():
                baris = ctk.CTkFrame(kategori, fg_color="transparent")
                baris.pack(fill="x", padx=18, pady=(5, 1))
                persen = (nilai / total * 100) if total else 0
                ctk.CTkLabel(baris, text=nama, text_color=ABU).pack(side="left")
                ctk.CTkLabel(baris, text=f"{format_rupiah(nilai)}  •  {persen:.1f}%",
                             text_color=UNGU_TUA, font=font_ui(size=11, weight="bold")).pack(side="right")
                batang = ctk.CTkProgressBar(kategori, height=9, progress_color=PINK,
                                            fg_color=ABU_MUDA)
                batang.pack(fill="x", padx=18, pady=(0, 6))
                batang.set(persen / 100)
        else:
            ctk.CTkLabel(kategori, text="Belum ada pengeluaran pada bulan ini.",
                         text_color=ABU, font=font_ui(size=11)).pack(anchor="w", padx=18, pady=15)
        ctk.CTkFrame(kategori, fg_color="transparent", height=8).pack()
        pasang_hover_kartu(kategori)

        riwayat = ctk.CTkFrame(area, fg_color=KARTU, border_width=1,
                               border_color=GARIS, corner_radius=20)
        riwayat.pack(fill="both", expand=True)
        pasang_hover_kartu(riwayat)
        ctk.CTkLabel(riwayat, text="Catatan transaksi bulan ini", text_color=UNGU_TUA,
                     font=font_heading(size=16)).pack(anchor="w", padx=17, pady=(15, 8))
        transaksi_bulan = [
            t for t in self.__dompet.daftar_transaksi
            if t.tanggal.year == self.__bulan_laporan.year and t.tanggal.month == self.__bulan_laporan.month
        ]
        if transaksi_bulan:
            self._buat_tabel_transaksi(riwayat, transaksi_bulan, tinggi=min(10, len(transaksi_bulan)))
        else:
            ctk.CTkLabel(riwayat, text="Belum ada catatan transaksi untuk bulan ini.",
                         text_color=ABU, font=font_ui(size=11)).pack(anchor="w", padx=18, pady=(0, 18))
        pasang_hover_kartu(riwayat)

    def _daftar_bulan_laporan(self):
        if self.__dompet is None:
            return []
        awal = self.__dompet.periode.mulai.replace(day=1)
        akhir = self.__dompet.periode.selesai.replace(day=1)
        hasil = []
        tahun, bulan = awal.year, awal.month
        while (tahun, bulan) <= (akhir.year, akhir.month):
            hasil.append(date(tahun, bulan, 1))
            if bulan == 12:
                tahun, bulan = tahun + 1, 1
            else:
                bulan += 1
        return hasil

    @staticmethod
    def _label_bulan(tanggal):
        return f"{NAMA_BULAN[tanggal.month - 1]} {tanggal.year}"

    def ganti_bulan_laporan(self, label):
        for tanggal in self._daftar_bulan_laporan():
            if self._label_bulan(tanggal) == label:
                self.__bulan_laporan = tanggal
                self.refresh()
                return

    def _kartu_pengeluaran_ekstrem(self, induk, judul, transaksi, warna, kolom):
        kartu = ctk.CTkFrame(induk, fg_color=KARTU, border_width=1,
                             border_color=GARIS, corner_radius=20)
        kartu.grid(row=0, column=kolom, sticky="nsew", padx=5)
        pasang_hover_kartu(kartu)
        ctk.CTkLabel(kartu, text=judul, text_color=ABU,
                     font=font_ui(size=12, weight="bold")).pack(anchor="w", padx=17, pady=(14, 4))
        if transaksi is None:
            ctk.CTkLabel(kartu, text="Belum ada data", text_color=UNGU_TUA,
                         font=font_ui(size=19, weight="bold")).pack(anchor="w", padx=17, pady=(3, 16))
            return
        ctk.CTkLabel(kartu, text=format_rupiah(transaksi.jumlah), text_color=warna,
                     font=font_ui(size=22, weight="bold")).pack(anchor="w", padx=17, pady=(2, 1))
        keterangan = f"{transaksi.kategori.nama} • {format_tanggal(transaksi.tanggal)}"
        if transaksi.catatan:
            keterangan += f"\n{transaksi.catatan}"
        ctk.CTkLabel(kartu, text=keterangan, text_color=ABU,
                     font=font_ui(size=11), justify="left").pack(anchor="w", padx=17, pady=(0, 14))


    def buat_halaman_simulasi(self):
        area = self.buat_area_scroll()
        if self.__dompet is None:
            self._pesan_belum_ada_anggaran(area)
            return
        self._buat_peekaboo_banner(
            area, "Coba beberapa kemungkinan bersama Peekaboo!",
            "Tenang, simulasi tidak mengubah transaksi asli. Kita hanya mencoba rencana yang berbeda.",
            "curious", 100
        )
        kolom = ctk.CTkFrame(area, fg_color="transparent")
        kolom.pack(fill="x")
        kolom.grid_columnconfigure((0, 1), weight=1, uniform="simulasi")
        form = ctk.CTkFrame(kolom, fg_color=KARTU, border_width=1,
                            border_color=GARIS, corner_radius=20)
        form.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        pasang_hover_kartu(form)
        isi = ctk.CTkFrame(form, fg_color="transparent")
        isi.pack(fill="both", expand=True, padx=20, pady=20)
        ctk.CTkLabel(isi, text="Coba skenario keuangan", text_color=UNGU_TUA,
                     font=font_heading(size=18)).pack(anchor="w")
        ctk.CTkLabel(isi, text="Data aslimu tidak berubah ketika simulasi dijalankan.",
                     text_color=ABU, font=font_ui(size=11)).pack(anchor="w", pady=(3, 5))
        ctk.CTkLabel(isi, text="Atur skenario sendiri", text_color=ABU,
                     font=font_ui(size=12, weight="bold")).pack(anchor="w", pady=(12, 4))
        self.__entry_beli = buat_isian(isi, "Rencana pembelian (Rp)", "Contoh: 300.000")
        self.__entry_hemat = buat_isian(isi, "Kurangi pengeluaran harian (%)", "Contoh: 20")
        self.__entry_masuk = buat_isian(isi, "Pemasukan tambahan (Rp)", "Contoh: 100.000")
        buat_tombol(isi, "Jalankan Simulasi", self.jalankan_simulasi).pack(fill="x", pady=(20, 4))

        hasil = ctk.CTkFrame(kolom, fg_color=KARTU, border_width=1,
                             border_color=GARIS, corner_radius=20)
        hasil.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        pasang_hover_kartu(hasil)
        ctk.CTkLabel(hasil, text="Perbandingan hasil", text_color=UNGU_TUA,
                     font=font_heading(size=18)).pack(anchor="w", padx=20, pady=(20, 6))
        tabel = ctk.CTkFrame(hasil, fg_color="transparent")
        tabel.pack(fill="x", padx=18, pady=10)
        tabel.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(tabel, text="Sebelum", text_color=ABU, width=130, anchor="e",
                    font=font_ui(size=10, weight="bold")).grid(row=0, column=1)
        ctk.CTkLabel(tabel, text="Sesudah", text_color=ABU, width=130, anchor="e",
                    font=font_ui(size=10, weight="bold")).grid(row=0, column=2)
        self.__hasil_simulasi = []
        nama_baris = ["Saldo sekarang", "Rata-rata pengeluaran harian",
                      "Prediksi saldo akhir", "Batas aman per hari", "Status"]
        for i, nama in enumerate(nama_baris):
            ctk.CTkLabel(tabel, text=nama, text_color=ABU, anchor="w").grid(
                row=i + 1, column=0, sticky="w", pady=9
            )
            sebelum = ctk.CTkLabel(tabel, text="-", width=130, anchor="e",
                                   font=font_ui(size=10, weight="bold"))
            sesudah = ctk.CTkLabel(tabel, text="-", width=130, anchor="e",
                                   font=font_ui(size=10, weight="bold"))
            sebelum.grid(row=i + 1, column=1)
            sesudah.grid(row=i + 1, column=2)
            self.__hasil_simulasi.append((sebelum, sesudah))
        reaksi = ctk.CTkFrame(hasil, fg_color=ABU_MUDA, corner_radius=15)
        reaksi.pack(fill="x", padx=16, pady=(8, 15))
        mini = self.gambar_peekaboo("curious", 62)
        if mini:
            ctk.CTkLabel(reaksi, text="", image=mini, fg_color="transparent").pack(side="left", padx=7, pady=4)
        self.__label_peekaboo_simulasi = ctk.CTkLabel(
            reaksi, text="Peekaboo akan membantu membaca hasil skenariomu.",
            text_color=UNGU_TUA, font=font_ui(size=10), wraplength=310, justify="left"
        )
        self.__label_peekaboo_simulasi.pack(side="left", fill="x", expand=True, padx=5, pady=10)

    def jalankan_simulasi(self):
        try:
            sebelum, sesudah = self.__simulasi.simulasikan(
                self.ambil_dompet(), date.today(),
                beli=baca_angka(self.__entry_beli.get(), "Rencana pembelian", True),
                hemat_persen=baca_persen(self.__entry_hemat.get(), "Persentase hemat"),
                pemasukan=baca_angka(self.__entry_masuk.get(), "Pemasukan tambahan", True),
            )
        except SakuSurviveError as error:
            self.tampilkan_error(error)
            return
        for kolom, hasil in enumerate((sebelum, sesudah)):
            nilai = [
                format_rupiah(hasil.saldo_sekarang), format_rupiah(hasil.rata_harian),
                format_rupiah(hasil.saldo_akhir), format_rupiah(hasil.batas_harian), hasil.status,
            ]
            for baris, teks in enumerate(nilai):
                self.__hasil_simulasi[baris][kolom].configure(text=teks, text_color="black")
            self.__hasil_simulasi[4][kolom].configure(text_color=WARNA_STATUS[hasil.status])
        if sesudah.status == "Aman":
            pesan = "Skenario ini terlihat lebih nyaman. Tetap sisakan ruang untuk kebutuhan tak terduga, ya!"
        elif sesudah.status == "Waspada":
            pesan = "Skenario ini masih perlu dijaga. Coba kurangi rencana pembelian atau tambah pemasukan."
        else:
            pesan = "Skenario ini berisiko membuat saldo tidak cukup. Yuk coba pilihan yang lebih ringan."
        self.__label_peekaboo_simulasi.configure(text=pesan)

    def buat_halaman_asisten(self):
        area = self.buat_area_scroll()
        if self.__dompet is None:
            self._pesan_belum_ada_anggaran(area)
            return

        self._buat_peekaboo_banner(
            area, "Halo! Mau membuat keputusan uang yang lebih bijak?",
            "Pilih bantuan yang kamu perlukan. Aku akan bantu memeriksa angka dan memberi saran yang mudah dipahami.",
            "encouraging", 108
        )

        utama = ctk.CTkFrame(area, fg_color=KARTU, border_width=1,
                             border_color=GARIS, corner_radius=24)
        utama.pack(fill="x", pady=(0, 14))
        pasang_hover_kartu(utama)
        kepala = ctk.CTkFrame(utama, fg_color="transparent")
        kepala.pack(fill="x", padx=20, pady=(17, 5))
        ctk.CTkLabel(kepala, text="01  ·  Cek Sebelum Beli", text_color=UNGU_TUA,
                     font=font_heading(size=20)).pack(side="left")
        self.__tombol_lihat_wishlist = buat_tombol(
            kepala, f"Wishlist ♡ ({self._jumlah_wishlist_aktif()})", self.lihat_wishlist,
            lebar=150, sekunder=True
        )
        self.__tombol_lihat_wishlist.pack(side="right")
        ctk.CTkLabel(utama, text="Periksa apakah satu barang layak dibeli berdasarkan dana bebas, dana cadangan, dan prioritas kebutuhanmu.",
                     text_color=ABU, font=font_ui(size=11), wraplength=900,
                     justify="left").pack(anchor="w", padx=20, pady=(0, 12))

        badan = ctk.CTkFrame(utama, fg_color="transparent")
        badan.pack(fill="x", padx=16, pady=(0, 17))
        badan.grid_columnconfigure(0, weight=5, uniform="beli")
        badan.grid_columnconfigure(1, weight=4, uniform="beli")

        form = ctk.CTkFrame(badan, fg_color="#FBF7FC", corner_radius=19)
        form.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        form_isi = ctk.CTkFrame(form, fg_color="transparent")
        form_isi.pack(fill="both", expand=True, padx=16, pady=15)
        ctk.CTkLabel(form_isi, text="Ceritakan barang yang ingin dibeli",
                     text_color=UNGU_TUA, font=font_ui(size=14, weight="bold")).pack(anchor="w")
        self.__entry_nama_barang = buat_isian(form_isi, "Nama barang", "Contoh: Sepatu kuliah")
        self.__entry_nama_barang.bind("<KeyRelease>", self._reset_evaluasi_beli, add="+")
        ctk.CTkLabel(form_isi, text="Kategori", text_color=ABU,
                     font=font_ui(size=12, weight="bold")).pack(anchor="w", pady=(11, 5))
        kategori_bebas = [k.nama for k in DAFTAR_KATEGORI if not k.wajib]
        self.__pilih_kategori_barang = ctk.CTkOptionMenu(
            form_isi, values=kategori_bebas, height=40, fg_color=ABU_MUDA,
            button_color=UNGU, button_hover_color=UNGU_TUA, text_color=UNGU_TUA,
            dropdown_fg_color=KARTU, font=font_ui(size=11),
            command=lambda _nilai: self._reset_evaluasi_beli(),
        )
        self.__pilih_kategori_barang.pack(fill="x")
        self.__pilih_kategori_barang.set("Belanja" if "Belanja" in kategori_bebas else kategori_bebas[0])
        ctk.CTkLabel(form_isi, text="Seberapa penting pembelian ini?", text_color=ABU,
                     font=font_ui(size=13, weight="bold")).pack(anchor="w", pady=(13, 6))

        baris_prioritas = ctk.CTkFrame(form_isi, fg_color="transparent")
        baris_prioritas.pack(fill="x")
        baris_prioritas.grid_columnconfigure((0, 1, 2), weight=1, uniform="prioritas")
        self.__tombol_prioritas_beli = {}
        for kolom, (nilai, label) in enumerate((
            ("Mendesak", "⚡ Mendesak"),
            ("Dapat ditunda", "🌷 Bisa ditunda"),
            ("Keinginan", "♡ Keinginan"),
        )):
            tombol_prioritas = ctk.CTkButton(
                baris_prioritas, text=label, height=44, corner_radius=13,
                fg_color=KARTU, hover_color="#F1E5F4",
                text_color=UNGU_TUA, border_width=1, border_color=GARIS,
                font=font_ui(size=11, weight="bold"),
                command=lambda pilihan=nilai: self._pilih_prioritas_beli(pilihan),
            )
            tombol_prioritas.grid(row=0, column=kolom, sticky="ew", padx=(0 if kolom == 0 else 4, 0 if kolom == 2 else 4))
            self.__tombol_prioritas_beli[nilai] = (tombol_prioritas, label)
        self._pilih_prioritas_beli("Dapat ditunda", reset=False)
        ctk.CTkLabel(
            form_isi,
            text="Mendesak = perlu sekarang  ·  Bisa ditunda = belum harus  ·  Keinginan = bukan kebutuhan",
            text_color="#8A8090", font=font_ui(size=10), wraplength=620,
            justify="left"
        ).pack(anchor="w", pady=(5, 0))
        baris_harga = ctk.CTkFrame(form_isi, fg_color="transparent")
        baris_harga.pack(fill="x")
        baris_harga.grid_columnconfigure((0, 1), weight=1, uniform="harga_beli")
        kiri_harga = ctk.CTkFrame(baris_harga, fg_color="transparent")
        kiri_harga.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        kanan_harga = ctk.CTkFrame(baris_harga, fg_color="transparent")
        kanan_harga.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        self.__entry_harga = buat_isian(kiri_harga, "Harga barang (Rp)", "Contoh: 350.000")
        self.__entry_diskon = buat_isian(kanan_harga, "Diskon (%)", "Opsional")
        self.__entry_harga.bind("<KeyRelease>", self._reset_evaluasi_beli, add="+")
        self.__entry_diskon.bind("<KeyRelease>", self._reset_evaluasi_beli, add="+")
        buat_tombol(form_isi, "Periksa Pembelian ✨", self.cek_pembelian).pack(fill="x", pady=(17, 0))

        hasil_panel = ctk.CTkFrame(badan, fg_color="#F4ECF8", corner_radius=19)
        hasil_panel.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        gambar_area = ctk.CTkFrame(hasil_panel, fg_color="transparent")
        gambar_area.pack(fill="x", padx=14, pady=(10, 0))
        gambar = self.gambar_peekaboo("curious", 112)
        self.__gambar_peekaboo_beli = ctk.CTkLabel(
            gambar_area, text="", image=gambar, fg_color="transparent"
        )
        if gambar:
            self.__gambar_peekaboo_beli.pack(side="left")
        ctk.CTkLabel(gambar_area, text="Peekaboo checks it!", text_color=UNGU_TUA,
                     font=font_heading(size=16)).pack(side="left", padx=8)
        self.__panel_status_beli = ctk.CTkFrame(
            hasil_panel, fg_color="#EAF5E9", corner_radius=16
        )
        self.__panel_status_beli.pack(fill="x", padx=14, pady=(2, 7))
        self.__label_status_beli = ctk.CTkLabel(
            self.__panel_status_beli, text="Cek dulu bersama Peekaboo!",
            text_color=UNGU_TUA, font=font_heading(size=22),
            wraplength=390, justify="left"
        )
        self.__label_status_beli.pack(anchor="w", padx=14, pady=(11, 5))
        self.__label_detail_beli = ctk.CTkLabel(
            hasil_panel,
            text="Isi detail barang, lalu periksa apakah dana bebas dan dana cadanganmu tetap aman.",
            text_color=ABU, font=font_ui(size=13), wraplength=390,
            justify="left"
        )
        self.__label_detail_beli.pack(anchor="w", padx=17, pady=(2, 13))
        garis = ctk.CTkFrame(hasil_panel, fg_color="#E6D8EF", height=1)
        garis.pack(fill="x", padx=15, pady=3)
        metrik = ctk.CTkFrame(hasil_panel, fg_color="transparent")
        metrik.pack(fill="x", padx=14, pady=9)
        metrik.grid_columnconfigure((0, 1), weight=1, uniform="beli_metrik")
        self.__label_harga_akhir = self._kartu_metrik_ringkas(metrik, "Harga setelah diskon", "—", 0, 0)
        self.__label_dana_sisa = self._kartu_metrik_ringkas(metrik, "Dana bebas setelah", "—", 0, 1)
        self.__label_persen_dana = self._kartu_metrik_ringkas(metrik, "Dana bebas terpakai", "—", 1, 0)
        self.__label_prioritas_beli = self._kartu_metrik_ringkas(metrik, "Prioritas", "—", 1, 1)
        tombol_hasil = ctk.CTkFrame(hasil_panel, fg_color="transparent")
        tombol_hasil.pack(fill="x", padx=14, pady=(2, 14))
        buat_tombol(tombol_hasil, "Simpan ke Wishlist ♡", self.simpan_ke_wishlist, sekunder=True).pack(fill="x", pady=(0, 7))
        self.__tombol_catat_beli = buat_tombol(
            tombol_hasil, "Sudah dibeli · Catat Transaksi", self.catat_pembelian_terpilih
        )
        self.__tombol_catat_beli.pack(fill="x")
        self.__tombol_catat_beli.configure(state="disabled", fg_color="#C8BED6", hover_color="#C8BED6")

        bantuan = ctk.CTkFrame(area, fg_color="transparent")
        bantuan.pack(fill="x")
        bantuan.grid_columnconfigure((0, 1), weight=1, uniform="bantuan")
        kotak_masak = self._buat_kotak_asisten(
            bantuan, "02  ·  Masak atau Beli?",
            "Bandingkan biaya memasak sendiri dengan harga makanan jadi.", 0,
            ekspresi="curious",
        )
        self.__entry_bahan = buat_isian(kotak_masak, "Biaya bahan (Rp)", "Contoh: 30.000")
        self.__entry_porsi = buat_isian(kotak_masak, "Jumlah porsi", isi="1")
        self.__entry_lain = buat_isian(kotak_masak, "Biaya lain per porsi (Rp)", "Gas, minyak (opsional)")
        self.__entry_harga_beli = buat_isian(kotak_masak, "Harga beli per porsi (Rp)", "Contoh: 15.000")
        buat_tombol(kotak_masak, "Bandingkan Biaya", self.cek_masak_beli).pack(fill="x", pady=(17, 0))
        self.__hasil_masak = self._buat_label_hasil(kotak_masak)

        kotak_alokasi = self._buat_kotak_asisten(
            bantuan, "03  ·  Saran Alokasi",
            "Lihat pembagian dana bebas berdasarkan pola pengeluaranmu.", 1,
            ekspresi="wallet",
        )
        self.__label_dana_alokasi = ctk.CTkLabel(
            kotak_alokasi,
            text=("Saran Alokasi membantu membagi dana bebas ke beberapa kategori "
                  "berdasarkan riwayat pengeluaran. Ini hanya panduan, bukan pemindahan uang otomatis."),
            text_color=ABU, font=font_ui(size=12), wraplength=470, justify="left"
        )
        self.__label_dana_alokasi.pack(anchor="w", pady=(5, 7))
        buat_tombol(kotak_alokasi, "Buat Saran Alokasi", self.cek_alokasi).pack(fill="x", pady=(17, 0))
        self.__hasil_alokasi = self._buat_label_hasil(kotak_alokasi)
        self.__area_alokasi_hasil = ctk.CTkFrame(kotak_alokasi, fg_color="transparent")
        self.__area_alokasi_hasil.pack(fill="x", pady=(8, 0))

    def _kartu_metrik_ringkas(self, induk, judul, nilai, baris, kolom):
        kartu = ctk.CTkFrame(induk, fg_color=KARTU, corner_radius=13)
        kartu.grid(row=baris, column=kolom, sticky="ew", padx=3, pady=3)
        ctk.CTkLabel(kartu, text=judul, text_color=ABU,
                     font=font_ui(size=10)).pack(anchor="w", padx=10, pady=(8, 2))
        label = ctk.CTkLabel(kartu, text=nilai, text_color=UNGU_TUA,
                             font=font_ui(size=14, weight="bold"), wraplength=165)
        label.pack(anchor="w", padx=9, pady=(0, 7))
        return label

    def _buat_kotak_asisten(self, induk, judul, keterangan, kolom, ekspresi="curious"):
        kotak = ctk.CTkFrame(induk, fg_color=KARTU, border_width=1,
                             border_color=GARIS, corner_radius=22)
        kotak.grid(row=0, column=kolom, sticky="nsew", padx=6, pady=(0, 10))
        pasang_hover_kartu(kotak)
        isi = ctk.CTkFrame(kotak, fg_color="transparent")
        isi.pack(fill="both", expand=True, padx=17, pady=16)
        kepala = ctk.CTkFrame(isi, fg_color="transparent")
        kepala.pack(fill="x")
        ctk.CTkLabel(kepala, text=judul, text_color=UNGU_TUA,
                     font=font_heading(size=16)).pack(side="left", anchor="w")
        gambar = self.gambar_peekaboo(ekspresi, 54)
        if gambar:
            ctk.CTkLabel(kepala, text="", image=gambar, fg_color="transparent").pack(side="right")
        ctk.CTkLabel(isi, text=keterangan, text_color=ABU,
                     font=font_ui(size=11), wraplength=410, justify="left").pack(anchor="w", pady=(4, 7))
        return isi

    @staticmethod
    def _buat_label_hasil(induk):
        panel = PanelHasilSaran(induk)
        panel.pack(fill="x", pady=(15, 0))
        return panel

    def tampilkan_saran(self, panel, saran, warna):
        panel.tampilkan(saran, warna)

    def cek_masak_beli(self):
        try:
            saran = MasakVsBeli(
                baca_angka(self.__entry_bahan.get(), "Biaya bahan"),
                baca_angka(self.__entry_porsi.get(), "Jumlah porsi"),
                baca_angka(self.__entry_harga_beli.get(), "Harga beli"),
                baca_angka(self.__entry_lain.get(), "Biaya lain", True),
            ).evaluasi()
            self.tampilkan_saran(self.__hasil_masak, saran, UNGU_TUA)
        except SakuSurviveError as error:
            self.tampilkan_error(error)

    def _pilih_prioritas_beli(self, pilihan, reset=True):
        if pilihan not in ("Mendesak", "Dapat ditunda", "Keinginan"):
            pilihan = "Dapat ditunda"
        self.__prioritas_beli = pilihan
        for nilai, (tombol, label) in getattr(self, "_AplikasiSakuSurvive__tombol_prioritas_beli", {}).items():
            dipilih = nilai == pilihan
            tombol.configure(
                text=(f"✓  {label}" if dipilih else label),
                fg_color=UNGU if dipilih else KARTU,
                hover_color=UNGU_TUA if dipilih else "#F1E5F4",
                text_color=PUTIH if dipilih else UNGU_TUA,
                border_color=PINK if dipilih else GARIS,
                border_width=2 if dipilih else 1,
            )
        if reset:
            self._reset_evaluasi_beli()

    def _reset_evaluasi_beli(self, _event=None):
        if hasattr(self, "_AplikasiSakuSurvive__tombol_catat_beli"):
            self.__pembelian_terakhir = None
            self.__wishlist_item_terpilih = None
            self.__tombol_catat_beli.configure(
                state="disabled", fg_color="#C8BED6", hover_color="#C8BED6"
            )
            if hasattr(self, "_AplikasiSakuSurvive__label_status_beli"):
                self.__panel_status_beli.configure(fg_color="#F2EAF7")
                self.__label_status_beli.configure(
                    text="Data berubah · cek ulang, ya!", text_color=UNGU_TUA
                )
                self.__label_detail_beli.configure(
                    text="Tekan Periksa Pembelian lagi agar saran Peekaboo memakai data terbaru."
                )

    def cek_pembelian(self):
        try:
            dompet = self.ambil_dompet()
            nama = self.__entry_nama_barang.get().strip() or "Barang yang ingin dibeli"
            kategori = self.__pilih_kategori_barang.get()
            prioritas = self.__prioritas_beli
            harga = baca_angka(self.__entry_harga.get(), "Harga")
            diskon = baca_persen(self.__entry_diskon.get(), "Diskon")
            prediksi = self.__prediktor.prediksi(dompet, date.today())
            saran = EvaluasiPembelian(
                harga, diskon, prediksi, dompet.periode.dana_cadangan
            ).evaluasi()
            harga_akhir = round(harga * (100 - diskon) / 100)
            saldo_proyeksi = prediksi.saldo_akhir - harga_akhir
            dana_bebas_sisa = saldo_proyeksi - dompet.periode.dana_cadangan
            dana_bebas_awal = max(0, prediksi.saldo_akhir - dompet.periode.dana_cadangan)
            persentase = (harga_akhir / dana_bebas_awal * 100) if dana_bebas_awal else 100

            judul = saran.judul
            warna = {
                "Layak dibeli": WARNA_STATUS["Aman"],
                "Sebaiknya ditunda": WARNA_STATUS["Waspada"],
            }.get(judul, WARNA_STATUS["Kritis"])
            emoji_status = "🌱" if judul == "Layak dibeli" else ("🌷" if judul == "Sebaiknya ditunda" else "💜")
            pesan_prioritas = {
                "Mendesak": "Karena barang ini mendesak, pastikan memang dibutuhkan sekarang.",
                "Dapat ditunda": "Coba bandingkan harga atau tunggu waktu yang lebih nyaman.",
                "Keinginan": "Untuk barang keinginan, pastikan kebutuhan wajib sudah terpenuhi lebih dulu.",
            }.get(prioritas, "")
            ringkasan = {
                "Layak dibeli": (
                    f"Dana masih cukup. Setelah membeli, prediksi saldo akhir "
                    f"{format_rupiah(saldo_proyeksi)} dan dana cadangan tetap aman."
                ),
                "Sebaiknya ditunda": (
                    "Pembelian ini akan memakai sebagian dana cadangan. "
                    "Lebih baik menunggu sampai dana bebas bertambah."
                ),
                "Jangan dibeli sekarang": (
                    "Saldo diperkirakan tidak cukup untuk menutup pembelian. "
                    "Utamakan kebutuhan wajib dan dana cadangan."
                ),
            }.get(judul, saran.alasan)
            detail = f"{ringkasan}\n\nPrioritas: {prioritas}. {pesan_prioritas}"

            latar_status = {
                "Layak dibeli": "#E8F4E7",
                "Sebaiknya ditunda": "#FFF2D9",
                "Jangan dibeli sekarang": "#FBE8EC",
            }.get(judul, "#F2EAF7")
            self.__panel_status_beli.configure(fg_color=latar_status)
            self.__label_status_beli.configure(text=f"{emoji_status}  {judul}", text_color=warna)
            ekspresi_hasil = "celebrating" if judul == "Layak dibeli" else ("worried" if judul == "Jangan dibeli sekarang" else "curious")
            gambar_hasil = self.gambar_peekaboo(ekspresi_hasil, 112)
            if gambar_hasil:
                self.__gambar_peekaboo_beli.configure(image=gambar_hasil)
            self.__label_detail_beli.configure(text=detail, text_color=ABU)
            self.__label_harga_akhir.configure(text=format_rupiah(harga_akhir))
            self.__label_dana_sisa.configure(text=format_rupiah(dana_bebas_sisa))
            self.__label_persen_dana.configure(text=(f"{persentase:.1f}%" if dana_bebas_awal > 0 else "Tidak ada dana bebas"))
            self.__label_prioritas_beli.configure(text=prioritas)

            self.__pembelian_terakhir = {
                "nama": nama,
                "kategori": kategori,
                "prioritas": prioritas,
                "harga_akhir": harga_akhir,
            }
            self.__tombol_catat_beli.configure(
                state="normal", fg_color=UNGU, hover_color=UNGU_TUA
            )
        except SakuSurviveError as error:
            self.tampilkan_error(error)

    def cek_alokasi(self):
        try:
            dompet = self.ambil_dompet()
            kategori_bebas = [k.nama for k in DAFTAR_KATEGORI if not k.wajib]
            dana_bebas = dompet.saldo() - dompet.periode.dana_cadangan
            riwayat = self.__analisis.total_per_kategori(dompet)
            kategori_terpakai = [nama for nama in kategori_bebas if riwayat.get(nama, 0) > 0]
            data_terbatas = len(kategori_terpakai) < 2

            dasar_alokasi = {} if data_terbatas else riwayat
            mesin = AlokasiAnggaran(dana_bebas, dasar_alokasi, kategori_bebas)
            saran = mesin.evaluasi()
            if data_terbatas and dana_bebas > 0:
                saran = Saran(
                    f"Pembagian awal {format_rupiah(dana_bebas)}",
                    "Riwayat belum cukup beragam, jadi dana dibagi rata ke kategori pengeluaran "
                    "nonwajib sebagai titik awal. Setelah lebih banyak transaksi tercatat, "
                    "rekomendasi akan mengikuti pola pengeluaranmu. Ini hanya panduan, bukan "
                    "pemindahan uang otomatis.",
                )
            self.tampilkan_saran(self.__hasil_alokasi, saran, UNGU_TUA)
            if data_terbatas:
                penjelasan_alokasi = (
                    f"Dana bebas tersedia: {format_rupiah(dana_bebas)}. "
                    "Data masih terbatas; gunakan pembagian ini sebagai titik awal dan sesuaikan "
                    "dengan kebutuhan wajibmu."
                )
            else:
                penjelasan_alokasi = (
                    f"Dana bebas tersedia: {format_rupiah(dana_bebas)}. "
                    "Pembagian mengikuti proporsi pengeluaran yang sudah tercatat. "
                    "Saran ini tidak memindahkan uang secara otomatis."
                )
            self.__label_dana_alokasi.configure(text=penjelasan_alokasi)
            for widget in self.__area_alokasi_hasil.winfo_children():
                widget.destroy()
            if dana_bebas <= 0:
                ctk.CTkLabel(self.__area_alokasi_hasil,
                             text="Belum ada dana bebas untuk dialokasikan.",
                             text_color=ABU, font=font_ui(size=10)).pack(anchor="w", pady=5)
                return
            pembagian = mesin.hitung_pembagian()
            total = sum(pembagian.values()) or 1
            warna_batang = [UNGU, PINK, "#B9A3D8", "#E6B9C8", "#A9B98A", "#E6CF8D"]
            for indeks, (nama, jumlah) in enumerate(pembagian.items()):
                baris = ctk.CTkFrame(self.__area_alokasi_hasil, fg_color="transparent")
                baris.pack(fill="x", pady=3)
                persen = jumlah / total if total else 0
                ctk.CTkLabel(baris, text=nama, text_color=ABU,
                             font=font_ui(size=12, weight="bold")).pack(side="left")
                ctk.CTkLabel(baris, text=f"{format_rupiah(jumlah)}  ·  {persen * 100:.0f}%",
                             text_color=UNGU_TUA, font=font_ui(size=12, weight="bold")).pack(side="right")
                progress = ctk.CTkProgressBar(
                    self.__area_alokasi_hasil, height=12,
                    progress_color=warna_batang[indeks % len(warna_batang)],
                    fg_color=ABU_MUDA, corner_radius=6
                )
                progress.pack(fill="x", pady=(0, 8))
                progress.set(persen)
        except SakuSurviveError as error:
            self.tampilkan_error(error)


    def _pesan_belum_ada_anggaran(self, induk):
        self._buat_peekaboo_banner(induk, "Aku siap menemanimu!",
                                  "Atur periode dan saldo awal agar semua fitur SakuSurvive bisa digunakan.",
                                  "waving", 88)
        kartu = ctk.CTkFrame(induk, fg_color=KARTU, border_width=1,
                             border_color=GARIS, corner_radius=20)
        kartu.pack(fill="x", pady=8)
        ctk.CTkLabel(kartu, text="Anggaran belum diatur", text_color=UNGU_TUA,
                     font=font_heading(size=19)).pack(anchor="w", padx=20, pady=(18, 4))
        ctk.CTkLabel(kartu, text="Atur periode dan saldo awal untuk mulai menggunakan fitur ini.",
                     text_color=ABU, font=font_ui(size=11)).pack(anchor="w", padx=20, pady=(0, 12))
        buat_tombol(kartu, "Atur Anggaran", self.atur_periode, lebar=160).pack(anchor="w", padx=20, pady=(0, 18))

    def atur_periode(self):
        if self.__dompet is None:
            self._setup_awal()
        else:
            self._dialog_atur_periode()

    def _setup_awal(self):
        jendela = ctk.CTkToplevel(self)
        jendela.title("Selamat datang di SakuSurvive")
        jendela.geometry("440x580")
        jendela.resizable(False, False)
        jendela.transient(self)
        jendela.configure(fg_color=KRIM)
        isi = ctk.CTkFrame(jendela, fg_color=KRIM, corner_radius=0)
        isi.pack(fill="both", expand=True, padx=26, pady=22)
        data = {"saldo": "", "lama": 30, "mulai": "", "selesai": "", "cadangan": ""}

        def bersihkan():
            for anak in isi.winfo_children():
                anak.destroy()

        def kepala(langkah, ekspresi, judul, keterangan):
            titik = ctk.CTkFrame(isi, fg_color="transparent")
            titik.pack(pady=(0, 10))
            for i in range(3):
                ctk.CTkFrame(
                    titik, width=22 if i == langkah else 8, height=8, corner_radius=4,
                    fg_color=UNGU if i == langkah else "#E3D3EE",
                ).pack(side="left", padx=3)
            gambar = self.gambar_peekaboo(ekspresi, 96)
            if gambar is not None:
                ctk.CTkLabel(isi, text="", image=gambar).pack()
            ctk.CTkLabel(isi, text=judul, text_color=UNGU_TUA, font=font_heading(size=21),
                         wraplength=360, justify="center").pack(pady=(6, 4))
            ctk.CTkLabel(isi, text=keterangan, text_color=ABU, font=font_ui(size=12),
                         wraplength=360, justify="center").pack(pady=(0, 12))

        def tombol_bawah(teks, perintah, kembali=None, lewati=None):
            bawah = ctk.CTkFrame(isi, fg_color="transparent")
            bawah.pack(side="bottom", fill="x")
            buat_tombol(bawah, teks, perintah).pack(fill="x")
            if kembali is not None:
                ctk.CTkButton(bawah, text="Kembali", command=kembali, fg_color="transparent",
                              hover_color=ABU_MUDA, text_color=ABU, height=30,
                              font=font_ui(size=12)).pack(side="left", pady=(6, 0))
            if lewati is not None:
                ctk.CTkButton(bawah, text="Lewati", command=lewati, fg_color="transparent",
                              hover_color=ABU_MUDA, text_color=ABU, height=30,
                              font=font_ui(size=12)).pack(side="right", pady=(6, 0))

        def langkah_saldo():
            bersihkan()
            kepala(0, "waving", "Kamu punya uang berapa sekarang?",
                   "Uang saku atau gaji yang harus cukup sampai akhir periode. Bisa diubah nanti.")
            entry = buat_isian(isi, "Saldo awal (Rp)", "contoh: 1500000", data["saldo"])

            def lanjut():
                try:
                    if entry.get().strip() == "":
                        raise InputTidakValidError("Isi saldo awal dulu, ya. Boleh 0 kalau belum punya uang.")
                    baca_angka(entry.get(), "Saldo awal", True)
                except SakuSurviveError as error:
                    self.tampilkan_error(error)
                    return
                data["saldo"] = entry.get()
                langkah_periode()
            tombol_bawah("Lanjut", lanjut)
            entry.focus_set()

        def langkah_periode():
            bersihkan()
            kepala(1, "curious", "Uang ini harus cukup sampai kapan?",
                   "Pilih lamanya. Biasanya dihitung dari hari gajian atau uang saku masuk.")
            pilihan = ctk.CTkFrame(isi, fg_color="transparent")
            pilihan.pack()
            ringkasan = ctk.CTkLabel(isi, text="", text_color=UNGU_TUA,
                                     font=font_ui(size=13, weight="bold"))
            manual = ctk.CTkFrame(isi, fg_color="transparent")
            hari_ini = date.today()
            if not data["mulai"]:
                data["mulai"] = hari_ini.isoformat()
                data["selesai"] = (hari_ini + timedelta(days=29)).isoformat()
            tombol = {}

            def tampil_ringkasan():
                try:
                    mulai = baca_tanggal(data["mulai"], "Tanggal mulai")
                    selesai = baca_tanggal(data["selesai"], "Tanggal selesai")
                    ringkasan.configure(text=f"{format_tanggal(mulai)} sampai {format_tanggal(selesai)}")
                except SakuSurviveError:
                    ringkasan.configure(text="")

            def pilih(lama):
                data["lama"] = lama
                for kunci, tb in tombol.items():
                    aktif = kunci == lama
                    tb.configure(fg_color=UNGU if aktif else KARTU,
                                 text_color=PUTIH if aktif else UNGU_TUA)
                if lama == 0:
                    manual.pack(fill="x", pady=(8, 0))
                else:
                    manual.pack_forget()
                    data["mulai"] = hari_ini.isoformat()
                    data["selesai"] = (hari_ini + timedelta(days=lama - 1)).isoformat()
                tampil_ringkasan()

            for lama, nama in ((7, "7 hari"), (30, "30 hari"), (0, "Atur sendiri")):
                tombol[lama] = ctk.CTkButton(
                    pilihan, text=nama, width=104, height=36, corner_radius=18,
                    border_width=1, border_color=GARIS, hover_color=ABU_MUDA,
                    font=font_ui(size=12, weight="bold"), command=lambda l=lama: pilih(l),
                )
                tombol[lama].pack(side="left", padx=4)
            ringkasan.pack(pady=(14, 0))
            entry_mulai = buat_isian(manual, "Tanggal mulai (TTTT-BB-HH)", "2026-12-08", data["mulai"])
            entry_selesai = buat_isian(manual, "Tanggal selesai (TTTT-BB-HH)", "2027-01-06", data["selesai"])
            for entry in (entry_mulai, entry_selesai):
                entry.bind("<KeyRelease>", lambda _e: sinkron_manual())

            def sinkron_manual():
                data["mulai"], data["selesai"] = entry_mulai.get(), entry_selesai.get()
                tampil_ringkasan()
            pilih(data["lama"])

            def lanjut():
                try:
                    mulai = baca_tanggal(data["mulai"], "Tanggal mulai")
                    selesai = baca_tanggal(data["selesai"], "Tanggal selesai")
                    PeriodeAnggaran(mulai, selesai, 0, 0)
                except SakuSurviveError as error:
                    self.tampilkan_error(error)
                    return
                langkah_cadangan()
            tombol_bawah("Lanjut", lanjut, kembali=langkah_saldo)

        def langkah_cadangan():
            bersihkan()
            kepala(2, "encouraging", "Mau sisihkan uang darurat?",
                   "Uang yang sebaiknya jangan disentuh. Kalau sisa uangmu turun di bawahnya, status jadi Waspada.")
            entry = buat_isian(isi, "Dana cadangan (Rp)", "contoh: 200000", data["cadangan"])

            def selesai_setup(teks_cadangan):
                try:
                    periode = PeriodeAnggaran(
                        baca_tanggal(data["mulai"], "Tanggal mulai"),
                        baca_tanggal(data["selesai"], "Tanggal selesai"),
                        baca_angka(data["saldo"], "Saldo awal", True),
                        baca_angka(teks_cadangan, "Dana cadangan", True),
                    )
                    self.__dompet = Dompet(periode)
                    self.__penyimpanan.simpan(self.__dompet)
                except SakuSurviveError as error:
                    self.__dompet = None
                    self.tampilkan_error(error)
                    return
                jendela.destroy()
                self.__bulan_laporan = periode.mulai.replace(day=1)
                self.refresh()

            data["cadangan"] = entry.get()
            tombol_bawah("Mulai pantau uangku", lambda: selesai_setup(entry.get() or "0"),
                         kembali=langkah_periode, lewati=lambda: selesai_setup("0"))

        langkah_saldo()
        jendela.after(150, jendela.grab_set)

    def _dialog_atur_periode(self):
        jendela = ctk.CTkToplevel(self)
        jendela.title("Ubah saldo dan periode")
        jendela.geometry("430x700")
        jendela.resizable(False, False)
        jendela.transient(self)
        jendela.configure(fg_color=KRIM)
        isi = ctk.CTkFrame(jendela, fg_color=KRIM, corner_radius=0)
        isi.pack(fill="both", expand=True, padx=22, pady=18)
        ctk.CTkLabel(isi, text="Ubah saldo dan periode", text_color=UNGU_TUA,
                     font=font_heading(size=21)).pack(anchor="w", pady=(2, 2))
        ctk.CTkLabel(isi, text="Dipakai untuk menghitung sisa uang dan prediksi sampai akhir periode.",
                     text_color=ABU, font=font_ui(size=11), wraplength=370,
                     justify="left").pack(anchor="w", pady=(0, 4))

        def bantuan(teks):
            ctk.CTkLabel(isi, text=teks, text_color="#8B7A9E", font=font_ui(size=11),
                         wraplength=370, justify="left").pack(anchor="w", pady=(3, 0))

        lama = self.__dompet.periode if self.__dompet is not None else None
        hari_ini = date.today()
        entry_mulai = buat_isian(isi, "Mulai dari tanggal (TTTT-BB-HH)",
                                 "2026-12-08", lama.mulai.isoformat() if lama else hari_ini.isoformat())
        bantuan("Biasanya hari gajian atau uang saku masuk.")
        entry_selesai = buat_isian(isi, "Sampai tanggal (TTTT-BB-HH)", "2027-01-06",
                                   lama.selesai.isoformat() if lama else (hari_ini + timedelta(days=29)).isoformat())
        bantuan("Sampai kapan uangmu harus cukup.")
        entry_saldo = buat_isian(isi, "Saldo awal periode (Rp)", "1500000",
                                 str(lama.saldo_awal) if lama else "")
        bantuan("Uang yang kamu punya di awal periode, sebelum transaksi dicatat.")
        entry_cadangan = buat_isian(isi, "Dana cadangan (Rp)", "200000",
                                    str(lama.dana_cadangan) if lama else "0")
        bantuan("Uang darurat yang sebaiknya tidak disentuh. Kalau sisa uangmu turun di bawahnya, status jadi Waspada.")

        def simpan():
            try:
                periode = PeriodeAnggaran(
                    baca_tanggal(entry_mulai.get(), "Tanggal mulai"),
                    baca_tanggal(entry_selesai.get(), "Tanggal selesai"),
                    baca_angka(entry_saldo.get(), "Saldo awal", True),
                    baca_angka(entry_cadangan.get(), "Dana cadangan", True),
                )
                dompet_baru = Dompet(periode)
                if self.__dompet is not None:
                    for transaksi in self.__dompet.daftar_transaksi:
                        dompet_baru.tambah(transaksi)
                self.__dompet = dompet_baru
                self.__penyimpanan.simpan(self.__dompet)
                jendela.destroy()
                self.__bulan_laporan = periode.mulai.replace(day=1)
                self.refresh()
            except SakuSurviveError as error:
                self.tampilkan_error(error)

        buat_tombol(isi, "Simpan perubahan", simpan).pack(side="bottom", fill="x")
        jendela.after(150, jendela.grab_set)

    def ekspor_csv(self):
        try:
            dompet = self.ambil_dompet()
            path = filedialog.asksaveasfilename(
                parent=self, defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                initialfile="transaksi_sakusurvive.csv",
            )
            if path:
                self.__ekspor.ekspor(dompet, path)
                messagebox.showinfo("SakuSurvive", f"Transaksi diekspor ke:\n{path}", parent=self)
        except SakuSurviveError as error:
            self.tampilkan_error(error)
