import copy
from abc import ABC, abstractmethod
from dataclasses import dataclass

from .errors import InputTidakValidError
from .model import Kategori, Pemasukan, Pengeluaran, cek_angka


class AnalisisPengeluaran:
    def total_per_kategori(self, dompet):
        hasil = {}
        for transaksi in dompet.daftar_transaksi:
            if isinstance(transaksi, Pengeluaran):
                nama = transaksi.kategori.nama
                hasil[nama] = hasil.get(nama, 0) + transaksi.jumlah
        # Diurutkan dari pengeluaran terbesar.
        return dict(sorted(hasil.items(), key=lambda item: item[1], reverse=True))

    def persentase_per_kategori(self, dompet):
        total_kategori = self.total_per_kategori(dompet)
        semua = sum(total_kategori.values())
        hasil = {}
        for nama, nilai in total_kategori.items():
            hasil[nama] = nilai * 100 / semua
        return hasil

    def total_harian(self, dompet, sampai_tanggal):
        # Pengeluaran wajib tidak dihitung karena sudah ditutup dana cadangan.
        periode = dompet.periode
        jumlah_hari = periode.hari_berjalan(sampai_tanggal)
        harian = [0] * jumlah_hari
        for transaksi in dompet.daftar_transaksi:
            if isinstance(transaksi, Pengeluaran) and not transaksi.kategori.wajib:
                hari_ke = (transaksi.tanggal - periode.mulai).days
                if hari_ke < jumlah_hari:
                    harian[hari_ke] += transaksi.jumlah
        return harian


class MetodePrediksi(ABC):
    nama = ""

    @abstractmethod
    def rata_harian(self, data_harian):
        pass


class RataRata(MetodePrediksi):
    nama = "Rata-rata"

    def rata_harian(self, data_harian):
        if len(data_harian) == 0:
            return 0
        return sum(data_harian) / len(data_harian)


class RataRataBerbobot(MetodePrediksi):
    nama = "Rata-rata berbobot"

    def __init__(self, jendela=7):
        if jendela < 1:
            raise InputTidakValidError("Jendela minimal 1 hari.")
        self.__jendela = jendela

    @property
    def jendela(self):
        return self.__jendela

    def rata_harian(self, data_harian):
        # Hanya beberapa hari terakhir, hari terbaru bobotnya paling besar.
        data = data_harian[-self.__jendela:]
        if len(data) == 0:
            return 0
        total = 0
        total_bobot = 0
        for i in range(len(data)):
            bobot = i + 1
            total += data[i] * bobot
            total_bobot += bobot
        return total / total_bobot


@dataclass
class HasilPrediksi:
    saldo_sekarang: int
    rata_harian: float
    sisa_hari: int
    saldo_akhir: int
    batas_harian: int
    status: str
    metode: str


class Prediktor:
    def __init__(self, metode, analisis):
        self.__metode = metode
        self.__analisis = analisis

    @property
    def metode(self):
        return self.__metode

    @metode.setter
    def metode(self, metode_baru):
        self.__metode = metode_baru

    def prediksi(self, dompet, tanggal, faktor_pengeluaran=1.0):
        periode = dompet.periode
        saldo = dompet.saldo()
        data_harian = self.__analisis.total_harian(dompet, tanggal)
        rata = self.__metode.rata_harian(data_harian) * faktor_pengeluaran
        sisa = periode.sisa_hari(tanggal)

        saldo_akhir = round(saldo - rata * sisa)
        if sisa > 0:
            batas = max(0, (saldo - periode.dana_cadangan) // sisa)
        else:
            batas = 0

        return HasilPrediksi(saldo, rata, sisa, saldo_akhir, batas,
                             self.tentukan_status(saldo_akhir, periode.dana_cadangan),
                             self.__metode.nama)

    @staticmethod
    def tentukan_status(saldo_akhir, dana_cadangan):
        if saldo_akhir < 0:
            return "Kritis"
        if saldo_akhir < dana_cadangan:
            return "Waspada"
        return "Aman"


class SimulasiSkenario:
    def __init__(self, prediktor):
        self.__prediktor = prediktor

    def simulasikan(self, dompet, tanggal, beli=0, hemat_persen=0, pemasukan=0):
        cek_angka(beli, "Rencana pembelian", boleh_nol=True)
        cek_angka(pemasukan, "Pemasukan tambahan", boleh_nol=True)
        if hemat_persen < 0 or hemat_persen > 100:
            raise InputTidakValidError("Persentase hemat harus antara 0 dan 100.")

        sebelum = self.__prediktor.prediksi(dompet, tanggal)

        # Simulasi memakai salinan supaya data asli tidak ikut berubah.
        salinan = copy.deepcopy(dompet)
        hari = dompet.periode.tanggal_acuan(tanggal)
        if beli > 0:
            # Kategori wajib dipakai agar pembelian sekali tidak menaikkan rata-rata harian.
            salinan.tambah(Pengeluaran(beli, hari, Kategori("Pembelian sekali", True)))
        if pemasukan > 0:
            salinan.tambah(Pemasukan(pemasukan, hari, Kategori("Pemasukan")))

        sesudah = self.__prediktor.prediksi(salinan, tanggal, 1 - hemat_persen / 100)
        return sebelum, sesudah
