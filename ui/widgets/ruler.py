from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QPainter, QPen, QFont
from PyQt6.QtCore import Qt, pyqtSignal

class RulerWidget(QWidget):
    """
    Widget Penggaris dinamis yang mendukung zoom dan sinkronisasi scroll.
    Bagian dari ApexAudit Suite.
    """
    # Signal untuk mengirim tipe guide ('h'/'v') dan posisi dalam satuan points
    guideRequested = pyqtSignal(str, float)

    def __init__(self, orientation, parent=None):
        super().__init__(parent)
        self.orientation = orientation
        self.zoom = 1.0
        self.offset = 0
        self.setMouseTracking(True)
        
        # Konfigurasi visual
        self.font_ruler = QFont("Arial", 7)
        self.line_pen = QPen(Qt.GlobalColor.black, 1)

    def update_ruler(self, zoom, offset):
        """
        Memperbarui skala penggaris. 
        Dipanggil saat zoom berubah atau scrollbar bergerak.
        """
        self.zoom = zoom
        self.offset = offset
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(self.line_pen)
        painter.setFont(self.font_ruler)
        
        is_horz = self.orientation == Qt.Orientation.Horizontal
        dimension = self.width() if is_horz else self.height()
        
        # Hitung rentang nilai yang terlihat berdasarkan koordinat PDF (points)
        start_val = int(self.offset / self.zoom)
        end_val = start_val + int(dimension / self.zoom) + 5
        
        for i in range(start_val, end_val):
            # Gambar setiap kelipatan 10 unit
            if i % 10 == 0:
                pos = int(i * self.zoom) - self.offset
                
                # Gambar angka dan garis panjang setiap 50 unit
                if i % 50 == 0:
                    if is_horz:
                        painter.drawLine(pos, 0, pos, 20)
                        painter.drawText(pos + 2, 10, str(i))
                    else:
                        painter.drawLine(0, pos, 20, pos)
                        painter.drawText(2, pos - 2, str(i))
                else:
                    # Garis pendek untuk kelipatan 10
                    if is_horz: 
                        painter.drawLine(pos, 15, pos, 20)
                    else: 
                        painter.drawLine(15, pos, 20, pos)

    def mousePressEvent(self, event):
        """
        Menghitung posisi klik relatif terhadap dokumen dan memicu guide baru.
        """
        if event.button() == Qt.MouseButton.LeftButton:
            # Tentukan apakah ini penggaris horizontal
            is_horz = self.orientation == Qt.Orientation.Horizontal
            
            # Ambil koordinat berdasarkan orientasi
            # Jika horizontal, ambil X (untuk membuat garis vertikal)
            # Jika vertikal, ambil Y (untuk membuat garis horizontal)
            click_pos = event.pos().x() if is_horz else event.pos().y()
            
            # Tentukan tipe guide yang akan dibuat (kebalikan dari orientasi penggaris)
            g_type = 'v' if is_horz else 'h'
            
            # Konversi koordinat layar ke koordinat dokumen (points)
            pos_pts = (click_pos + self.offset) / self.zoom
            
            # Emit signal ke Main Window
            self.guideRequested.emit(g_type, pos_pts)