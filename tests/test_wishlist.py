import json
import tempfile
import unittest
from pathlib import Path

from sakusurvive.wishlist import PenyimpananWishlist


class TestWishlistSesi(unittest.TestCase):
    def test_data_tersedia_selama_instance_sesi_aktif(self):
        store = PenyimpananWishlist()
        data = [{"id": "abc", "nama": "Sepatu", "status": "Dalam Wishlist"}]
        store.simpan(data)
        self.assertEqual(store.muat(), data)

    def test_sesi_baru_dimulai_dengan_wishlist_kosong(self):
        sesi_lama = PenyimpananWishlist()
        sesi_lama.simpan([{"id": "abc", "nama": "Tas"}])

        sesi_baru = PenyimpananWishlist()
        self.assertEqual(sesi_baru.muat(), [])

    def test_file_wishlist_lama_diabaikan_dan_tidak_diubah(self):
        with tempfile.TemporaryDirectory() as folder:
            path_lama = Path(folder) / "wishlist_lama.json"
            data_lama = [{"id": "old", "nama": "Tas lama"}]
            path_lama.write_text(json.dumps(data_lama), encoding="utf-8")

            store = PenyimpananWishlist(path_lama, [path_lama])
            self.assertEqual(store.muat(), [])
            self.assertEqual(json.loads(path_lama.read_text(encoding="utf-8")), data_lama)

    def test_mutasi_hasil_muat_tidak_mengubah_data_internal(self):
        store = PenyimpananWishlist()
        store.simpan([{"id": "abc", "nama": "Sepatu"}])
        salinan = store.muat()
        salinan[0]["nama"] = "Berubah"
        self.assertEqual(store.muat()[0]["nama"], "Sepatu")

    def test_item_yang_sudah_dibeli_dapat_dihapus_dari_wishlist(self):
        store = PenyimpananWishlist()
        store.simpan([
            {"id": "dibeli", "nama": "Sepatu"},
            {"id": "lain", "nama": "Tas"},
        ])

        self.assertTrue(store.hapus("dibeli"))
        self.assertEqual([item["id"] for item in store.muat()], ["lain"])

    def test_hapus_item_tidak_dikenal_tidak_mengubah_data(self):
        store = PenyimpananWishlist()
        data = [{"id": "abc", "nama": "Sepatu"}]
        store.simpan(data)

        self.assertFalse(store.hapus("tidak-ada"))
        self.assertEqual(store.muat(), data)

    def test_bersihkan_mengosongkan_sesi_aktif(self):
        store = PenyimpananWishlist()
        store.simpan([{"id": "abc", "nama": "Sepatu"}])
        store.bersihkan()
        self.assertEqual(store.muat(), [])

    def test_format_data_harus_berupa_list_dictionary(self):
        store = PenyimpananWishlist()
        with self.assertRaises(TypeError):
            store.simpan({"nama": "Sepatu"})
        with self.assertRaises(TypeError):
            store.simpan(["Sepatu"])


if __name__ == "__main__":
    unittest.main()
