from PyQt6.QtWidgets import QLabel
from PyQt6.QtGui import QPainter, QPen, QColor, QFont
from PyQt6.QtCore import Qt, QRect, pyqtSignal

def safe_float(val):
    """
    Konversi nilai ke float secara aman. 
    Menangani angka yang menggunakan koma (,) sebagai pemisah desimal.
    """
    try:
        if isinstance(val, str):
            val = val.replace(',', '.')
        return float(val)
    except (ValueError, TypeError):
        return 0.0

class PDFCanvas(QLabel):
    """
    Kanvas utama untuk merender halaman PDF dan semua layer overlay.
    Menampilkan bounding box, ghost text (OCR), dan garis bantu (guides).
    """
    # Signal untuk interaksi sistem
    guideMoved = pyqtSignal()
    requestEdit = pyqtSignal(str, int, float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        
        # State Data
        self.zoom = 1.0
        self.show_ocr = True
        self.df = None          # DataFrame yang sudah difilter per halaman
        self.selected_idx = -1  # Indeks baris global yang dipilih di tabel
        self.v_guides = []
        self.h_guides = []
        
        # Dragging state
        self.active_drag = None

    def update_data(self, df, selected_idx, v_guides, h_guides, zoom, show_ocr):
        """
        Memperbarui data visual untuk proses rendering.
        """
        self.df = df
        self.selected_idx = selected_idx
        self.v_guides = v_guides
        self.h_guides = h_guides
        self.zoom = zoom
        self.show_ocr = show_ocr
        self.update() # Memicu paintEvent

    def paintEvent(self, event):
        """Proses rendering semua layer overlay."""
        super().paintEvent(event) # Render pixmap PDF dasar
        
        if self.pixmap() is None:
            return
            
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # 1. Render Overlay Data (Bounding Box & Ghost Text)
        if self.df is not None and not self.df.empty:
            self._draw_data_layer(painter)

        # 2. Render Guides Layer
        self._draw_guides_layer(painter)
        
        painter.end()

    def _draw_data_layer(self, painter):
        """Menggambar kotak data dan layer OCR."""
        for idx, row in self.df.iterrows():
            try:
                # Konversi koordinat dokumen ke koordinat layar
                x0 = safe_float(row.get('x0', 0))
                x1 = safe_float(row.get('x1', 0))
                top = safe_float(row.get('top', 0))
                bottom = safe_float(row.get('bottom', 0))
                
                rx, ry = int(x0 * self.zoom), int(top * self.zoom)
                rw, rh = int((x1 - x0) * self.zoom), int((bottom - top) * self.zoom)

                # Warna Bounding Box: Kuning jika terpilih, Biru transparan jika tidak
                if idx == self.selected_idx:
                    painter.setPen(QPen(QColor(255, 255, 0), 2))
                    painter.setBrush(QColor(255, 255, 0, 80))
                else:
                    painter.setPen(QPen(QColor(0, 0, 255, 60), 1))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                
                painter.drawRect(QRect(rx, ry, rw, rh))

                # Ghost Layer (Teks Merah)
                if self.show_ocr:
                    text = str(row.get('text', ''))
                    painter.setPen(QPen(QColor(255, 0, 0, 200)))
                    painter.setFont(QFont("Arial", max(6, int(8 * self.zoom))))
                    # Gambar teks tepat di atas bounding box
                    painter.drawText(rx, ry - 2, text)
                    
            except Exception as e:
                print(f"Render Error: {e}")
                continue

    def _draw_guides_layer(self, painter):
        """Menggambar garis bantu (guides)."""
        painter.setPen(QPen(QColor(0, 255, 255), 1, Qt.PenStyle.DashLine))
        
        # Vertical Guides (Garis Cyan)
        for pts in self.v_guides:
            sx = int(pts * self.zoom)
            painter.drawLine(sx, 0, sx, self.height())
            
        # Horizontal Guides (Garis Cyan)
        for pts in self.h_guides:
            sy = int(pts * self.zoom)
            painter.drawLine(0, sy, self.width(), sy)

    # --- Mouse Events untuk Manajemen Guides ---

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return

        # Deteksi klik pada guide horizontal
        for i, pts in enumerate(self.h_guides):
            if abs(event.pos().y() - (pts * self.zoom)) < 10:
                self.active_drag = {'type': 'h', 'index': i}
                return

        # Deteksi klik pada guide vertikal
        for i, pts in enumerate(self.v_guides):
            if abs(event.pos().x() - (pts * self.zoom)) < 10:
                self.active_drag = {'type': 'v', 'index': i}
                return

    def mouseMoveEvent(self, event):
        if self.active_drag:
            new_pos = (event.pos().y() if self.active_drag['type'] == 'h' else event.pos().x()) / self.zoom
            
            if self.active_drag['type'] == 'h':
                self.h_guides[self.active_drag['index']] = new_pos
            else:
                self.v_guides[self.active_drag['index']] = new_pos
            
            self.update()
            self.guideMoved.emit()

    def mouseReleaseEvent(self, event):
        self.active_drag = None

    def mouseDoubleClickEvent(self, event):
        """Edit koordinat manual via double click."""
        for i, pts in enumerate(self.h_guides):
            if abs(event.pos().y() - (pts * self.zoom)) < 15:
                self.requestEdit.emit('h', i, pts)
                return
        for i, pts in enumerate(self.v_guides):
            if abs(event.pos().x() - (pts * self.zoom)) < 15:
                self.requestEdit.emit('v', i, pts)
                return