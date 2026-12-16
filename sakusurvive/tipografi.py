def pilih_keluarga_font(tersedia, kandidat, fallback):
    peta = {str(nama).casefold(): str(nama) for nama in tersedia}
    for nama in kandidat:
        nama_cari = str(nama).casefold()
        if nama_cari in peta:
            return peta[nama_cari]
    return fallback

def tentukan_keluarga_font(tersedia):
    isi = pilih_keluarga_font(
        tersedia,
        ("Nunito", "Segoe UI", "Arial"),
        "Segoe UI",
    )
    judul = pilih_keluarga_font(
        tersedia,
        ("Baloo 2", "Nunito", "Trebuchet MS", "Segoe UI"),
        isi,
    )
    return isi, judul
