import calendar
from dataclasses import dataclass
from datetime import date, timedelta

from .model import Pemasukan, Pengeluaran

@dataclass
class RingkasanBulanan:
    tahun: int
    bulan: int
    total_pengeluaran: int
    total_pemasukan: int
    selisih: int
    rata_rata_harian: float
    jumlah_hari_dihitung: int
    jumlah_transaksi: int
    pengeluaran_terbesar: object = None
    pengeluaran_terkecil: object = None
    total_per_kategori: dict = None

class AnalisisLaporan:
    def ringkasan_bulanan(self, dompet, tahun, bulan, tanggal_acuan=None):
        if not 1 <= bulan <= 12:
            raise ValueError("Bulan harus berada antara 1 dan 12.")

        if tanggal_acuan is None:
            tanggal_acuan = date.today()

        transaksi_bulan = [
            transaksi for transaksi in dompet.daftar_transaksi
            if transaksi.tanggal.year == tahun and transaksi.tanggal.month == bulan
        ]
        pengeluaran = [t for t in transaksi_bulan if isinstance(t, Pengeluaran)]
        pemasukan = [t for t in transaksi_bulan if isinstance(t, Pemasukan)]

        total_pengeluaran = sum(t.jumlah for t in pengeluaran)
        total_pemasukan = sum(t.jumlah for t in pemasukan)
        per_kategori = {}
        for transaksi in pengeluaran:
            nama = transaksi.kategori.nama
            per_kategori[nama] = per_kategori.get(nama, 0) + transaksi.jumlah
        per_kategori = dict(sorted(per_kategori.items(), key=lambda item: item[1], reverse=True))

        hari_pertama = date(tahun, bulan, 1)
        hari_terakhir = date(tahun, bulan, calendar.monthrange(tahun, bulan)[1])
        awal_hitung = max(hari_pertama, dompet.periode.mulai)
        akhir_hitung = min(hari_terakhir, dompet.periode.selesai)
        if (tahun, bulan) == (tanggal_acuan.year, tanggal_acuan.month):
            akhir_hitung = min(akhir_hitung, tanggal_acuan)
        elif (tahun, bulan) > (tanggal_acuan.year, tanggal_acuan.month):
            akhir_hitung = awal_hitung - timedelta(days=1)

        jumlah_hari = max(0, (akhir_hitung - awal_hitung).days + 1)
        rata_harian = total_pengeluaran / jumlah_hari if jumlah_hari else 0

        terbesar = max(pengeluaran, key=lambda t: t.jumlah) if pengeluaran else None
        terkecil = min(pengeluaran, key=lambda t: t.jumlah) if pengeluaran else None

        return RingkasanBulanan(
            tahun=tahun,
            bulan=bulan,
            total_pengeluaran=total_pengeluaran,
            total_pemasukan=total_pemasukan,
            selisih=total_pemasukan - total_pengeluaran,
            rata_rata_harian=rata_harian,
            jumlah_hari_dihitung=jumlah_hari,
            jumlah_transaksi=len(transaksi_bulan),
            pengeluaran_terbesar=terbesar,
            pengeluaran_terkecil=terkecil,
            total_per_kategori=per_kategori,
        )

    def data_kumulatif(self, dompet, mulai, selesai):
        if selesai < mulai:
            raise ValueError("Tanggal akhir tidak boleh sebelum tanggal mulai.")

        total_harian = {}
        for transaksi in dompet.daftar_transaksi:
            if isinstance(transaksi, Pengeluaran) and mulai <= transaksi.tanggal <= selesai:
                total_harian[transaksi.tanggal] = (
                    total_harian.get(transaksi.tanggal, 0) + transaksi.jumlah
                )

        hasil = []
        kumulatif = 0
        tanggal = mulai
        while tanggal <= selesai:
            harian = total_harian.get(tanggal, 0)
            kumulatif += harian
            hasil.append((tanggal, harian, kumulatif))
            tanggal += timedelta(days=1)
        return hasil
