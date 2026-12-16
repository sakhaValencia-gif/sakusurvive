from copy import deepcopy

class PenyimpananWishlist:
    def __init__(self, *_args, **_kwargs):
        self._data: list[dict] = []

    def muat(self) -> list[dict]:
        return deepcopy(self._data)

    def simpan(self, daftar: list[dict]) -> None:
        if not isinstance(daftar, list):
            raise TypeError("Daftar wishlist harus berupa list.")
        if not all(isinstance(item, dict) for item in daftar):
            raise TypeError("Setiap item wishlist harus berupa dictionary.")
        self._data = deepcopy(daftar)

    def hapus(self, item_id: str) -> bool:
        jumlah_awal = len(self._data)
        self._data = [item for item in self._data if item.get("id") != item_id]
        return len(self._data) != jumlah_awal

    def bersihkan(self) -> None:
        self._data.clear()
