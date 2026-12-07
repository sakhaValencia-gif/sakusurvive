from pathlib import Path
from tkinter import messagebox

from sakusurvive.app import AplikasiSakuSurvive
from sakusurvive.errors import DataRusakError
from sakusurvive.penyimpanan import PenyimpananJSON
from sakusurvive.prediksi import AnalisisPengeluaran, Prediktor, RataRata

FILE_DATA = Path(__file__).parent / "data" / "sakusurvive.json"


def main():
    penyimpanan = PenyimpananJSON(FILE_DATA)
    pesan_error = None
    try:
        dompet = penyimpanan.muat()
    except DataRusakError as e:
        # File rusak dipindah dulu supaya tidak tertimpa data baru.
        cadangan = FILE_DATA.with_name("sakusurvive_rusak.json")
        FILE_DATA.replace(cadangan)
        dompet = None
        pesan_error = f"{e}\nFile lama dipindahkan ke {cadangan.name}."

    prediktor = Prediktor(RataRata(), AnalisisPengeluaran())
    app = AplikasiSakuSurvive(dompet, prediktor, penyimpanan)
    if pesan_error:
        app.after(100, lambda: messagebox.showwarning("Data rusak", pesan_error, parent=app))
    app.mainloop()


if __name__ == "__main__":
    main()
