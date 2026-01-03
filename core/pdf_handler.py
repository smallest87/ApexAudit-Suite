import fitz
from PyQt6.QtGui import QImage, QPixmap

class PDFHandler:
    def __init__(self):
        self.doc = None

    def open(self, path):
        if self.doc:
            self.doc.close()
        self.doc = fitz.open(path)
        return self.doc

    def get_page_count(self):
        return len(self.doc) if self.doc else 0

    def render_page(self, page_num, zoom):
        if not self.doc: return None
        page = self.doc.load_page(page_num)
        pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom))
        
        fmt = QImage.Format.Format_RGBA8888 if pix.alpha else QImage.Format.Format_RGB888
        img = QImage(pix.samples, pix.width, pix.height, pix.stride, fmt)
        return QPixmap.fromImage(img)