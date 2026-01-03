import json
import os

class GuideSystem:
    """
    Sistem Manajemen Guides untuk ApexAudit Suite.
    Menangani penyimpanan dan pembacaan koordinat garis bantu ke file JSON.
    """
    def __init__(self, pdf_path):
        self.pdf_path = pdf_path
        self.v_guides = []          # Global untuk semua halaman
        self.h_guides_dict = {}     # Spesifik per halaman {page_index: [y1, y2, ...]}

    def _get_json_path(self):
        """Menghasilkan path file .guides.json berdasarkan path PDF."""
        return f"{self.pdf_path}.guides.json" if self.pdf_path else None

    def save(self):
        """Menyimpan koordinat guides ke dalam file JSON."""
        path = self._get_json_path()
        if not path:
            return

        data = {
            "v_guides": self.v_guides,
            "h_guides_dict": self.h_guides_dict
        }

        try:
            with open(path, 'w') as f:
                json.dump(data, f, indent=4)
        except Exception as e:
            print(f"Gagal menyimpan guides: {e}")

    def load(self):
        """Memuat koordinat guides dari file JSON jika tersedia."""
        path = self._get_json_path()
        if not path or not os.path.exists(path):
            return

        try:
            with open(path, 'r') as f:
                data = json.load(f)
                self.v_guides = data.get("v_guides", [])
                
                # Konversi kunci dari string (JSON) kembali ke integer (Python)
                raw_h = data.get("h_guides_dict", {})
                self.h_guides_dict = {int(k): v for k, v in raw_h.items()}
        except Exception as e:
            print(f"Gagal memuat guides: {e}")

    def add_guide(self, g_type, page_index, pos_pts):
        """Menambahkan guide baru berdasarkan tipe ('v' atau 'h')."""
        if g_type == 'v':
            self.v_guides.append(pos_pts)
        elif g_type == 'h':
            if page_index not in self.h_guides_dict:
                self.h_guides_dict[page_index] = []
            self.h_guides_dict[page_index].append(pos_pts)
        self.save()

    def update_guide(self, g_type, page_index, index, new_pos_pts):
        """Memperbarui posisi guide yang sedang digeser."""
        if g_type == 'v':
            if 0 <= index < len(self.v_guides):
                self.v_guides[index] = new_pos_pts
        elif g_type == 'h':
            if page_index in self.h_guides_dict:
                if 0 <= index < len(self.h_guides_dict[page_index]):
                    self.h_guides_dict[page_index][index] = new_pos_pts
        # Tidak langsung save di sini untuk performa saat dragging, 
        # save dipanggil saat mouse release di UI.