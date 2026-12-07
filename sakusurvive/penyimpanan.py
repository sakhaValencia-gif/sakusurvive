import csv
import json
from abc import ABC, abstractmethod
from datetime import date
from pathlib import Path

from .errors import DataRusakError, SakuSurviveError
from .model import Dompet, Kategori, PeriodeAnggaran, buat_transaksi


class PenyimpananData(ABC):
    @abstractmethod
    def simpan(self, dompet):
        pass

    @abstractmethod
    def muat(self):
        pass


class PenyimpananJSON(PenyimpananData):
    def __init__(self, path):
        self.__path = Path(path)

    @property
    def path(self):
        return self.__path

    def simpan(self, dompet):
        periode = dompet.periode
        data = {
            "periode": {
                "mulai": periode.mulai.isoformat(),
                "selesai": periode.selesai.isoformat(),
                "saldo_awal": periode.saldo_awal,
                "dana_cadangan": periode.dana_cadangan,
            },
            "transaksi": [],
        }
        for transaksi in dompet.daftar_transaksi:
            data["transaksi"].append(transaksi.ke_dict())

        try:
            self.__path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.__path, "w", encoding="utf-8") as file:
                json.dump(data, file, indent=2)
        except OSError:
            raise SakuSurviveError("Gagal menyimpan data ke file.")

    def muat(self):
        if not self.__path.exists():
            return None

        try:
            with open(self.__path, encoding="utf-8") as file:
                data = json.load(file)

            p = data["periode"]
            periode = PeriodeAnggaran(date.fromisoformat(p["mulai"]),
                                      date.fromisoformat(p["selesai"]),
                                      p["saldo_awal"], p["dana_cadangan"])
            dompet = Dompet(periode)
            for item in data["transaksi"]:
                kategori = Kategori(item["kategori"], item["wajib"])
                dompet.tambah(buat_transaksi(item["jenis"], item["jumlah"],
                                             date.fromisoformat(item["tanggal"]),
                                             kategori, item["catatan"]))
            return dompet
        except (ValueError, KeyError, TypeError, SakuSurviveError):
            raise DataRusakError(f"File {self.__path.name} rusak atau formatnya tidak sesuai.")


class EksporCSV:
    def ekspor(self, dompet, path):
        try:
            # utf-8-sig supaya file langsung terbaca rapi di Excel.
            with open(path, "w", newline="", encoding="utf-8-sig") as file:
                writer = csv.writer(file)
                writer.writerow(["tanggal", "jenis", "kategori", "jumlah", "catatan"])
                for t in dompet.daftar_transaksi:
                    writer.writerow([t.tanggal.isoformat(), t.jenis, t.kategori.nama,
                                     t.jumlah, t.catatan])
        except OSError:
            raise SakuSurviveError("Gagal mengekspor file CSV.")
