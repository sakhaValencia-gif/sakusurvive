from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date

from .errors import InputTidakValidError

NAMA_BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]

def format_rupiah(angka):
    teks = f"{abs(round(angka)):,}".replace(",", ".")
    if angka < 0:
        return "-Rp" + teks
    return "Rp" + teks

def format_tanggal(tanggal):
    return f"{tanggal.day:02d} {NAMA_BULAN[tanggal.month - 1]} {tanggal.year}"

def cek_angka(nilai, nama, boleh_nol=False):
    if type(nilai) is not int:
        raise InputTidakValidError(f"{nama} harus berupa bilangan bulat.")
    if boleh_nol and nilai < 0:
        raise InputTidakValidError(f"{nama} tidak boleh negatif.")
    if not boleh_nol and nilai <= 0:
        raise InputTidakValidError(f"{nama} harus lebih dari 0.")
    return nilai

@dataclass
class Kategori:
    nama: str
    wajib: bool = False

KATEGORI_PEMASUKAN = Kategori("Pemasukan")
DAFTAR_KATEGORI = [
    Kategori("Makan"),
    Kategori("Transportasi"),
    Kategori("Belanja"),
    Kategori("Hiburan"),
    Kategori("Lainnya"),
    Kategori("Tagihan", True),
    Kategori("Sewa/Kos", True),
]

class Transaksi(ABC):
    jenis = ""

    def __init__(self, jumlah, tanggal, kategori, catatan=""):
        if not isinstance(tanggal, date):
            raise InputTidakValidError("Tanggal transaksi tidak valid.")
        self.__jumlah = cek_angka(jumlah, "Jumlah")
        self.__tanggal = tanggal
        self.__kategori = kategori
        keterangan = str(catatan or "").strip()
        if not keterangan:
            if self.jenis == "pemasukan":
                keterangan = "Pemasukan diterima"
            else:
                keterangan = f"Pengeluaran untuk {kategori.nama}"
        self.__catatan = keterangan

    @property
    def jumlah(self):
        return self.__jumlah

    @property
    def tanggal(self):
        return self.__tanggal

    @property
    def kategori(self):
        return self.__kategori

    @property
    def catatan(self):
        return self.__catatan

    @abstractmethod
    def dampak_saldo(self):
        pass

    def ke_dict(self):
        return {
            "jenis": self.jenis,
            "jumlah": self.jumlah,
            "tanggal": self.tanggal.isoformat(),
            "kategori": self.kategori.nama,
            "wajib": self.kategori.wajib,
            "catatan": self.catatan,
        }

class Pemasukan(Transaksi):
    jenis = "pemasukan"

    def dampak_saldo(self):
        return self.jumlah

class Pengeluaran(Transaksi):
    jenis = "pengeluaran"

    def dampak_saldo(self):
        return -self.jumlah

def buat_transaksi(jenis, jumlah, tanggal, kategori, catatan=""):
    if jenis == "pemasukan":
        return Pemasukan(jumlah, tanggal, kategori, catatan)
    if jenis == "pengeluaran":
        return Pengeluaran(jumlah, tanggal, kategori, catatan)
    raise InputTidakValidError(f"Jenis transaksi '{jenis}' tidak dikenal.")

@dataclass
class PeriodeAnggaran:
    mulai: date
    selesai: date
    saldo_awal: int
    dana_cadangan: int = 0

    def __post_init__(self):
        if self.selesai < self.mulai:
            raise InputTidakValidError("Tanggal selesai tidak boleh sebelum tanggal mulai.")
        cek_angka(self.saldo_awal, "Saldo awal", boleh_nol=True)
        cek_angka(self.dana_cadangan, "Dana cadangan", boleh_nol=True)

    def mencakup(self, tanggal):
        return self.mulai <= tanggal <= self.selesai

    def tanggal_acuan(self, tanggal):
        if tanggal < self.mulai:
            return self.mulai
        if tanggal > self.selesai:
            return self.selesai
        return tanggal

    def hari_berjalan(self, tanggal):
        return (self.tanggal_acuan(tanggal) - self.mulai).days + 1

    def sisa_hari(self, tanggal):
        if tanggal > self.selesai:
            return 0
        return (self.selesai - self.tanggal_acuan(tanggal)).days + 1

class Dompet:
    def __init__(self, periode):
        self.__periode = periode
        self.__daftar_transaksi = []

    @property
    def periode(self):
        return self.__periode

    @property
    def daftar_transaksi(self):
        return list(self.__daftar_transaksi)

    def tambah(self, transaksi):
        if not self.__periode.mencakup(transaksi.tanggal):
            raise InputTidakValidError(
                f"Tanggal {transaksi.tanggal} di luar periode anggaran "
                f"({self.__periode.mulai} s.d. {self.__periode.selesai})."
            )
        self.__daftar_transaksi.append(transaksi)

    def hapus(self, indeks):
        if indeks < 0 or indeks >= len(self.__daftar_transaksi):
            raise InputTidakValidError("Transaksi yang dipilih tidak ditemukan.")
        self.__daftar_transaksi.pop(indeks)

    def saldo(self):
        total = self.__periode.saldo_awal
        for transaksi in self.__daftar_transaksi:
            total += transaksi.dampak_saldo()
        return total
