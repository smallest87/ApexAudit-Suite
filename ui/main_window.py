import pandas as pd
from PyQt6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                             QPushButton, QFileDialog, QTableWidget, 
                             QTableWidgetItem, QScrollArea, QLabel, 
                             QGridLayout, QCheckBox, QInputDialog)
from PyQt6.QtCore import Qt

# Import modular components dari folder proyek
from ui.widgets.ruler import RulerWidget
from ui.widgets.canvas import PDFCanvas
from core.pdf_handler import PDFHandler
from core.data_manager import DataManager
from core.guide_system import GuideSystem

def safe_float(val):
    """Konversi nilai ke float secara aman, menangani desimal koma."""
    try:
        if isinstance(val, str):
            val = val.replace(',', '.')
        return float(val)
    except (ValueError, TypeError):
        return 0.0

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ApexAudit Suite - Professional Analysis Tool")
        
        # State Management
        self.current_page = 0
        self.zoom_factor = 1.3
        self.show_ocr = True
        self._is_loading = False 
        self._is_paginating = False # Flag khusus untuk mencegah loop saat scroll ganti halaman
        
        # Inisialisasi Core Engines
        self.pdf_engine = PDFHandler()
        self.data_engine = DataManager()
        self.guide_engine = None

        self.init_ui()

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)

        # --- 1. Sidebar (Tabel CSV) ---
        self.table = QTableWidget()
        self.table.setFixedWidth(420)
        self.table.currentCellChanged.connect(self.on_selection_changed)
        self.table.itemChanged.connect(self.on_table_edit)
        main_layout.addWidget(self.table)

        # --- 2. PDF Panel ---
        pdf_panel = QVBoxLayout()
        
        toolbar = QHBoxLayout()
        btn_pdf = QPushButton("Load PDF")
        btn_pdf.clicked.connect(self.load_pdf)
        btn_csv = QPushButton("Load CSV")
        btn_csv.clicked.connect(self.load_csv)
        
        self.status_label = QLabel("Status: Ready")
        toolbar.addWidget(btn_pdf)
        toolbar.addWidget(btn_csv)
        toolbar.addStretch()
        toolbar.addWidget(self.status_label)
        pdf_panel.addLayout(toolbar)

        grid = QGridLayout()
        self.h_ruler = RulerWidget(Qt.Orientation.Horizontal)
        self.v_ruler = RulerWidget(Qt.Orientation.Vertical)
        self.h_ruler.setFixedHeight(25)
        self.v_ruler.setFixedWidth(25)
        
        self.h_ruler.guideRequested.connect(self.add_guide_from_ruler)
        self.v_ruler.guideRequested.connect(self.add_guide_from_ruler)

        self.scroll_area = QScrollArea()
        self.canvas = PDFCanvas()
        
        self.canvas.guideMoved.connect(self.on_guide_dragged)
        self.canvas.requestEdit.connect(self.show_edit_dialog)
        
        self.scroll_area.setWidget(self.canvas)
        
        # Sinkronisasi Ruler & Trigger Pagination saat Scroll
        self.scroll_area.horizontalScrollBar().valueChanged.connect(self.sync_rulers)
        v_scroll = self.scroll_area.verticalScrollBar()
        v_scroll.valueChanged.connect(self.sync_rulers)
        v_scroll.valueChanged.connect(self.handle_scroll_pagination) # Integrasi Flip Scroll

        grid.addWidget(QWidget(), 0, 0)
        grid.addWidget(self.h_ruler, 0, 1)
        grid.addWidget(self.v_ruler, 1, 0)
        grid.addWidget(self.scroll_area, 1, 1)
        pdf_panel.addLayout(grid)

        nav_bar = QHBoxLayout()
        self.ocr_toggle = QCheckBox("Show OCR Layer")
        self.ocr_toggle.setChecked(True)
        self.ocr_toggle.stateChanged.connect(self.toggle_ocr)
        
        nav_bar.addWidget(self.ocr_toggle)
        nav_bar.addSpacing(20)
        
        nav_actions = [
            ("Zoom In", self.zoom_in), ("Zoom Out", self.zoom_out),
            ("Prev Page", self.prev_page), ("Next Page", self.next_page)
        ]
        for text, func in nav_actions:
            btn = QPushButton(text)
            btn.clicked.connect(func)
            nav_bar.addWidget(btn)
            
        pdf_panel.addLayout(nav_bar)
        main_layout.addLayout(pdf_panel)

    # --- Pagination & Scroll Logic ---
    def handle_scroll_pagination(self, value):
        """Deteksi jika scroll mencapai batas atas/bawah untuk ganti halaman."""
        if self._is_paginating or not self.pdf_engine.doc:
            return
            
        v_bar = self.scroll_area.verticalScrollBar()
        
        # Ganti ke halaman berikutnya jika scroll mentok bawah
        if v_bar.maximum() > 0 and value >= v_bar.maximum():
            if self.current_page < self.pdf_engine.get_page_count() - 1:
                self._is_paginating = True
                self.current_page += 1
                self.refresh_display()
                self.sync_table_to_page() # Pindah seleksi tabel ke halaman baru
                v_bar.setValue(0) # Reset scroll ke atas halaman baru
                self._is_paginating = False
                
        # Ganti ke halaman sebelumnya jika scroll mentok atas
        elif value <= 0 and self.current_page > 0:
            self._is_paginating = True
            self.current_page -= 1
            self.refresh_display()
            self.sync_table_to_page()
            v_bar.setValue(v_bar.maximum()) # Pindah scroll ke bawah halaman lama
            self._is_paginating = False

    def sync_table_to_page(self):
        """Otomatis memindahkan seleksi tabel ke baris pertama halaman aktif."""
        if self.data_engine.df is None or self._is_loading:
            return
            
        target_pg = self.current_page + 1
        matches = self.data_engine.df[self.data_engine.df['page'] == target_pg].index
        
        if not matches.empty:
            self._is_loading = True
            self.table.setCurrentCell(matches[0], 0)
            self._is_loading = False

    # --- Display Logic ---
    def refresh_display(self):
        pixmap = self.pdf_engine.render_page(self.current_page, self.zoom_factor)
        if not pixmap: return

        self.canvas.setPixmap(pixmap)
        self.canvas.setFixedSize(pixmap.size())
        
        display_df = None
        global_selected_idx = self.table.currentRow()

        if self.data_engine.df is not None:
            mask = self.data_engine.df['page'] == (self.current_page + 1)
            display_df = self.data_engine.df[mask]
        
        h_guides = self.guide_engine.h_guides_dict.get(self.current_page, []) if self.guide_engine else []
        v_guides = self.guide_engine.v_guides if self.guide_engine else []
        
        self.canvas.update_data(
            display_df, global_selected_idx, v_guides, h_guides, 
            self.zoom_factor, self.show_ocr
        )
        
        self.sync_rulers()
        self.status_label.setText(f"Halaman: {self.current_page + 1}")

        # Auto-Scroll Bounding Box (Following)
        if global_selected_idx >= 0 and self.data_engine.df is not None and not self._is_paginating:
            self.auto_scroll_to_selected(global_selected_idx)

    def auto_scroll_to_selected(self, index):
        try:
            row = self.data_engine.df.iloc[index]
            target_x = int(safe_float(row.get('x0', 0)) * self.zoom_factor)
            target_y = int(safe_float(row.get('top', 0)) * self.zoom_factor)
            self.scroll_area.ensureVisible(target_x, target_y, 100, 200)
        except: pass

    def sync_rulers(self):
        self.h_ruler.update_ruler(self.zoom_factor, self.scroll_area.horizontalScrollBar().value())
        self.v_ruler.update_ruler(self.zoom_factor, self.scroll_area.verticalScrollBar().value())

    # --- File Handlers ---
    def load_pdf(self):
        path, _ = QFileDialog.getOpenFileName(self, "Buka PDF", "", "PDF Files (*.pdf)")
        if path:
            self.pdf_engine.open(path)
            self.guide_engine = GuideSystem(path)
            self.guide_engine.load()
            self.refresh_display()

    def load_csv(self):
        path, _ = QFileDialog.getOpenFileName(self, "Buka CSV", "", "CSV Files (*.csv)")
        if path:
            df = self.data_engine.load_csv(path)
            if 'page' in df.columns:
                self.data_engine.df['page'] = pd.to_numeric(df['page'], errors='coerce')
            self.populate_table(df)
            self.refresh_display()

    # --- UI Handlers ---
    def on_selection_changed(self, curr_row, curr_col, prev_row, prev_col):
        if curr_row < 0 or self._is_loading or self.data_engine.df is None: return
        
        if 'page' in self.data_engine.df.columns:
            try:
                target_pg = int(float(self.data_engine.df.iloc[curr_row]['page'])) - 1
                if target_pg != self.current_page:
                    self.current_page = target_pg
            except: pass
        self.refresh_display()

    def on_table_edit(self, item):
        if self._is_loading: return
        col_name = self.table.horizontalHeaderItem(item.column()).text()
        self.data_engine.update_cell(item.row(), col_name, item.text())
        self.refresh_display()

    def add_guide_from_ruler(self, g_type, pos_pts):
        if self.guide_engine:
            self.guide_engine.add_guide(g_type, self.current_page, pos_pts)
            self.refresh_display()

    def on_guide_dragged(self):
        if self.guide_engine:
            self.guide_engine.v_guides = self.canvas.v_guides
            self.guide_engine.h_guides_dict[self.current_page] = self.canvas.h_guides
            self.guide_engine.save()

    def show_edit_dialog(self, g_type, index, current_val):
        val, ok = QInputDialog.getDouble(self, "Edit", "Points:", current_val, 0, 10000, 2)
        if ok and self.guide_engine:
            self.guide_engine.update_guide(g_type, self.current_page, index, val)
            self.guide_engine.save()
            self.refresh_display()

    def toggle_ocr(self, state):
        self.show_ocr = (state == 2)
        self.refresh_display()

    def populate_table(self, df):
        self._is_loading = True
        self.table.setRowCount(len(df))
        self.table.setColumnCount(len(df.columns))
        self.table.setHorizontalHeaderLabels(df.columns)
        for i, row in df.iterrows():
            for j, val in enumerate(row):
                self.table.setItem(i, j, QTableWidgetItem(str(val)))
        self._is_loading = False

    def zoom_in(self): self.zoom_factor += 0.2; self.refresh_display()
    def zoom_out(self): self.zoom_factor = max(0.2, self.zoom_factor - 0.2); self.refresh_display()
    def prev_page(self): 
        if self.current_page > 0: self.current_page -= 1; self.refresh_display()
    def next_page(self):
        if self.current_page < self.pdf_engine.get_page_count() - 1:
            self.current_page += 1; self.refresh_display()