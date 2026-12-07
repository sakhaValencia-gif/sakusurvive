from abc import ABC, abstractmethod
from dataclasses import dataclass

from .errors import InputTidakValidError
from .model import cek_angka, format_rupiah


@dataclass
class Saran:
    judul: str
    alasan: str


class Rekomendasi(ABC):
    @abstractmethod
    def evaluasi(self):
        pass


class MasakVsBeli(Rekomendasi):
    def __init__(self, biaya_bahan, porsi, harga_beli, biaya_tambahan=0):
        self.__biaya_bahan = cek_angka(biaya_bahan, "Biaya bahan")
        self.__porsi = cek_angka(porsi, "Jumlah porsi")
        self.__harga_beli = cek_angka(harga_beli, "Harga beli")
        self.__biaya_tambahan = cek_angka(biaya_tambahan, "Biaya tambahan", boleh_nol=True)

    def evaluasi(self):
        biaya_masak = round(self.__biaya_bahan / self.__porsi + self.__biaya_tambahan)
        selisih = self.__harga_beli - biaya_masak

        if selisih > 0:
            return Saran("Masak sendiri lebih hemat",
                         f"Biaya masak {format_rupiah(biaya_masak)} per porsi, lebih murah "
                         f"{format_rupiah(selisih)} daripada membeli ({format_rupiah(self.__harga_beli)}).")
        if selisih < 0:
            return Saran("Membeli lebih hemat",
                         f"Harga beli {format_rupiah(self.__harga_beli)} lebih murah "
                         f"{format_rupiah(-selisih)} daripada biaya masak {format_rupiah(biaya_masak)} per porsi.")
        return Saran("Biayanya sama", f"Keduanya {format_rupiah(biaya_masak)} per porsi.")


class EvaluasiPembelian(Rekomendasi):
    def __init__(self, harga, diskon_persen, hasil_prediksi, dana_cadangan):
        self.__harga = cek_angka(harga, "Harga")
        if diskon_persen < 0 or diskon_persen > 100:
            raise InputTidakValidError("Diskon harus antara 0 dan 100 persen.")
        self.__diskon = diskon_persen
        self.__hasil_prediksi = hasil_prediksi
        self.__dana_cadangan = dana_cadangan

    def evaluasi(self):
        harga_akhir = round(self.__harga * (100 - self.__diskon) / 100)
        sisa = self.__hasil_prediksi.saldo_akhir - harga_akhir
        keterangan = (f"Harga setelah diskon {format_rupiah(harga_akhir)}. "
                      f"Perkiraan saldo akhir periode setelah membeli: {format_rupiah(sisa)}.")

        if sisa >= self.__dana_cadangan:
            return Saran("Layak dibeli", keterangan + " Dana cadangan tetap aman.")
        if sisa >= 0:
            return Saran("Sebaiknya ditunda",
                         keterangan + f" Dana cadangan ({format_rupiah(self.__dana_cadangan)}) akan terpakai.")
        return Saran("Jangan dibeli sekarang", keterangan + " Saldo diperkirakan minus.")


class AlokasiAnggaran(Rekomendasi):
    def __init__(self, dana, riwayat, daftar_kategori):
        self.__dana = dana
        self.__riwayat = riwayat
        self.__daftar_kategori = daftar_kategori

    def hitung_pembagian(self):
        dasar = {}
        for nama in self.__daftar_kategori:
            dasar[nama] = self.__riwayat.get(nama, 0)

        # Kalau belum ada riwayat, semua kategori dapat bagian sama.
        if sum(dasar.values()) == 0:
            for nama in dasar:
                dasar[nama] = 1

        total = sum(dasar.values())
        pembagian = {}
        for nama, nilai in dasar.items():
            pembagian[nama] = self.__dana * nilai // total

        # Sisa pembulatan masuk ke kategori dengan porsi terbesar.
        terbesar = max(dasar, key=dasar.get)
        pembagian[terbesar] += self.__dana - sum(pembagian.values())
        return pembagian

    def evaluasi(self):
        if self.__dana <= 0:
            return Saran("Belum ada dana untuk dibagi",
                         "Saldo sudah sama dengan atau di bawah dana cadangan.")

        bagian = []
        for nama, nilai in self.hitung_pembagian().items():
            if nilai > 0:
                bagian.append(f"{nama} {format_rupiah(nilai)}")
        return Saran(f"Saran pembagian {format_rupiah(self.__dana)}",
                     "Dibagi sesuai kebiasaan pengeluaranmu: " + ", ".join(bagian) + ".")
