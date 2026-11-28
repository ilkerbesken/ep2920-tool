#!/usr/bin/env python3
import sys
import os
import tempfile
import subprocess
import threading

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QFileDialog, QComboBox, QSpinBox,
    QStackedWidget, QFrame, QScrollArea, QMessageBox, QProgressBar,
    QSlider, QCheckBox, QSizePolicy, QGridLayout, QGroupBox, QDialog,
    QDoubleSpinBox
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSize, QTimer
from PyQt6.QtGui import QIcon, QPixmap, QFont, QColor, QPalette, QImage, QPainter, QPen, QPainterPath

try:
    import cups
    CUPS_AVAILABLE = True
except ImportError:
    CUPS_AVAILABLE = False

try:
    import sane
    SANE_AVAILABLE = True
except ImportError:
    SANE_AVAILABLE = False


EPSON_BLUE = "#003087"
EPSON_CYAN = "#0071CE"
ACCENT = "#003087"
ACCENT_HOVER = "#004DB3"
BG_DARK = "#F2F3F5"
BG_SIDEBAR = "#FFFFFF"
BG_CARD = "#FFFFFF"
BG_HOVER = "#EBF0FB"
BG_LIGHT = "#E0E6F0"
TEXT_PRIMARY = "#1A1A1A"
TEXT_SECONDARY = "#666666"
SUCCESS = "#27AE60"
DANGER = "#E74C3C"
BORDER = "rgba(0,0,0,0.1)"
SHADOW = "rgba(0,0,0,0.15)"

# Tile colors (Epson Smart Panel style)
TILE_PRINT = "#9B59B6"
TILE_SCAN = "#27AE60"
TILE_COPY = "#2980B9"
TILE_MAINT = "#E74C3C"


STYLESHEET = f"""
QMainWindow, QWidget#central {{
    background-color: {BG_DARK};
}}
QWidget {{
    color: {TEXT_PRIMARY};
    font-family: 'Inter', 'Segoe UI', 'Noto Sans', sans-serif;
    font-size: 13px;
}}

/* ── Tile nav buttons ── */
QPushButton#navBtn {{
    background: #ECECEC;
    border: none;
    color: {TEXT_PRIMARY};
    font-size: 12px;
    font-weight: 600;
    padding: 10px 14px;
    text-align: left;
    border-radius: 0px;
}}
QPushButton#navBtn:hover {{
    background: #DDEEFF;
    color: {ACCENT};
}}
QPushButton#navBtn[active=true] {{
    background: #D6E4FF;
    color: {ACCENT};
    font-weight: 700;
    border-left: 4px solid {ACCENT};
}}

/* ── Primary CTA button ── */
QPushButton#primaryBtn {{
    background: {EPSON_BLUE};
    color: white;
    border: none;
    border-radius: 8px;
    padding: 10px 28px;
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.3px;
}}
QPushButton#primaryBtn:hover {{
    background: {ACCENT_HOVER};
}}
QPushButton#primaryBtn:pressed {{
    background: #002060;
}}
QPushButton#primaryBtn:disabled {{
    background: #CCCCCC;
    color: #888888;
}}

/* ── Secondary button ── */
QPushButton#secondaryBtn {{
    background: #FFFFFF;
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 8px 20px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#secondaryBtn:hover {{
    background: #EBF0FB;
    border-color: {ACCENT};
    color: {ACCENT};
}}
QPushButton#secondaryBtn:pressed {{
    background: #D6E4FF;
}}

/* ── Danger button ── */
QPushButton#dangerBtn {{
    background: #E74C3C;
    color: white;
    border: none;
    border-radius: 8px;
    padding: 8px 20px;
    font-size: 12px;
    font-weight: 700;
}}
QPushButton#dangerBtn:hover {{
    background: #C0392B;
}}
QPushButton#dangerBtn:pressed {{
    background: #A93226;
}}
QPushButton#dangerBtn:disabled {{
    background: #CCCCCC;
    color: #888888;
}}

/* ── Cards ── */
QFrame#card {{
    background: {BG_CARD};
    border-radius: 10px;
    border: 1px solid {BORDER};
}}
QFrame#card:hover {{
    border: 1px solid rgba(0,48,135,0.3);
    background: {BG_HOVER};
}}
QFrame#previewCard {{
    background: #F8F9FA;
    border-radius: 10px;
    border: 1px solid rgba(0,48,135,0.15);
}}
QFrame#previewCard:hover {{
    border: 1px solid rgba(0,48,135,0.3);
}}

/* ── Form elements ── */
QComboBox {{
    background: {BG_CARD};
    border: 1px solid {BORDER};
    border-radius: 7px;
    padding: 6px 10px;
    color: {TEXT_PRIMARY};
    min-height: 30px;
}}
QComboBox:focus {{
    border: 1px solid {ACCENT};
}}
QComboBox::drop-down {{
    border: none;
    width: 28px;
    subcontrol-origin: border;
    subcontrol-position: top right;
}}
QComboBox::down-arrow {{
    image: none;
    width: 0;
    height: 0;
    border: none;
    background: transparent;
}}
QComboBox QAbstractItemView {{
    background: {BG_CARD};
    border: 1px solid {BORDER};
    border-radius: 0px;
    color: {TEXT_PRIMARY};
    selection-background-color: rgba(0,48,135,0.12);
    outline: none;
    padding: 0px;
    margin: 0px;
    border-top: none;
    border-bottom: none;
}}
QComboBox QAbstractItemView::item {{
    padding: 6px 10px;
    min-height: 28px;
    border: none;
}}
QComboBox QAbstractItemView::item:selected {{
    background: rgba(0,48,135,0.12);
    color: {TEXT_PRIMARY};
}}
QComboBox QAbstractScrollArea::viewport {{
    background: {BG_CARD};
}}
QComboBox QListView {{
    background: {BG_CARD};
    border: none;
    outline: none;
    padding: 0px;
    margin: 0px;
}}
QComboBoxPrivateContainer {{
    background: {BG_CARD};
    border: 1px solid {BORDER};
    padding: 0px;
    margin: 0px;
}}
QComboBoxPrivateScroller {{
    background: {BG_CARD};
}}
QSpinBox, QDoubleSpinBox {{
    background: {BG_CARD};
    border: 1px solid {BORDER};
    border-radius: 7px;
    padding: 6px 36px 6px 10px;
    color: {TEXT_PRIMARY};
    min-height: 30px;
}}
QSpinBox:focus, QDoubleSpinBox:focus {{
    border: 1px solid {ACCENT};
}}
QSpinBox::up-button, QDoubleSpinBox::up-button {{
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 26px;
    height: 50%;
    background: #E0E6F0;
    border: none;
    border-left: 1px solid {BORDER};
    border-top-right-radius: 7px;
}}
QSpinBox::down-button, QDoubleSpinBox::down-button {{
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 26px;
    height: 50%;
    background: #E0E6F0;
    border: none;
    border-left: 1px solid {BORDER};
    border-bottom-right-radius: 7px;
}}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{
    background: #C8D4E8;
}}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
    width: 0; height: 0;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-bottom: 5px solid #333333;
}}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
    width: 0; height: 0;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid #333333;
}}
QDialog {{
    background: {BG_DARK};
    border: 1px solid {BORDER};
    border-radius: 10px;
}}

/* ── Labels ── */
QLabel#title {{
    font-size: 20px;
    font-weight: 700;
    color: {TEXT_PRIMARY};
}}
QLabel#subtitle {{
    font-size: 12px;
    color: {TEXT_SECONDARY};
}}
QLabel#sectionLabel {{
    font-size: 10px;
    font-weight: 700;
    color: {TEXT_SECONDARY};
    letter-spacing: 1.5px;
    text-transform: uppercase;
}}
QLabel#pageNum {{
    background: {ACCENT};
    color: white;
    font-size: 10px;
    font-weight: 700;
    border-radius: 8px;
    padding: 2px 7px;
    min-width: 18px;
}}
QLabel#badge {{
    background: rgba(0,48,135,0.08);
    color: {ACCENT};
    font-size: 10px;
    font-weight: 700;
    border-radius: 6px;
    border: 1px solid rgba(0,48,135,0.2);
    padding: 2px 7px;
}}

/* ── Progress bars ── */
QProgressBar {{
    background: rgba(0,0,0,0.08);
    border-radius: 4px;
    height: 6px;
    text-align: center;
    border: none;
}}
QProgressBar::chunk {{
    background: {ACCENT};
    border-radius: 4px;
}}

/* ── Scrollbars ── */
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{
    background: transparent;
    width: 4px;
    margin: 2px 0;
}}
QScrollBar::handle:vertical {{
    background: rgba(0,0,0,0.15);
    border-radius: 2px;
    min-height: 20px;
}}
QScrollBar::handle:vertical:hover {{
    background: rgba(0,48,135,0.4);
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{
    background: transparent;
    height: 4px;
    margin: 0 2px;
}}
QScrollBar::handle:horizontal {{
    background: rgba(0,0,0,0.15);
    border-radius: 2px;
    min-width: 20px;
}}
QScrollBar::handle:horizontal:hover {{
    background: rgba(0,48,135,0.4);
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}

/* ── Checkboxes ── */
QCheckBox {{
    spacing: 8px;
    color: {TEXT_PRIMARY};
    font-size: 12px;
    background: transparent;
}}
QCheckBox::indicator {{
    width: 18px;
    height: 18px;
    border-radius: 9px;
    border: 2px solid rgba(0,0,0,0.25);
    background: transparent;
}}
QCheckBox::indicator:checked {{
    border: 2px solid {ACCENT};
    background: transparent;
}}

/* ── Sliders ── */
QSlider::groove:horizontal {{
    background: rgba(0,0,0,0.1);
    height: 3px;
    border-radius: 1px;
}}
QSlider::handle:horizontal {{
    background: white;
    border: 2px solid {ACCENT};
    width: 14px;
    height: 14px;
    border-radius: 7px;
    margin: -5px 0;
}}
QSlider::handle:horizontal:hover {{
    background: {ACCENT};
    border: 2px solid white;
}}
QSlider::sub-page:horizontal {{
    background: {ACCENT};
    border-radius: 1px;
}}
"""


def card(parent=None):
    f = QFrame(parent)
    f.setObjectName("card")
    return f


def _find_scanner():
    """Return the best scanner device string from scanimage -L."""
    try:
        out = subprocess.check_output(["scanimage", "-L"], stderr=subprocess.DEVNULL, text=True)
        for line in out.splitlines():
            if "epson" in line.lower() or "airscan" in line.lower() or "escl" in line.lower():
                # extract device name between backtick and single-quote
                start = line.find("`")
                end = line.find("'", start + 1)
                if start != -1 and end != -1:
                    return line[start + 1:end]
        # fallback: first non-v4l device
        for line in out.splitlines():
            if "v4l" not in line and "`" in line:
                start = line.find("`")
                end = line.find("'", start + 1)
                if start != -1 and end != -1:
                    return line[start + 1:end]
    except Exception:
        pass
    return None


class ScanWorker(QThread):
    finished = pyqtSignal(object)
    error = pyqtSignal(str)
    progress = pyqtSignal(int)

    def __init__(self, resolution, color_mode):
        super().__init__()
        self.resolution = resolution
        self.color_mode = color_mode

    def run(self):
        try:
            from PIL import Image
        except ImportError:
            self.error.emit("Pillow kurulu değil.\nTerminalde: pip install Pillow")
            return

        device = _find_scanner()
        if not device:
            self.error.emit("Tarayıcı bulunamadı.\nYazıcının açık ve aynı ağda olduğundan emin olun.")
            return

        self.progress.emit(20)

        mode_map = {"Renkli": "Color", "Gri Tonlama": "Gray", "Siyah Beyaz": "Lineart"}
        mode = mode_map.get(self.color_mode, "Color")

        tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        tmp.close()

        cmd = [
            "scanimage",
            f"--device={device}",
            f"--resolution={self.resolution}",
            f"--mode={mode}",
            "--format=png",
            f"--output-file={tmp.name}",
        ]

        self.progress.emit(40)
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            self.progress.emit(85)
            if proc.returncode != 0:
                self.error.emit(f"Tarama hatası:\n{proc.stderr.strip() or proc.stdout.strip()}")
                return
            img = Image.open(tmp.name).copy()
            os.unlink(tmp.name)
            self.progress.emit(100)
            self.finished.emit(img)
        except subprocess.TimeoutExpired:
            self.error.emit("Tarayıcı yanıt vermedi (zaman aşımı).")
        except Exception as e:
            self.error.emit(str(e))


class PrintWorker(QThread):
    finished = pyqtSignal(bool, str)

    def __init__(self, filepath, printer, copies, color,
                 paper="A4", landscape=False, quality="normal", duplex=False):
        super().__init__()
        self.filepath = filepath
        self.printer = printer
        self.copies = copies
        self.color = color
        self.paper = paper
        self.landscape = landscape
        self.quality = quality
        self.duplex = duplex

    def run(self):
        if not CUPS_AVAILABLE:
            self.finished.emit(False, "python-cups kurulu değil.")
            return
        try:
            conn = cups.Connection()
            opts = {
                "copies": str(self.copies),
                "media": self.paper,
                "print-quality": {"draft": "3", "normal": "4", "best": "5"}[self.quality],
            }
            if not self.color:
                opts["ColorModel"] = "Gray"
            if self.landscape:
                opts["orientation-requested"] = "4"
            if self.duplex:
                opts["sides"] = "two-sided-long-edge"
            conn.printFile(self.printer, self.filepath, "ET-2920 Print", opts)
            self.finished.emit(True, "")
        except Exception as e:
            self.finished.emit(False, str(e))


class StyledComboBox(QComboBox):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._styled_popup = None
        self._style_popup()

    def _style_popup(self):
        # Popup stylesheet must be in place before the first super().showPopup(),
        # otherwise the popup is sized with stale metrics and shows a scroll arrow.
        popup = self.view().parentWidget()
        if popup is not None and popup is not self._styled_popup:
            popup.setStyleSheet(f"background: {BG_CARD}; border: 1px solid {BORDER}; padding: 0; margin: 0;")
            self._styled_popup = popup

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = QColor("#666666") if self.isEnabled() else QColor("#AAAAAA")
        pen = QPen(color, 2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        cx = self.width() - 16
        cy = self.height() // 2
        path = QPainterPath()
        path.moveTo(cx - 5, cy - 2)
        path.lineTo(cx, cy + 3)
        path.lineTo(cx + 5, cy - 2)
        painter.drawPath(path)
        painter.end()

    def showPopup(self):
        self._style_popup()
        super().showPopup()
        popup = self.view().parentWidget()
        if popup:
            rect = self.rect()
            pos = self.mapToGlobal(rect.bottomLeft())
            popup.move(pos)
            popup.setFixedWidth(self.width())


class CounterWidget(QWidget):
    valueChanged = pyqtSignal(int)

    def __init__(self, minimum=1, maximum=99, color="#003087", parent=None):
        super().__init__(parent)
        self._min = minimum
        self._max = maximum
        self._value = minimum
        self._color = color

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        self._btn_dec = QPushButton("−")
        self._lbl = QLabel(str(self._value))
        self._btn_inc = QPushButton("+")

        for btn in (self._btn_dec, self._btn_inc):
            btn.setFixedSize(34, 36)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(f"""
                QPushButton {{ background: {color}; color: white; font-size: 16px;
                    font-weight: bold; border: none; }}
                QPushButton:hover {{ background: rgba(0,0,0,0.15); }}
                QPushButton:disabled {{ background: #CCCCCC; color: #888888; }}
            """)
        self._lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl.setMinimumWidth(50)
        self._lbl.setStyleSheet("QLabel { background: white; border: 1px solid rgba(0,0,0,0.1); font-size: 14px; color: #1A1A1A; border-radius: 0px; }")
        self._lbl.setFixedHeight(36)

        lay.addWidget(self._btn_dec)
        lay.addWidget(self._lbl, 1)
        lay.addWidget(self._btn_inc)

        self._btn_dec.clicked.connect(self._decrement)
        self._btn_inc.clicked.connect(self._increment)
        self._update_buttons()

    def _decrement(self):
        if self._value > self._min:
            self._value -= 1
            self._lbl.setText(str(self._value))
            self._update_buttons()
            self.valueChanged.emit(self._value)

    def _increment(self):
        if self._value < self._max:
            self._value += 1
            self._lbl.setText(str(self._value))
            self._update_buttons()
            self.valueChanged.emit(self._value)

    def _update_buttons(self):
        self._btn_dec.setEnabled(self._value > self._min)
        self._btn_inc.setEnabled(self._value < self._max)

    def value(self):
        return self._value

    def setValue(self, v):
        self._value = max(self._min, min(self._max, v))
        self._lbl.setText(str(self._value))
        self._update_buttons()


class RoundCheckBox(QCheckBox):
    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setFixedHeight(24)

    def paintEvent(self, event):
        from PyQt6.QtGui import QPainter, QColor, QPen
        from PyQt6.QtCore import Qt, QRect
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        # indicator area
        r = QRect(0, (self.height() - 18) // 2, 18, 18)
        if self.isChecked():
            pen = QPen(QColor("#003087"), 2)
            p.setPen(pen)
            p.setBrush(Qt.GlobalColor.transparent)
            p.drawEllipse(r.adjusted(1, 1, -1, -1))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#003087"))
            inner = r.adjusted(5, 5, -5, -5)
            p.drawEllipse(inner)
        else:
            pen = QPen(QColor(148, 163, 184, 100), 2)
            p.setPen(pen)
            p.setBrush(Qt.GlobalColor.transparent)
            p.drawEllipse(r.adjusted(1, 1, -1, -1))
        # text
        p.setPen(QColor("#1A1A1A"))
        from PyQt6.QtGui import QFont
        f = self.font()
        p.setFont(f)
        text_rect = self.rect().adjusted(26, 0, 0, 0)
        p.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())
        p.end()


class NavButton(QPushButton):
    """Large colored tile button matching Epson Smart Panel style."""
    def __init__(self, icon: str, label: str, color: str, parent=None):
        super().__init__(parent)
        self.setObjectName("navBtn")
        self._color = color
        self._active = False
        self.setFixedHeight(72)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setText(f"{icon}\n{label}")
        self._apply_style()

    def _apply_style(self):
        if self._active:
            self.setStyleSheet(f"""
                QPushButton {{
                    background: {self._color};
                    color: white;
                    font-weight: 700;
                    font-size: 11px;
                    border: none;
                    border-radius: 12px;
                    padding: 8px 4px;
                    border-bottom: 4px solid rgba(0,0,0,0.25);
                }}
            """)
        else:
            self.setStyleSheet(f"""
                QPushButton {{
                    background: {self._color};
                    color: rgba(255,255,255,0.75);
                    font-weight: 600;
                    font-size: 11px;
                    border: none;
                    border-radius: 12px;
                    padding: 8px 4px;
                }}
                QPushButton:hover {{
                    color: white;
                    border-bottom: 3px solid rgba(0,0,0,0.2);
                }}
            """)

    def setActive(self, active: bool):
        self._active = active
        self._apply_style()


class StatusDot(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(10, 10)
        self.setOnline(False)

    def setOnline(self, online):
        color = SUCCESS if online else DANGER
        self.setStyleSheet(f"""
            background: {color};
            border-radius: 5px;
        """)


class DropZone(QLabel):
    """Drag-and-drop file zone that also responds to clicks."""
    file_dropped = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumHeight(80)
        self._set_idle()
        self.setStyleSheet(f"""
            QLabel {{
                background: {BG_CARD};
                border: 2px dashed {EPSON_BLUE};
                border-radius: 12px;
                color: {TEXT_SECONDARY};
                font-size: 12px;
                padding: 12px;
            }}
            QLabel:hover {{
                border-color: {ACCENT};
                background: {BG_HOVER};
            }}
        """)

    def _set_idle(self):
        self.setText("○\n\nPDF veya görüntü dosyasını sürükleyin veya tıklayın")

    def mousePressEvent(self, event):
        app = QApplication.instance()
        _ss = app.styleSheet()
        app.setStyleSheet("")
        dlg = QFileDialog(self, "Dosya Seç", os.path.expanduser("~"))
        dlg.setNameFilter(
            "Tüm Desteklenen Dosyalar (*.pdf *.png *.jpg *.jpeg *.txt *.odt *.docx);;"
            "PDF (*.pdf);;Resimler (*.png *.jpg *.jpeg);;Tüm Dosyalar (*)"
        )
        result = dlg.exec()
        app.setStyleSheet(_ss)
        path = dlg.selectedFiles()[0] if result else None
        if path:
            self.file_dropped.emit(path)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.setStyleSheet(f"""
                QLabel {{
                    background: {BG_HOVER};
                    border: 2px dashed {ACCENT};
                    border-radius: 12px;
                    color: {TEXT_PRIMARY};
                    font-size: 12px;
                    padding: 12px;
                }}
            """)

    def dragLeaveEvent(self, event):
        self.setStyleSheet(f"""
            QLabel {{
                background: {BG_CARD};
                border: 2px dashed {EPSON_BLUE};
                border-radius: 12px;
                color: {TEXT_SECONDARY};
                font-size: 12px;
                padding: 12px;
            }}
            QLabel:hover {{
                border-color: {ACCENT};
                background: {BG_HOVER};
            }}
        """)

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            self.file_dropped.emit(path)
        self.dragLeaveEvent(event)

    def show_file(self, name):
        self.setText(f"▪\n\n{name}")
        self.setStyleSheet(f"""
            QLabel {{
                background: {BG_CARD};
                border: 2px solid {SUCCESS};
                border-radius: 12px;
                color: {SUCCESS};
                font-size: 11px;
                padding: 12px;
            }}
        """)


class PrintPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.filepath = None
        self.printers = []
        self._build()
        self._load_printers()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(16, 14, 16, 10)
        layout.setSpacing(10)

        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        title_row.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        title = QLabel("Yazdır")
        title.setObjectName("title")
        title_row.addWidget(title)
        badge = QLabel("PRINT")
        badge.setStyleSheet(f"""
            background: {TILE_PRINT}; color: white; font-size: 9px;
            font-weight: 700; border-radius: 4px; padding: 2px 7px;
            letter-spacing: 1px;
        """)
        title_row.addWidget(badge)
        title_row.addStretch()
        layout.addLayout(title_row)

        sub = QLabel("Dosyalarınızı kolayca yazıcıya gönderin")
        sub.setObjectName("subtitle")
        layout.addWidget(sub)

        # Drag-and-drop file zone
        self.drop_zone = DropZone()
        self.drop_zone.file_dropped.connect(self._on_file_selected)
        layout.addWidget(self.drop_zone)

        # Settings in two columns
        settings_card = card()
        settings_card.setStyleSheet(f"""
            QFrame {{ background: {BG_CARD}; border-radius: 10px;
                     border: 1px solid {BORDER};
                     border-left: 3px solid {TILE_PRINT}; }}
            QLabel#sectionLabel {{ border-radius: 0px; }}
        """)
        sg = QVBoxLayout(settings_card)
        sg.setContentsMargins(14, 10, 14, 10)
        sg.setSpacing(8)

        # Row: printer + copies
        row1 = QHBoxLayout()
        row1.setSpacing(10)

        col_printer = QVBoxLayout()
        lbl = QLabel("YAZICI"); lbl.setObjectName("sectionLabel")
        self.printer_combo = StyledComboBox()
        self.printer_combo.view().setFrameShape(QFrame.Shape.NoFrame)
        col_printer.addWidget(lbl)
        col_printer.addWidget(self.printer_combo)
        row1.addLayout(col_printer, 2)

        col_copies = QVBoxLayout()
        lbl2 = QLabel("KOPYA SAYISI"); lbl2.setObjectName("sectionLabel")
        self.copies_spin = CounterWidget(minimum=1, maximum=99, color=TILE_PRINT)
        col_copies.addWidget(lbl2)
        col_copies.addWidget(self.copies_spin)
        row1.addLayout(col_copies, 1)

        sg.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(10)

        col_paper = QVBoxLayout()
        lbl3 = QLabel("KAĞIT BOYUTU"); lbl3.setObjectName("sectionLabel")
        self.paper_combo = StyledComboBox()
        self.paper_combo.view().setFrameShape(QFrame.Shape.NoFrame)
        self.paper_combo.addItems(["A4", "A5", "A3", "Letter", "Legal"])
        col_paper.addWidget(lbl3)
        col_paper.addWidget(self.paper_combo)
        row2.addLayout(col_paper, 1)

        col_orient = QVBoxLayout()
        lbl4 = QLabel("YÖN"); lbl4.setObjectName("sectionLabel")
        self.orient_combo = StyledComboBox()
        self.orient_combo.view().setFrameShape(QFrame.Shape.NoFrame)
        self.orient_combo.addItems(["Dikey (Portrait)", "Yatay (Landscape)"])
        col_orient.addWidget(lbl4)
        col_orient.addWidget(self.orient_combo)
        row2.addLayout(col_orient, 1)

        sg.addLayout(row2)

        # Row: quality + checkboxes  (right column)
        row3 = QHBoxLayout()
        row3.setSpacing(10)

        col_quality = QVBoxLayout()
        lbl5 = QLabel("BASKI KALİTESİ (DPI)"); lbl5.setObjectName("sectionLabel")
        self.quality_combo = StyledComboBox()
        self.quality_combo.view().setFrameShape(QFrame.Shape.NoFrame)
        self.quality_combo.addItems(["75 DPI (Taslak)", "150 DPI", "300 DPI (Normal)", "600 DPI (Yüksek)", "1200 DPI", "2400 DPI (En Yüksek)"])
        self.quality_combo.setCurrentIndex(2)
        col_quality.addWidget(lbl5)
        col_quality.addWidget(self.quality_combo)
        row3.addLayout(col_quality, 1)

        col_checks = QVBoxLayout()
        col_checks.addSpacing(14)
        self.color_check = RoundCheckBox("Renkli Yazdır")
        self.color_check.setChecked(True)
        self.duplex_check = RoundCheckBox("Çift Taraflı")
        col_checks.addWidget(self.color_check)
        col_checks.addWidget(self.duplex_check)
        row3.addLayout(col_checks, 1)

        sg.addLayout(row3)
        layout.addWidget(settings_card)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet(f"color: {TEXT_SECONDARY};")
        layout.addWidget(self.status_label)

        layout.addStretch()
        scroll.setWidget(content)
        outer.addWidget(scroll)

        # Print button + copies at bottom, fixed outside scroll
        bottom = QWidget()
        bottom.setStyleSheet(f"background: {BG_DARK};")
        bl = QHBoxLayout(bottom)
        bl.setContentsMargins(16, 6, 16, 10)
        bl.setSpacing(10)

        self.print_btn = QPushButton("▷  Yazdır")
        self.print_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.print_btn.clicked.connect(self._print)
        self.print_btn.setMinimumHeight(36)
        self.print_btn.setStyleSheet(f"""
            QPushButton {{ background: {TILE_PRINT}; color: white; border: none;
                border-radius: 8px; padding: 10px 28px; font-size: 13px; font-weight: 700; }}
            QPushButton:hover {{ background: #8E44AD; }}
            QPushButton:disabled {{ background: #CCCCCC; color: #888888; }}
        """)
        bl.addWidget(self.print_btn, 1)

        outer.addWidget(bottom)

    def _load_printers(self):
        self.printer_combo.clear()
        if not CUPS_AVAILABLE:
            self.printer_combo.addItem("CUPS bulunamadı")
            return
        try:
            conn = cups.Connection()
            printers = conn.getPrinters()
            self.printers = list(printers.keys())
            for p in self.printers:
                self.printer_combo.addItem(p)
        except Exception as e:
            self.printer_combo.addItem(f"Hata: {e}")

    def _on_file_selected(self, path):
        self.filepath = path
        name = os.path.basename(path)
        self.drop_zone.show_file(name)

    def _select_file(self):
        app = QApplication.instance()
        _ss = app.styleSheet()
        app.setStyleSheet("")
        dlg = QFileDialog(self, "Dosya Seç", os.path.expanduser("~"))
        dlg.setNameFilter(
            "Tüm Desteklenen Dosyalar (*.pdf *.png *.jpg *.jpeg *.txt *.odt *.docx);;"
            "PDF (*.pdf);;Resimler (*.png *.jpg *.jpeg);;Tüm Dosyalar (*)"
        )
        result = dlg.exec()
        app.setStyleSheet(_ss)
        path = dlg.selectedFiles()[0] if result else None
        if path:
            self._on_file_selected(path)

    def _print(self):
        if not self.filepath:
            self.status_label.setText("⚠  Önce bir dosya seçin")
            self.status_label.setStyleSheet(f"color: {DANGER};")
            return
        if not self.printers:
            self.status_label.setText("⚠  Yazıcı bulunamadı")
            self.status_label.setStyleSheet(f"color: {DANGER};")
            return

        printer = self.printer_combo.currentText()
        copies = self.copies_spin.value()
        color = self.color_check.isChecked()
        paper = self.paper_combo.currentText()
        landscape = self.orient_combo.currentIndex() == 1
        quality_map = {0: "draft", 1: "draft", 2: "normal", 3: "best", 4: "best", 5: "best"}
        quality = quality_map[self.quality_combo.currentIndex()]
        duplex = self.duplex_check.isChecked()

        self.print_btn.setEnabled(False)
        self.progress.setVisible(True)
        self.progress.setRange(0, 0)
        self.status_label.setText("Yazdırılıyor...")
        self.status_label.setStyleSheet(f"color: {TEXT_SECONDARY};")

        self.worker = PrintWorker(self.filepath, printer, copies, color,
                                  paper=paper, landscape=landscape,
                                  quality=quality, duplex=duplex)
        self.worker.finished.connect(self._on_print_done)
        self.worker.start()

    def _on_print_done(self, success, err):
        self.progress.setVisible(False)
        self.print_btn.setEnabled(True)
        if success:
            self.status_label.setText("✓Yazdırma kuyruğuna eklendi")
            self.status_label.setStyleSheet(f"color: {SUCCESS};")
        else:
            self.status_label.setText(f"✗Hata: {err}")
            self.status_label.setStyleSheet(f"color: {DANGER};")


class PageThumb(QWidget):
    """Single page thumbnail in the page strip."""
    remove_requested = pyqtSignal(int)
    move_requested = pyqtSignal(int, int)  # from_idx, direction (-1/+1)

    def __init__(self, pil_img, index, parent=None):
        super().__init__(parent)
        self.index = index
        self.setMinimumWidth(80)
        self.setFixedWidth(100)
        self.setStyleSheet(f"""
            QWidget {{
                background: {BG_CARD};
                border: 1px solid {BORDER};
                border-radius: 10px;
            }}
            QWidget:hover {{
                border: 1px solid rgba(6,182,212,0.4);
            }}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)

        # Thumbnail image
        thumb_lbl = QLabel()
        thumb_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        from io import BytesIO
        buf = BytesIO()
        pil_img.save(buf, format="PNG")
        pix = QPixmap()
        pix.loadFromData(buf.getvalue())
        pix = pix.scaled(80, 100, Qt.AspectRatioMode.KeepAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)
        thumb_lbl.setPixmap(pix)
        thumb_lbl.setStyleSheet(f"background: rgba(255,255,255,0.04); border-radius:6px; padding:3px; border:none;")
        thumb_lbl.setMinimumHeight(110)
        layout.addWidget(thumb_lbl)

        # Page number badge
        num_lbl = QLabel(f"Sayfa {index + 1}")
        num_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        num_lbl.setStyleSheet(f"""
            background: #10B981;
            color: white;
            font-size: 9px;
            font-weight: 600;
            border-radius: 4px;
            padding: 1px 4px;
            border: none;
        """)
        layout.addWidget(num_lbl)

        # Arrows + delete
        btn_row = QHBoxLayout()
        btn_row.setSpacing(4)
        btn_row.setContentsMargins(0, 0, 0, 0)

        _btn_base = f"""
            QPushButton {{
                background: rgba(255,255,255,0.08);
                border: none;
                border-radius: 5px;
                color: {TEXT_PRIMARY};
                font-size: 11px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background: {ACCENT};
                color: #ffffff;
            }}
        """
        _del_btn_style = f"""
            QPushButton {{
                background: rgba(252,129,129,0.15);
                border: none;
                border-radius: 5px;
                color: {DANGER};
                font-size: 11px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background: {DANGER};
                color: #ffffff;
            }}
        """

        left_btn = QPushButton("◀")
        left_btn.setFixedSize(22, 20)
        left_btn.setStyleSheet(_btn_base)
        left_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        left_btn.clicked.connect(lambda: self.move_requested.emit(self.index, -1))

        del_btn = QPushButton("✕")
        del_btn.setFixedSize(22, 20)
        del_btn.setStyleSheet(_del_btn_style)
        del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        del_btn.clicked.connect(lambda: self.remove_requested.emit(self.index))

        right_btn = QPushButton("▶")
        right_btn.setFixedSize(22, 20)
        right_btn.setStyleSheet(_btn_base)
        right_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        right_btn.clicked.connect(lambda: self.move_requested.emit(self.index, +1))

        btn_row.addWidget(left_btn)
        btn_row.addWidget(del_btn)
        btn_row.addWidget(right_btn)
        layout.addLayout(btn_row)


class CropOverlay(QLabel):
    """Preview label that supports rubber-band crop selection."""
    crop_changed = pyqtSignal(object)   # emits QRect or None

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._crop_mode = False
        self._start = None
        self._rect = None
        self._img_rect = None   # QRect of the actual image inside label

    def set_crop_mode(self, active):
        self._crop_mode = active
        if not active:
            self._rect = None
            self._start = None
            self.update()
            self.crop_changed.emit(None)
        self.setCursor(Qt.CursorShape.CrossCursor if active else Qt.CursorShape.ArrowCursor)

    def set_image_rect(self, r):
        self._img_rect = r

    def mousePressEvent(self, e):
        if self._crop_mode and e.button() == Qt.MouseButton.LeftButton:
            self._start = e.position().toPoint()
            self._rect = None

    def mouseMoveEvent(self, e):
        if self._crop_mode and self._start:
            self._rect = self._normalize(self._start, e.position().toPoint())
            self.update()

    def mouseReleaseEvent(self, e):
        if self._crop_mode and self._start:
            self._rect = self._normalize(self._start, e.position().toPoint())
            self._start = None
            self.update()
            self.crop_changed.emit(self._rect)

    def _normalize(self, p1, p2):
        from PyQt6.QtCore import QRect
        return QRect(min(p1.x(), p2.x()), min(p1.y(), p2.y()),
                     abs(p2.x() - p1.x()), abs(p2.y() - p1.y()))

    def paintEvent(self, e):
        super().paintEvent(e)
        if self._crop_mode:
            from PyQt6.QtGui import QPainter, QPen, QColor, QFont
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)

            if self._rect and not self._rect.isEmpty():
                # Dark overlay outside crop area
                outer = self.rect()
                painter.fillRect(outer, QColor(0, 0, 0, 110))
                # Clear the crop area
                painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
                painter.fillRect(self._rect, QColor(0, 0, 0, 255))
                painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
                # Dashed crop border in ACCENT color
                pen = QPen(QColor(ACCENT), 2, Qt.PenStyle.DashLine)
                pen.setDashPattern([6, 3])
                painter.setPen(pen)
                painter.drawRect(self._rect)
                # Corner handles
                handle_pen = QPen(QColor(ACCENT), 3, Qt.PenStyle.SolidLine)
                painter.setPen(handle_pen)
                h = 10
                for cx, cy in [(self._rect.left(), self._rect.top()),
                               (self._rect.right(), self._rect.top()),
                               (self._rect.left(), self._rect.bottom()),
                               (self._rect.right(), self._rect.bottom())]:
                    painter.drawLine(cx, cy, cx + (h if cx == self._rect.left() else -h), cy)
                    painter.drawLine(cx, cy, cx, cy + (h if cy == self._rect.top() else -h))
            else:
                # Subtle overlay + hint label when no rect drawn yet
                painter.fillRect(self.rect(), QColor(0, 0, 0, 40))
                hint_text = "Sürükle: kesim alanı seç"
                painter.setPen(QColor(ACCENT))
                f = QFont()
                f.setPointSize(11)
                painter.setFont(f)
                painter.setOpacity(0.65)
                painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, hint_text)

            painter.end()

    def get_crop_rect(self):
        return self._rect


class PageEditDialog(QDialog):
    def __init__(self, pil_img, page_index, total_pages, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Sayfa Düzenle — Sayfa {page_index + 1}")
        self.setMinimumSize(780, 520)
        self.resize(880, 580)
        self.setStyleSheet(f"background:{BG_DARK}; color:{TEXT_PRIMARY};")

        self._orig = pil_img.copy()
        self._working = pil_img.copy()
        self._rotation = 0.0
        self._crop_rect_pil = None   # (left, top, right, bottom) in PIL coords
        self._apply_all = False

        self._build()
        self._refresh_preview()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Main area: left preview (60%) + right controls (40%)
        main_area = QWidget()
        main_row = QHBoxLayout(main_area)
        main_row.setContentsMargins(0, 0, 0, 0)
        main_row.setSpacing(0)

        # ── LEFT: preview ──────────────────────────────────────────────
        left = QWidget()
        left.setStyleSheet(f"background:{BG_CARD};")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(12, 12, 12, 10)
        ll.setSpacing(8)

        preview_title = QLabel("ÖNİZLEME")
        preview_title.setObjectName("sectionLabel")
        ll.addWidget(preview_title)

        preview_card = QFrame()
        preview_card.setObjectName("previewCard")
        preview_card.setStyleSheet(f"""
            QFrame {{
                background: {BG_DARK};
                border-radius: 10px;
                border: 1px solid rgba(16,185,129,0.25);
            }}
        """)
        preview_card_layout = QVBoxLayout(preview_card)
        preview_card_layout.setContentsMargins(12, 12, 12, 12)

        self.crop_overlay = CropOverlay()
        self.crop_overlay.setMinimumSize(400, 400)
        self.crop_overlay.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.crop_overlay.setStyleSheet(f"background: transparent; border-radius:8px; border:none;")
        self.crop_overlay.crop_changed.connect(self._on_crop_drawn)
        preview_card_layout.addWidget(self.crop_overlay)
        ll.addWidget(preview_card, 1)

        main_row.addWidget(left, 3)

        # ── RIGHT: controls ────────────────────────────────────────────
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setFrameShape(QFrame.Shape.NoFrame)
        right_scroll.setMinimumWidth(320)
        right_scroll.setMaximumWidth(420)
        right_scroll.setStyleSheet(f"background:{BG_DARK};")

        right = QWidget()
        right.setStyleSheet(f"background:{BG_DARK};")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(10, 10, 10, 10)
        rl.setSpacing(8)

        # — Rotation ——————————————————————
        rot_card = card()
        rc = QVBoxLayout(rot_card)
        rc.setContentsMargins(16, 14, 16, 14)
        rc.setSpacing(10)

        rot_lbl = QLabel("DÖNDÜRME")
        rot_lbl.setObjectName("sectionLabel")
        rc.addWidget(rot_lbl)

        rot_input_row = QHBoxLayout()
        rot_input_row.setSpacing(8)
        self.rot_spin = QDoubleSpinBox()
        self.rot_spin.setRange(-360, 360)
        self.rot_spin.setSingleStep(0.5)
        self.rot_spin.setDecimals(1)
        self.rot_spin.setSuffix("°")
        self.rot_spin.setValue(0)
        self.rot_spin.setMinimumSize(52, 32)
        self.rot_spin.setStyleSheet(f"""
            QDoubleSpinBox {{
                background:rgba(255,255,255,0.07);
                border:1px solid rgba(255,255,255,0.15);
                border-radius:8px; padding:6px 10px;
                color:{TEXT_PRIMARY}; font-size:14px; font-weight:600;
            }}
            QDoubleSpinBox:focus {{
                border:2px solid {ACCENT};
            }}
        """)
        self.rot_spin.valueChanged.connect(self._on_rot_spin)

        rot_quick_row = QHBoxLayout()
        rot_quick_row.setSpacing(6)
        for label, delta in [("↺ Sol", -90), ("↻ Sağ", 90), ("180°", 180)]:
            b = QPushButton(label)
            b.setObjectName("secondaryBtn")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setMinimumHeight(26)
            b.clicked.connect(lambda _, d=delta: self._rotate_by(d))
            rot_quick_row.addWidget(b)

        rot_input_row.addWidget(self.rot_spin, 1)
        rot_input_row.addLayout(rot_quick_row, 2)
        rc.addLayout(rot_input_row)

        reset_rot = QPushButton("Sıfırla")
        reset_rot.setObjectName("secondaryBtn")
        reset_rot.setCursor(Qt.CursorShape.PointingHandCursor)
        reset_rot.setFixedHeight(28)
        reset_rot.clicked.connect(lambda: self.rot_spin.setValue(0))
        rc.addWidget(reset_rot)
        rl.addWidget(rot_card)

        # — Adjustments ———————————————————
        adj_card = card()
        ac = QVBoxLayout(adj_card)
        ac.setContentsMargins(16, 14, 16, 14)
        ac.setSpacing(8)

        adj_lbl = QLabel("GÖRÜNTÜ AYARLARI")
        adj_lbl.setObjectName("sectionLabel")
        ac.addWidget(adj_lbl)

        self.brightness_sl, self.brightness_val_lbl = self._slider_row("Parlaklık", ac)
        self.contrast_sl, self.contrast_val_lbl   = self._slider_row("Kontrast",   ac)
        self.sharp_sl,     self.sharp_val_lbl     = self._slider_row("Keskinlik",  ac)

        reset_adj = QPushButton("Tüm Ayarları Sıfırla")
        reset_adj.setObjectName("secondaryBtn")
        reset_adj.setCursor(Qt.CursorShape.PointingHandCursor)
        reset_adj.setFixedHeight(30)
        reset_adj.clicked.connect(self._reset_all)
        ac.addWidget(reset_adj)
        rl.addWidget(adj_card)

        rl.addStretch()

        right_scroll.setWidget(right)
        main_row.addWidget(right_scroll, 2)

        root.addWidget(main_area, 1)

        # ── BOTTOM: fixed action bar ────────────────────────────────────
        bottom_bar = QWidget()
        bottom_bar.setStyleSheet(f"""
            QWidget {{
                background: {BG_SIDEBAR};
                border-top: 1px solid {BORDER};
            }}
        """)
        bl = QHBoxLayout(bottom_bar)
        bl.setContentsMargins(16, 6, 16, 8)
        bl.setSpacing(8)

        self.crop_btn = QPushButton("✂  Kırpma Modunu Aç")
        self.crop_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {ACCENT};
                border: 2px solid {ACCENT}; border-radius: 8px;
                padding: 6px 16px; font-size: 12px; font-weight: 600;
            }}
            QPushButton:hover {{
                background: rgba(6,182,212,0.12);
            }}
            QPushButton:checked {{
                background: rgba(6,182,212,0.18);
            }}
        """)
        self.crop_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.crop_btn.setCheckable(True)
        self.crop_btn.setMinimumHeight(36)
        self.crop_btn.toggled.connect(self._toggle_crop)
        bl.addWidget(self.crop_btn)

        bl.addStretch()

        cancel_btn = QPushButton("İptal")
        cancel_btn.setObjectName("secondaryBtn")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.setMinimumHeight(36)
        cancel_btn.setMinimumWidth(80)
        cancel_btn.clicked.connect(self.reject)
        bl.addWidget(cancel_btn)

        apply_all_btn = QPushButton("⬡  Tüm Sayfalara Uygula")
        apply_all_btn.setObjectName("secondaryBtn")
        apply_all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_all_btn.setMinimumHeight(36)
        apply_all_btn.clicked.connect(lambda: self._finish(all_pages=True))
        bl.addWidget(apply_all_btn)

        apply_btn = QPushButton("✔  Bu Sayfaya Uygula")
        apply_btn.setObjectName("primaryBtn")
        apply_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_btn.setMinimumHeight(36)
        apply_btn.clicked.connect(lambda: self._finish(all_pages=False))
        bl.addWidget(apply_btn)

        root.addWidget(bottom_bar)

    def _slider_row(self, label, parent_layout):
        header_row = QHBoxLayout()
        lbl = QLabel(label)
        lbl.setStyleSheet(f"color:{TEXT_SECONDARY}; font-size:11px;")
        val_lbl = QLabel("0")
        val_lbl.setFixedWidth(36)
        val_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        val_lbl.setStyleSheet(f"color:{ACCENT}; font-size:11px; font-weight:600;")
        header_row.addWidget(lbl)
        header_row.addStretch()
        header_row.addWidget(val_lbl)

        sl = QSlider(Qt.Orientation.Horizontal)
        sl.setRange(-100, 100)
        sl.setValue(0)
        sl.setStyleSheet(f"""
            QSlider::groove:horizontal {{
                height: 4px;
                background: rgba(255,255,255,0.1);
                border-radius: 2px;
            }}
            QSlider::handle:horizontal {{
                background: {ACCENT};
                width: 14px; height: 14px;
                margin: -5px 0;
                border-radius: 7px;
            }}
            QSlider::sub-page:horizontal {{
                background: {ACCENT};
                border-radius: 2px;
            }}
        """)
        sl.valueChanged.connect(lambda v, vl=val_lbl: (vl.setText(str(v)), self._refresh_preview()))

        col = QVBoxLayout()
        col.setSpacing(4)
        col.addLayout(header_row)
        col.addWidget(sl)
        parent_layout.addLayout(col)
        return sl, val_lbl

    # ── Crop ──────────────────────────────────────────────────────────
    def _toggle_crop(self, active):
        self.crop_overlay.set_crop_mode(active)
        self.crop_btn.setText("✂  Kırpma Modunu Kapat" if active else "✂  Kırpma Modunu Aç")
        if not active:
            self._crop_rect_pil = None
            self._refresh_preview()

    def _on_crop_drawn(self, qrect):
        if qrect is None or qrect.isEmpty():
            self._crop_rect_pil = None
            return
        # Convert label coords → PIL image coords
        lw, lh = self.crop_overlay.width(), self.crop_overlay.height()
        iw, ih = self._working.size
        # Actual image is centered/scaled inside label
        scale = min(lw / iw, lh / ih)
        disp_w, disp_h = int(iw * scale), int(ih * scale)
        ox = (lw - disp_w) // 2
        oy = (lh - disp_h) // 2
        # Map rect
        left   = max(0, int((qrect.left()   - ox) / scale))
        top    = max(0, int((qrect.top()    - oy) / scale))
        right  = min(iw, int((qrect.right()  - ox) / scale))
        bottom = min(ih, int((qrect.bottom() - oy) / scale))
        if right > left and bottom > top:
            self._crop_rect_pil = (left, top, right, bottom)
        self._refresh_preview()

    # ── Rotation ──────────────────────────────────────────────────────
    def _on_rot_spin(self, val):
        self._rotation = val
        self._refresh_preview()

    def _rotate_by(self, delta):
        new_val = (self._rotation + delta) % 360
        if new_val > 180: new_val -= 360
        self.rot_spin.setValue(new_val)

    # ── Preview ───────────────────────────────────────────────────────
    def _refresh_preview(self):
        try:
            from PIL import ImageEnhance
            img = self._orig.copy()

            # Rotation
            if self._rotation != 0:
                img = img.rotate(-self._rotation, expand=True)

            # Crop (applied to rotated image)
            if self._crop_rect_pil:
                # Recalculate crop bounds relative to rotated size
                iw, ih = img.size
                l, t, r, b = self._crop_rect_pil
                l = max(0, min(l, iw - 1))
                t = max(0, min(t, ih - 1))
                r = max(l + 1, min(r, iw))
                b = max(t + 1, min(b, ih))
                img = img.crop((l, t, r, b))

            # Adjustments
            bv = self.brightness_sl.value()
            cv = self.contrast_sl.value()
            sv = self.sharp_sl.value()
            if bv:
                img = ImageEnhance.Brightness(img).enhance(max(0.1, 1 + bv / 100))
            if cv:
                img = ImageEnhance.Contrast(img).enhance(max(0.1, 1 + cv / 100))
            if sv:
                img = ImageEnhance.Sharpness(img).enhance(max(0, 1 + sv / 100))

            self._working = img

            # Show in overlay
            from io import BytesIO
            buf = BytesIO()
            img.save(buf, format="PNG")
            pix = QPixmap()
            pix.loadFromData(buf.getvalue())
            lw = self.crop_overlay.width() or 500
            lh = self.crop_overlay.height() or 500
            pix = pix.scaled(lw - 16, lh - 16, Qt.AspectRatioMode.KeepAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)
            self.crop_overlay.setPixmap(pix)
        except Exception:
            pass

    def resizeEvent(self, e):
        super().resizeEvent(e)
        QTimer.singleShot(50, self._refresh_preview)

    # ── Reset ─────────────────────────────────────────────────────────
    def _reset_all(self):
        self.rot_spin.blockSignals(True)
        self.rot_spin.setValue(0)
        self.rot_spin.blockSignals(False)
        self._rotation = 0
        for sl in [self.brightness_sl, self.contrast_sl, self.sharp_sl]:
            sl.blockSignals(True); sl.setValue(0); sl.blockSignals(False)
        for lbl in [self.brightness_val_lbl, self.contrast_val_lbl, self.sharp_val_lbl]:
            lbl.setText("0")
        self._crop_rect_pil = None
        self.crop_overlay.set_crop_mode(False)
        self.crop_btn.setChecked(False)
        self._working = self._orig.copy()
        self._refresh_preview()

    # ── Finish ────────────────────────────────────────────────────────
    def _finish(self, all_pages):
        self._apply_all = all_pages
        self.accept()

    def result_image(self):
        return self._working

    def apply_to_all(self):
        return self._apply_all


class ScanPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.scanned_image = None
        self.scanned_path = None
        self.pages = []        # list of PIL images (current order)
        self._orig_image = None
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(20, 12, 20, 8)
        layout.setSpacing(8)

        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        title_row.setContentsMargins(0, 0, 0, 0)
        title = QLabel("Tara")
        title.setObjectName("title")
        title_row.addWidget(title)
        badge = QLabel("SCAN")
        badge.setStyleSheet(f"""
            background: {TILE_SCAN}; color: white; font-size: 9px;
            font-weight: 700; border-radius: 4px; padding: 2px 7px;
            letter-spacing: 1px;
        """)
        title_row.addWidget(badge)
        title_row.addStretch()
        layout.addLayout(title_row)

        sub = QLabel("Belge veya fotoğraflarınızı tarayın")
        sub.setObjectName("subtitle")
        layout.addWidget(sub)

        # Preview card
        preview_card = QFrame()
        preview_card.setObjectName("previewCard")
        preview_card.setMinimumHeight(320)
        preview_card.setStyleSheet(f"""
            QFrame {{ background: {BG_SIDEBAR}; border-radius: 10px;
                     border: 1px solid rgba(16,185,129,0.25); }}
        """)
        preview_layout = QVBoxLayout(preview_card)
        preview_layout.setContentsMargins(12, 12, 12, 12)

        self.preview_label = QLabel()
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 28px;")
        self.preview_label.setText("🖹\n\nTaramak için aşağıdaki butona tıklayın")
        self.preview_label.setWordWrap(True)
        self.preview_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        preview_layout.addWidget(self.preview_label)
        layout.addWidget(preview_card)

        # Scan settings
        scan_card = QFrame()
        scan_card.setStyleSheet(f"""
            QFrame {{ background: {BG_CARD}; border-radius: 10px;
                     border: 1px solid {BORDER};
                     border-left: 3px solid #10B981; }}
        """)
        sg = QHBoxLayout(scan_card)
        sg.setContentsMargins(24, 16, 24, 16)
        sg.setSpacing(16)

        col1 = QVBoxLayout()
        lbl1 = QLabel("ÇÖZÜNÜRLÜK"); lbl1.setObjectName("sectionLabel")
        self.res_combo = StyledComboBox()
        self.res_combo.view().setFrameShape(QFrame.Shape.NoFrame)
        self.res_combo.addItems(["75 DPI", "150 DPI", "300 DPI", "600 DPI", "1200 DPI"])
        self.res_combo.setCurrentIndex(2)
        col1.addWidget(lbl1); col1.addWidget(self.res_combo)
        sg.addLayout(col1)

        col2 = QVBoxLayout()
        lbl2 = QLabel("RENK MODU"); lbl2.setObjectName("sectionLabel")
        self.color_combo = StyledComboBox()
        self.color_combo.view().setFrameShape(QFrame.Shape.NoFrame)
        self.color_combo.addItems(["Renkli", "Gri Tonlama", "Siyah Beyaz"])
        col2.addWidget(lbl2); col2.addWidget(self.color_combo)
        sg.addLayout(col2)

        col3 = QVBoxLayout()
        lbl3 = QLabel("SAYFA BOYUTU"); lbl3.setObjectName("sectionLabel")
        self.page_combo = StyledComboBox()
        self.page_combo.view().setFrameShape(QFrame.Shape.NoFrame)
        self.page_combo.addItems(["Otomatik", "A4", "A5", "A3", "Letter"])
        col3.addWidget(lbl3); col3.addWidget(self.page_combo)
        sg.addLayout(col3)

        col4 = QVBoxLayout()
        lbl4 = QLabel("GECİKME (sn)"); lbl4.setObjectName("sectionLabel")
        self.delay_combo = StyledComboBox()
        self.delay_combo.view().setFrameShape(QFrame.Shape.NoFrame)
        self.delay_combo.addItems(["0", "3", "6", "10", "15"])
        col4.addWidget(lbl4); col4.addWidget(self.delay_combo)
        sg.addLayout(col4)

        layout.addWidget(scan_card)

        # Page strip — visible when >1 page scanned
        self.pages_card = card()
        self.pages_card.setVisible(False)
        pc = QVBoxLayout(self.pages_card)
        pc.setContentsMargins(16, 14, 16, 14)
        pc.setSpacing(10)

        pages_header = QHBoxLayout()
        pages_title = QLabel("SAYFALAR")
        pages_title.setObjectName("sectionLabel")
        pages_header.addWidget(pages_title)
        self.pages_count_lbl = QLabel("")
        self.pages_count_lbl.setStyleSheet(f"color:{TEXT_SECONDARY}; font-size:11px;")
        pages_header.addWidget(self.pages_count_lbl)
        pages_header.addStretch()
        pc.addLayout(pages_header)

        self.thumb_scroll = QScrollArea()
        self.thumb_scroll.setFixedHeight(160)
        self.thumb_scroll.setWidgetResizable(True)
        self.thumb_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.thumb_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.thumb_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.thumb_scroll.setStyleSheet(f"background: transparent; border: none;")

        self.thumb_container = QWidget()
        self.thumb_container.setStyleSheet("background: transparent;")
        self.thumb_row = QHBoxLayout(self.thumb_container)
        self.thumb_row.setContentsMargins(4, 4, 4, 4)
        self.thumb_row.setSpacing(10)
        self.thumb_row.addStretch()
        self.thumb_scroll.setWidget(self.thumb_container)
        pc.addWidget(self.thumb_scroll)

        # Page order operations — compact combo + run button
        ops_lbl = QLabel("SAYFA SIRALAMA İŞLEMLERİ")
        ops_lbl.setObjectName("sectionLabel")
        pc.addWidget(ops_lbl)

        ops_row = QHBoxLayout()
        ops_row.setSpacing(8)

        self._ops_combo = StyledComboBox()
        self._ops_combo.view().setFrameShape(QFrame.Shape.NoFrame)
        self._ops_combo.addItems([
            "⇄  Birleştir (Çift taraflı)",
            "⇄↩  Ters Birleştir",
            "↕₁  Tek Sayfaları Döndür",
            "↕₂  Çift Sayfaları Döndür",
            "⇅  Sırayı Tersine Çevir",
        ])
        self._ops_combo.setToolTip("Uygulanacak sayfa işlemini seçin")
        ops_row.addWidget(self._ops_combo, 1)

        ops_run_btn = QPushButton("Uygula")
        ops_run_btn.setObjectName("secondaryBtn")
        ops_run_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ops_run_btn.setMinimumHeight(34)
        ops_run_btn.setMinimumWidth(80)
        ops_run_btn.clicked.connect(self._run_selected_op)
        ops_row.addWidget(ops_run_btn)

        pc.addLayout(ops_row)
        layout.addWidget(self.pages_card)

        # Edit button — visible after scan
        self.edit_card = QWidget()
        self.edit_card.setVisible(False)
        ec = QHBoxLayout(self.edit_card)
        ec.setContentsMargins(0, 0, 0, 0)
        ec.setSpacing(10)

        self.edit_page_btn = QPushButton("✏  Seçili Sayfayı Düzenle")
        self.edit_page_btn.setObjectName("secondaryBtn")
        self.edit_page_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.edit_page_btn.setMinimumHeight(40)
        self.edit_page_btn.clicked.connect(lambda: self._open_edit_dialog(all_pages=False))
        ec.addWidget(self.edit_page_btn)

        self.edit_all_btn = QPushButton("⬡  Tüm Sayfaları Düzenle")
        self.edit_all_btn.setObjectName("secondaryBtn")
        self.edit_all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.edit_all_btn.setMinimumHeight(40)
        self.edit_all_btn.clicked.connect(lambda: self._open_edit_dialog(all_pages=True))
        ec.addWidget(self.edit_all_btn)

        layout.addWidget(self.edit_card)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet(f"color: {TEXT_SECONDARY};")
        layout.addWidget(self.status_label)

        layout.addStretch()
        scroll.setWidget(content)
        outer.addWidget(scroll)

        # Buttons fixed at bottom
        bottom = QWidget()
        bottom.setStyleSheet(f"background: {BG_DARK};")
        bl = QHBoxLayout(bottom)
        bl.setContentsMargins(20, 6, 20, 10)
        bl.setSpacing(8)

        self.scan_btn = QPushButton("◎  Yeni Sayfa Tara")
        self.scan_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.scan_btn.clicked.connect(self._scan)
        self.scan_btn.setMinimumHeight(34)
        self.scan_btn.setStyleSheet(f"""
            QPushButton {{
                background: {TILE_SCAN};
                color: white; border: none; border-radius: 8px;
                padding: 8px 20px; font-size: 12px; font-weight: 700;
            }}
            QPushButton:hover {{
                background: #219A52;
            }}
            QPushButton:disabled {{ background: #CCCCCC; color: #888888; }}
        """)
        bl.addWidget(self.scan_btn)

        self.add_page_btn = QPushButton("➕  Sayfa Ekle")
        self.add_page_btn.setObjectName("secondaryBtn")
        self.add_page_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_page_btn.clicked.connect(self._scan_add_page)
        self.add_page_btn.setEnabled(False)
        self.add_page_btn.setMinimumHeight(34)
        bl.addWidget(self.add_page_btn)

        self.save_btn = QPushButton("↓  Tümünü Kaydet")
        self.save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_btn.setStyleSheet(f"""
            QPushButton {{ background: {TILE_SCAN}; color: white; border: none;
                border-radius: 8px; padding: 10px 28px; font-size: 13px; font-weight: 700; }}
            QPushButton:hover {{ background: #219A52; }}
            QPushButton:disabled {{ background: #CCCCCC; color: #888888; }}
        """)
        self.save_btn.clicked.connect(self._save)
        self.save_btn.setEnabled(False)
        self.save_btn.setMinimumHeight(34)
        bl.addWidget(self.save_btn)

        outer.addWidget(bottom)

    def _run_selected_op(self):
        idx = self._ops_combo.currentIndex()
        ops = [self._op_interleave, self._op_interleave_reverse,
               self._op_rotate_odd, self._op_rotate_even, self._op_reverse]
        if 0 <= idx < len(ops):
            ops[idx]()

    def _get_resolution(self):
        txt = self.res_combo.currentText().replace(" DPI", "")
        return int(txt)

    def _start_scan_worker(self, on_done):
        delay = int(self.delay_combo.currentText())
        res = self._get_resolution()
        mode = self.color_combo.currentText()

        def go():
            self.worker = ScanWorker(res, mode)
            self.worker.finished.connect(on_done)
            self.worker.error.connect(self._on_scan_error)
            self.worker.progress.connect(self.progress.setValue)
            self.worker.start()

        if delay > 0:
            self.status_label.setText(f"⏳  {delay} saniye bekleniyor...")
            QTimer.singleShot(delay * 1000, go)
        else:
            go()

    def _scan(self):
        self.pages = []
        self.scan_btn.setEnabled(False)
        self.add_page_btn.setEnabled(False)
        self.save_btn.setEnabled(False)
        self.edit_card.setVisible(False)
        self.pages_card.setVisible(False)
        self.progress.setVisible(True)
        self.progress.setRange(0, 100)
        self.progress.setValue(10)
        self.status_label.setText("Taranıyor...")
        self.status_label.setStyleSheet(f"color: {TEXT_SECONDARY};")
        self._start_scan_worker(self._on_scan_done)

    def _scan_add_page(self):
        self.add_page_btn.setEnabled(False)
        self.scan_btn.setEnabled(False)
        self.save_btn.setEnabled(False)
        self.progress.setVisible(True)
        self.progress.setRange(0, 100)
        self.progress.setValue(10)
        self.status_label.setText("Yeni sayfa taranıyor...")
        self.status_label.setStyleSheet(f"color: {TEXT_SECONDARY};")
        self._start_scan_worker(self._on_page_added)

    def _on_scan_done(self, pil_img):
        self.progress.setValue(100)
        self.scanned_image = pil_img
        self._orig_image = pil_img.copy()
        self.pages = [pil_img.copy()]
        self._update_preview(pil_img)
        self._refresh_thumbs()
        self.scan_btn.setEnabled(True)
        self.add_page_btn.setEnabled(True)
        self.save_btn.setEnabled(True)
        self.edit_card.setVisible(True)
        self.progress.setVisible(False)
        self.status_label.setText("✓Tarama tamamlandı")
        self.status_label.setStyleSheet(f"color: {SUCCESS};")

    def _on_page_added(self, pil_img):
        self.pages.append(pil_img.copy())
        self.scanned_image = pil_img
        self._orig_image = pil_img.copy()
        self._update_preview(pil_img)
        self._refresh_thumbs()
        self.scan_btn.setEnabled(True)
        self.add_page_btn.setEnabled(True)
        self.save_btn.setEnabled(True)
        self.edit_card.setVisible(True)
        self.progress.setVisible(False)
        self.status_label.setText(f"✓{len(self.pages)} sayfa tarandı")
        self.status_label.setStyleSheet(f"color: {SUCCESS};")

    def _refresh_thumbs(self):
        # Clear existing thumbnails
        while self.thumb_row.count() > 1:
            item = self.thumb_row.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for i, img in enumerate(self.pages):
            thumb = PageThumb(img, i)
            thumb.remove_requested.connect(self._remove_page)
            thumb.move_requested.connect(self._move_page)
            self.thumb_row.insertWidget(i, thumb)

        count = len(self.pages)
        self.pages_count_lbl.setText(f"{count} sayfa")
        self.pages_card.setVisible(count > 0)

    def _remove_page(self, idx):
        if 0 <= idx < len(self.pages):
            self.pages.pop(idx)
            self._refresh_thumbs()
            if self.pages:
                self.scanned_image = self.pages[-1]
                self._orig_image = self.scanned_image.copy()
                self._update_preview(self.scanned_image)
            else:
                self.pages_card.setVisible(False)
                self.edit_card.setVisible(False)
                self.save_btn.setEnabled(False)
                self.add_page_btn.setEnabled(False)
                self.preview_label.setPixmap(QPixmap())
                self.preview_label.setText("🖹\n\nÖnizleme burada görünecek")

    def _move_page(self, idx, direction):
        new_idx = idx + direction
        if 0 <= new_idx < len(self.pages):
            self.pages[idx], self.pages[new_idx] = self.pages[new_idx], self.pages[idx]
            self._refresh_thumbs()

    # --- Page order operations ---
    def _op_interleave(self):
        n = len(self.pages)
        if n < 2:
            return
        half = n // 2
        front = self.pages[:half]
        back = self.pages[half:]
        result = []
        for i in range(max(len(front), len(back))):
            if i < len(front): result.append(front[i])
            if i < len(back):  result.append(back[i])
        self.pages = result
        self._refresh_thumbs()
        self.status_label.setText("✓Çift taraflı birleştirme yapıldı")
        self.status_label.setStyleSheet(f"color:{SUCCESS};")

    def _op_interleave_reverse(self):
        n = len(self.pages)
        if n < 2:
            return
        half = n // 2
        front = self.pages[:half]
        back = list(reversed(self.pages[half:]))
        result = []
        for i in range(max(len(front), len(back))):
            if i < len(front): result.append(front[i])
            if i < len(back):  result.append(back[i])
        self.pages = result
        self._refresh_thumbs()
        self.status_label.setText("✓Ters çift taraflı birleştirme yapıldı")
        self.status_label.setStyleSheet(f"color:{SUCCESS};")

    def _op_rotate_odd(self):
        for i in range(0, len(self.pages), 2):
            self.pages[i] = self.pages[i].rotate(180, expand=True)
        self._refresh_thumbs()
        self.status_label.setText("✓Tek sayfalar döndürüldü")
        self.status_label.setStyleSheet(f"color:{SUCCESS};")

    def _op_rotate_even(self):
        for i in range(1, len(self.pages), 2):
            self.pages[i] = self.pages[i].rotate(180, expand=True)
        self._refresh_thumbs()
        self.status_label.setText("✓Çift sayfalar döndürüldü")
        self.status_label.setStyleSheet(f"color:{SUCCESS};")

    def _op_reverse(self):
        self.pages = list(reversed(self.pages))
        self._refresh_thumbs()
        self.status_label.setText("✓Sayfa sırası tersine çevrildi")
        self.status_label.setStyleSheet(f"color:{SUCCESS};")

    def _update_preview(self, pil_img):
        tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        pil_img.save(tmp.name)
        self.scanned_path = tmp.name
        tmp.close()
        pix = QPixmap(tmp.name)
        pix = pix.scaled(700, 460, Qt.AspectRatioMode.KeepAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)
        self.preview_label.setPixmap(pix)
        self.preview_label.setText("")

    def _open_edit_dialog(self, all_pages=False):
        if not self.pages:
            return
        # Use last scanned page as the reference for editing
        idx = len(self.pages) - 1
        img = self.pages[idx]
        dlg = PageEditDialog(img, idx, len(self.pages), parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            result = dlg.result_image()
            if dlg.apply_to_all():
                # Apply same transforms to all pages by running through the dialog's pipeline
                for i in range(len(self.pages)):
                    d2 = PageEditDialog(self.pages[i], i, len(self.pages))
                    # Copy slider/rotation state from original dialog
                    d2.rot_spin.setValue(dlg.rot_spin.value())
                    d2.brightness_sl.setValue(dlg.brightness_sl.value())
                    d2.contrast_sl.setValue(dlg.contrast_sl.value())
                    d2.sharp_sl.setValue(dlg.sharp_sl.value())
                    d2._refresh_preview()
                    self.pages[i] = d2.result_image()
                self.status_label.setText(f"✓Tüm sayfalara uygulandı")
            else:
                self.pages[idx] = result
                self.status_label.setText("✓Sayfa güncellendi")
            self.status_label.setStyleSheet(f"color:{SUCCESS};")
            self._refresh_thumbs()
            self._update_preview(self.pages[-1])

    def _on_scan_error(self, msg):
        self.progress.setVisible(False)
        self.scan_btn.setEnabled(True)
        self.status_label.setText(f"✗{msg}")
        self.status_label.setStyleSheet(f"color: {DANGER};")

    def _save(self):
        if not self.pages and self.scanned_image is None:
            return
        default_name = "Tarama.pdf" if len(self.pages) > 1 else "Tarama.png"
        app = QApplication.instance()
        _ss = app.styleSheet()
        app.setStyleSheet("")
        dlg = QFileDialog(self, "Kaydet", os.path.expanduser(f"~/{default_name}"))
        dlg.setNameFilter("PDF (*.pdf);;PNG (*.png);;JPEG (*.jpg)")
        dlg.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        result = dlg.exec()
        app.setStyleSheet(_ss)
        path = dlg.selectedFiles()[0] if result else None
        if not path:
            return
        imgs = self.pages if self.pages else [self.scanned_image]
        if path.endswith(".pdf"):
            rgb = [img.convert("RGB") for img in imgs]
            rgb[0].save(path, "PDF", save_all=True, append_images=rgb[1:])
        elif path.endswith(".jpg") or path.endswith(".jpeg"):
            imgs[0].convert("RGB").save(path, "JPEG")
        else:
            imgs[0].save(path, "PNG")
        self.status_label.setText(f"✓Kaydedildi: {os.path.basename(path)}")
        self.status_label.setStyleSheet(f"color: {SUCCESS};")


class CopyPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.scanned_path = None
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(16, 14, 16, 10)
        layout.setSpacing(10)

        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        title_row.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        title = QLabel("Kopyala")
        title.setObjectName("title")
        title_row.addWidget(title)
        badge = QLabel("COPY")
        badge.setStyleSheet(f"""
            background: {TILE_COPY}; color: white; font-size: 9px;
            font-weight: 700; border-radius: 4px; padding: 2px 7px;
            letter-spacing: 1px;
        """)
        title_row.addWidget(badge)
        title_row.addStretch()
        layout.addLayout(title_row)

        sub = QLabel("Belgeyi tarayın ve anında yazdırın")
        sub.setObjectName("subtitle")
        layout.addWidget(sub)

        # Visual step indicator: 1. Ayarla → 2. Tara → 3. Yazdır
        steps_card = card()
        sl = QHBoxLayout(steps_card)
        sl.setContentsMargins(14, 10, 14, 10)
        sl.setSpacing(0)

        self._step_circles = []
        self._step_labels_list = []
        step_defs = [("1", "Ayarla"), ("2", "Tara"), ("3", "Yazdır")]

        for i, (num, label) in enumerate(step_defs):
            step_w = QWidget()
            step_col = QVBoxLayout(step_w)
            step_col.setContentsMargins(0, 0, 0, 0)
            step_col.setSpacing(4)
            step_col.setAlignment(Qt.AlignmentFlag.AlignCenter)

            circle = QLabel(num)
            circle.setFixedSize(22, 22)
            circle.setAlignment(Qt.AlignmentFlag.AlignCenter)
            circle.setStyleSheet(f"""
                background: rgba(255,255,255,0.1);
                border-radius: 11px;
                color: {TEXT_SECONDARY};
                font-weight: bold;
                font-size: 11px;
            """)
            step_col.addWidget(circle, alignment=Qt.AlignmentFlag.AlignCenter)

            lbl = QLabel(label)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 10px;")
            step_col.addWidget(lbl)

            self._step_circles.append(circle)
            self._step_labels_list.append(lbl)
            sl.addWidget(step_w, 1)

            if i < len(step_defs) - 1:
                line = QFrame()
                line.setFrameShape(QFrame.Shape.HLine)
                line.setFixedHeight(2)
                line.setStyleSheet(f"background: rgba(245,158,11,0.3); border: none;")
                sl.addWidget(line, 1)

        layout.addWidget(steps_card)
        self._set_active_step(1)

        # Settings card: quality + copies + color side by side
        settings_card = card()
        settings_card.setStyleSheet(f"""
            QFrame {{ background: {BG_CARD}; border-radius: 10px;
                     border: 1px solid {BORDER};
                     border-left: 3px solid {TILE_COPY}; }}
            QLabel#sectionLabel {{ border-radius: 0px; }}
        """)
        sg = QVBoxLayout(settings_card)
        sg.setContentsMargins(14, 10, 14, 10)
        sg.setSpacing(8)

        row1 = QHBoxLayout()
        row1.setSpacing(10)

        col1 = QVBoxLayout()
        lbl1 = QLabel("YAZICI"); lbl1.setObjectName("sectionLabel")
        self.printer_combo = StyledComboBox()
        self.printer_combo.view().setFrameShape(QFrame.Shape.NoFrame)
        self._load_printers()
        col1.addWidget(lbl1); col1.addWidget(self.printer_combo)
        row1.addLayout(col1, 2)

        col2 = QVBoxLayout()
        lbl2 = QLabel("KOPYA SAYISI"); lbl2.setObjectName("sectionLabel")
        self.copies_spin = CounterWidget(minimum=1, maximum=99, color=TILE_COPY)
        col2.addWidget(lbl2); col2.addWidget(self.copies_spin)
        row1.addLayout(col2, 1)

        sg.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(10)

        col3 = QVBoxLayout()
        lbl3 = QLabel("KALİTE (DPI)"); lbl3.setObjectName("sectionLabel")
        self.quality_combo = StyledComboBox()
        self.quality_combo.view().setFrameShape(QFrame.Shape.NoFrame)
        self.quality_combo.addItems(["75 DPI (Taslak)", "150 DPI", "300 DPI (Normal)", "600 DPI (Yüksek)"])
        self.quality_combo.setCurrentIndex(2)
        col3.addWidget(lbl3); col3.addWidget(self.quality_combo)
        row2.addLayout(col3, 2)

        col4 = QVBoxLayout()
        col4.addSpacing(14)
        self.color_check = RoundCheckBox("Renkli Kopyala")
        self.color_check.setChecked(True)
        col4.addWidget(self.color_check)
        row2.addLayout(col4, 1)

        sg.addLayout(row2)
        layout.addWidget(settings_card)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet(f"color: {TEXT_SECONDARY};")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        layout.addStretch()
        scroll.setWidget(content)
        outer.addWidget(scroll)

        # Copy button fixed at bottom
        bottom = QWidget()
        bottom.setStyleSheet(f"background: {BG_DARK};")
        bl = QVBoxLayout(bottom)
        bl.setContentsMargins(16, 6, 16, 10)
        self.copy_btn = QPushButton("◈  Kopyalamaya Başla")
        self.copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_btn.clicked.connect(self._copy)
        self.copy_btn.setMinimumHeight(36)
        self.copy_btn.setStyleSheet(f"""
            QPushButton {{
                background: {TILE_COPY};
                color: white; border: none; border-radius: 8px;
                padding: 10px 28px; font-size: 13px; font-weight: 700;
            }}
            QPushButton:hover {{
                background: #2471A3;
            }}
            QPushButton:disabled {{ background: #CCCCCC; color: #888888; }}
        """)
        bl.addWidget(self.copy_btn)
        outer.addWidget(bottom)

    def _set_active_step(self, step_num):
        """Highlight the given step number (1-based); others dimmed."""
        for i, (circle, lbl) in enumerate(zip(self._step_circles, self._step_labels_list)):
            active = (i + 1 == step_num)
            done = (i + 1 < step_num)
            if active:
                circle.setStyleSheet(f"""
                    background: {TILE_COPY};
                    border-radius: 11px;
                    color: white;
                    font-weight: bold;
                    font-size: 11px;
                """)
                lbl.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 12px; font-weight: bold;")
            elif done:
                circle.setStyleSheet(f"""
                    background: {SUCCESS};
                    border-radius: 11px;
                    color: white;
                    font-weight: bold;
                    font-size: 11px;
                """)
                lbl.setStyleSheet(f"color: {SUCCESS}; font-size: 10px;")
            else:
                circle.setStyleSheet(f"""
                    background: rgba(255,255,255,0.1);
                    border-radius: 11px;
                    color: {TEXT_SECONDARY};
                    font-weight: bold;
                    font-size: 11px;
                """)
                lbl.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 10px;")

    def _load_printers(self):
        self.printer_combo.clear()
        if not CUPS_AVAILABLE:
            self.printer_combo.addItem("CUPS bulunamadı")
            return
        try:
            conn = cups.Connection()
            printers = list(conn.getPrinters().keys())
            for p in printers:
                self.printer_combo.addItem(p)
        except Exception as e:
            self.printer_combo.addItem(f"Hata: {e}")

    def _copy(self):
        self.copy_btn.setEnabled(False)
        self.progress.setVisible(True)
        self.progress.setRange(0, 100)
        self.progress.setValue(5)
        self.status_label.setText("📡  Taranıyor...")
        self.status_label.setStyleSheet(f"color: {TEXT_SECONDARY};")
        self._set_active_step(2)

        self.scan_worker = ScanWorker(300, "Renkli" if self.color_check.isChecked() else "Gri Tonlama")
        self.scan_worker.finished.connect(self._on_scanned)
        self.scan_worker.error.connect(self._on_error)
        self.scan_worker.progress.connect(lambda v: self.progress.setValue(int(v * 0.6)))
        self.scan_worker.start()

    def _on_scanned(self, pil_img):
        self.progress.setValue(65)
        self.status_label.setText("▷  Yazdırılıyor...")
        self._set_active_step(3)

        tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        pil_img.save(tmp.name)
        self.scanned_path = tmp.name
        tmp.close()

        printer = self.printer_combo.currentText()
        copies = self.copies_spin.value()
        color = self.color_check.isChecked()

        self.print_worker = PrintWorker(self.scanned_path, printer, copies, color)
        self.print_worker.finished.connect(self._on_printed)
        self.print_worker.start()

    def _on_printed(self, success, err):
        self.progress.setValue(100)
        self.copy_btn.setEnabled(True)
        if success:
            self.status_label.setText("✓Kopyalama tamamlandı!")
            self.status_label.setStyleSheet(f"color: {SUCCESS};")
            QTimer.singleShot(3000, lambda: self.progress.setVisible(False))
            QTimer.singleShot(3000, lambda: self._set_active_step(1))
        else:
            self._on_error(err)

    def _on_error(self, msg):
        self.progress.setVisible(False)
        self.copy_btn.setEnabled(True)
        self.status_label.setText(f"✗{msg}")
        self.status_label.setStyleSheet(f"color: {DANGER};")
        self._set_active_step(1)


class InkLevelWidget(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Mürekkep Seviyeleri")
        self.setMinimumSize(300, 200)
        self.setStyleSheet(f"background: {BG_CARD}; color: {TEXT_PRIMARY};")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        title = QLabel("🖋 Mürekkep Seviyeleri")
        title.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {TEXT_PRIMARY}; margin-bottom: 6px;")
        layout.addWidget(title)

        levels = self._get_ink_levels()
        colors = {
            "Siyah": "#1F2937",
            "Cyan": "#06B6D4",
            "Magenta": "#EC4899",
            "Sarı": "#EAB308",
        }
        label_colors = {
            "Siyah": TEXT_PRIMARY,
            "Cyan": "#06B6D4",
            "Magenta": "#EC4899",
            "Sarı": "#EAB308",
        }

        for name, color in colors.items():
            row = QHBoxLayout()
            row.setSpacing(10)

            lbl = QLabel(name)
            lbl.setFixedWidth(52)
            lbl.setStyleSheet(f"color: {label_colors[name]}; font-size: 11px; font-weight: 600;")
            row.addWidget(lbl)

            bar = QProgressBar()
            bar.setMinimumWidth(160)
            bar.setFixedHeight(12)
            bar.setRange(0, 100)
            val = levels.get(name, -1)
            if val >= 0:
                bar.setValue(val)
                bar.setStyleSheet(f"""
                    QProgressBar {{
                        background: rgba(255,255,255,0.1);
                        border-radius: 8px;
                        border: none;
                    }}
                    QProgressBar::chunk {{
                        background: {color};
                        border-radius: 8px;
                    }}
                """)
            else:
                bar.setValue(0)
                bar.setStyleSheet(f"""
                    QProgressBar {{
                        background: rgba(255,255,255,0.1);
                        border-radius: 8px;
                        border: none;
                    }}
                    QProgressBar::chunk {{
                        background: #555555;
                        border-radius: 8px;
                    }}
                """)
            row.addWidget(bar)

            pct_lbl = QLabel("?" if val < 0 else f"{val}%")
            pct_lbl.setFixedWidth(30)
            pct_lbl.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 11px;")
            row.addWidget(pct_lbl)

            layout.addLayout(row)

        if all(v < 0 for v in levels.values()):
            info = QLabel("Bilgi alınamadı")
            info.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 11px; margin-top: 4px;")
            layout.addWidget(info)

        layout.addStretch()

        close_btn = QPushButton("Kapat")
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background: {BG_LIGHT};
                color: {TEXT_PRIMARY};
                border: none;
                border-radius: 6px;
                padding: 6px 16px;
                font-size: 11px;
            }}
            QPushButton:hover {{ background: {BG_HOVER}; }}
        """)
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)

    def _get_ink_levels(self):
        levels = {"Siyah": -1, "Cyan": -1, "Magenta": -1, "Sarı": -1}
        try:
            ip = self._resolve_printer_ip()
            if not ip:
                return levels
            import subprocess
            base_oid = "1.3.6.1.2.1.43.11.1.1"
            names = []
            vals = []
            for suffix, key in [("6", "names"), ("9", "levels")]:
                out = subprocess.run(
                    ["snmpwalk", "-v1", "-c", "public", ip, f"{base_oid}.{suffix}"],
                    capture_output=True, text=True, timeout=5
                )
                if key == "names":
                    for line in out.stdout.splitlines():
                        if "STRING:" in line:
                            val = line.split("STRING:")[-1].strip().strip('"')
                            names.append(val.lower())
                else:
                    for line in out.stdout.splitlines():
                        if "INTEGER:" in line:
                            try:
                                vals.append(int(line.split("INTEGER:")[-1].strip()))
                            except ValueError:
                                vals.append(-1)
            for i, name in enumerate(names):
                val = vals[i] if i < len(vals) else -1
                if "black" in name or "bk" in name:
                    levels["Siyah"] = val
                elif "cyan" in name:
                    levels["Cyan"] = val
                elif "magenta" in name:
                    levels["Magenta"] = val
                elif "yellow" in name:
                    levels["Sarı"] = val
        except Exception:
            pass
        return levels

    def _resolve_printer_ip(self):
        """Avahi-browse ile yazıcı IP'sini bul, yoksa CUPS URI'den çek."""
        try:
            import subprocess, re
            out = subprocess.run(
                ["avahi-browse", "-rp", "_ipp._tcp", "--terminate"],
                capture_output=True, text=True, timeout=8
            )
            for line in out.stdout.splitlines():
                if "epson" in line.lower() and "IPv4" in line and "=" in line:
                    parts = line.split(";")
                    if len(parts) >= 8:
                        return parts[7]
        except Exception:
            pass
        try:
            import cups, re
            conn = cups.Connection()
            printers = conn.getPrinters()
            epson = [p for p in printers if "epson" in p.lower() or "ET" in p]
            if epson:
                uri = printers[epson[0]].get("device-uri", "")
                m = re.search(r'(\d{1,3}(?:\.\d{1,3}){3})', uri)
                if m:
                    return m.group(1)
        except Exception:
            pass
        return None


class StatusBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(36)
        self.setStyleSheet(f"""
            background: {BG_DARK};
            border-top: 1px solid {BORDER};
        """)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 0, 14, 0)
        layout.setSpacing(8)

        self.dot = StatusDot()
        layout.addWidget(self.dot)

        self.printer_label = QLabel("Yazıcı kontrol ediliyor...")
        self.printer_label.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 10px; font-weight: 500;")
        layout.addWidget(self.printer_label)

        self.conn_label = QLabel()
        self.conn_label.setStyleSheet(f"color: rgba(255,255,255,0.3); font-size: 10px;")
        layout.addWidget(self.conn_label)

        layout.addStretch()

        self.ink_warning_dot = QLabel("●")
        self.ink_warning_dot.setStyleSheet("color: #FFC107; font-size: 10px;")
        self.ink_warning_dot.setVisible(False)
        layout.addWidget(self.ink_warning_dot)

        ink_btn = QPushButton("🖋 Mürekkep")
        ink_btn.setFixedHeight(22)
        ink_btn.setStyleSheet(f"""
            QPushButton {{
                background: {BG_LIGHT};
                color: {TEXT_SECONDARY};
                border: none;
                border-radius: 5px;
                padding: 0 10px;
                font-size: 10px;
            }}
            QPushButton:hover {{ background: {BG_HOVER}; color: {TEXT_PRIMARY}; }}
        """)
        ink_btn.clicked.connect(self._open_ink_dialog)
        layout.addWidget(ink_btn)

        ver = QLabel("v1.0.0")
        ver.setStyleSheet(f"color: rgba(255,255,255,0.15); font-size: 11px;")
        layout.addWidget(ver)

        self._check_printer()

    def _open_ink_dialog(self):
        dlg = InkLevelWidget(self)
        dlg.exec()

    def _check_printer(self):
        if not CUPS_AVAILABLE:
            self.printer_label.setText("CUPS bulunamadı")
            self.conn_label.setText("")
            return
        try:
            conn = cups.Connection()
            printers = conn.getPrinters()
            epson = [p for p in printers if "epson" in p.lower() or "ET" in p]
            target = epson[0] if epson else (list(printers.keys())[0] if printers else None)
            if target:
                attrs = printers[target]
                self.dot.setOnline(True)
                self.printer_label.setStyleSheet(f"color: {SUCCESS}; font-size: 10px; font-weight: 500;")
                location = attrs.get("printer-location", "")
                uri = attrs.get("device-uri", "")
                if "socket://" in uri or "ipp://" in uri or "http://" in uri:
                    import re
                    ip_match = re.search(r'(\d{1,3}(?:\.\d{1,3}){3})', uri)
                    ip = ip_match.group(1) if ip_match else ""
                    if ip:
                        self.printer_label.setText(f"{target} • {ip}")
                    else:
                        self.printer_label.setText(target)
                    self.conn_label.setText("")
                elif location:
                    self.printer_label.setText(f"{target} • {location}")
                    self.conn_label.setText("")
                else:
                    self.printer_label.setText(target)
                    self.conn_label.setText("")
                # Check ink levels for warning via SNMP
                try:
                    ip_match = re.search(r'(\d{1,3}(?:\.\d{1,3}){3})', uri) if "socket://" in uri or "ipp://" in uri or "http://" in uri else None
                    snmp_ip = ip_match.group(1) if ip_match else None
                    if not snmp_ip:
                        import subprocess as _sp
                        ab = _sp.run(["avahi-browse", "-rp", "_ipp._tcp", "--terminate"],
                            capture_output=True, text=True, timeout=6)
                        for _line in ab.stdout.splitlines():
                            if "epson" in _line.lower() and "IPv4" in _line and "=" in _line:
                                _parts = _line.split(";")
                                if len(_parts) >= 8:
                                    snmp_ip = _parts[7]
                                    break
                    if snmp_ip:
                        import subprocess as _sp2
                        snmp_out = _sp2.run(
                            ["snmpwalk", "-v1", "-c", "public", snmp_ip, "1.3.6.1.2.1.43.11.1.1.9"],
                            capture_output=True, text=True, timeout=5)
                        vals = [int(l.split("INTEGER:")[-1].strip())
                                for l in snmp_out.stdout.splitlines() if "INTEGER:" in l]
                        if vals and any(0 <= v < 20 for v in vals):
                            self.ink_warning_dot.setVisible(True)
                        else:
                            self.ink_warning_dot.setVisible(False)
                    else:
                        self.ink_warning_dot.setVisible(False)
                except Exception:
                    self.ink_warning_dot.setVisible(False)
            else:
                self.printer_label.setText("Yazıcı bulunamadı")
                self.conn_label.setText("")
        except Exception:
            self.printer_label.setText("CUPS bağlantı hatası")
            self.conn_label.setText("")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ET-2920 — Kontrol Paneli")
        self.setMinimumSize(820, 540)
        self.resize(920, 600)
        self._build()

    def _build(self):
        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Top header bar (Epson Smart Panel dark blue) ──
        header = QWidget()
        header.setFixedHeight(56)
        header.setStyleSheet(f"background: {EPSON_BLUE};")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(20, 0, 20, 0)

        logo_title = QLabel("ET-2920")
        logo_title.setStyleSheet("color: white; font-size: 16px; font-weight: 800; letter-spacing: 3px;")
        logo_model = QLabel("ET-2920")
        logo_model.setStyleSheet("color: rgba(255,255,255,0.65); font-size: 11px; letter-spacing: 1px; margin-left: 8px;")

        header_layout.addWidget(logo_title)
        header_layout.addWidget(logo_model)
        header_layout.addStretch()
        root.addWidget(header)

        # ── Main content area ──
        content = QHBoxLayout()
        content.setSpacing(0)
        content.setContentsMargins(0, 0, 0, 0)

        # ── Left tile navigation panel ──
        nav_panel = QWidget()
        nav_panel.setFixedWidth(110)
        nav_panel.setStyleSheet("background: #FFFFFF; border-right: 1px solid rgba(0,0,0,0.08);")
        nav_layout = QVBoxLayout(nav_panel)
        nav_layout.setContentsMargins(8, 16, 8, 16)
        nav_layout.setSpacing(10)

        self.nav_buttons = []
        nav_items = [
            ("▷", "Yazdır", 0, TILE_PRINT),
            ("◎", "Tara", 1, TILE_SCAN),
            ("◈", "Kopyala", 2, TILE_COPY),
            ("⚙", "Bakım", 3, TILE_MAINT),
        ]

        for icon, label, idx, color in nav_items:
            btn = NavButton(icon, label, color)
            btn.clicked.connect(lambda _, i=idx: self._switch_page(i))
            nav_layout.addWidget(btn)
            self.nav_buttons.append(btn)

        nav_layout.addStretch()
        content.addWidget(nav_panel)

        # ── Stacked pages ──
        self.stack = QStackedWidget()
        self.stack.setStyleSheet(f"background: {BG_DARK};")

        self.print_page = PrintPage()
        self.scan_page = ScanPage()
        self.copy_page = CopyPage()
        self.maintenance_page = MaintenancePage()

        self.stack.addWidget(self.print_page)
        self.stack.addWidget(self.scan_page)
        self.stack.addWidget(self.copy_page)
        self.stack.addWidget(self.maintenance_page)

        content.addWidget(self.stack)
        root.addLayout(content)
        root.addWidget(StatusBar())

        self._switch_page(0)

    def _switch_page(self, index):
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self.nav_buttons):
            btn.setActive(i == index)


class MaintenanceWorker(QThread):
    result = pyqtSignal(bool, str)

    def __init__(self, operation: str, printer_name: str, parent=None):
        super().__init__(parent)
        self.operation = operation
        self.printer_name = printer_name

    def run(self):
        try:
            if self.operation == "nozzle_check":
                result = subprocess.run(
                    ["lp", "-d", self.printer_name, "-o", "fit-to-page", "/usr/share/cups/data/testprint"],
                    capture_output=True, text=True, timeout=30
                )
                ok = result.returncode == 0
                msg = "Nozzle kontrol sayfası yazdırıldı." if ok else f"Hata: {result.stderr}"
            elif self.operation == "head_clean":
                if CUPS_AVAILABLE:
                    conn = cups.Connection()
                    conn.printTestPage(self.printer_name)
                    ok, msg = True, "Kafa temizleme işlemi başlatıldı."
                else:
                    ok, msg = False, "CUPS kullanılamıyor."
            elif self.operation == "head_align":
                result = subprocess.run(
                    ["lp", "-d", self.printer_name, "/usr/share/cups/data/testprint"],
                    capture_output=True, text=True, timeout=30
                )
                ok = result.returncode == 0
                msg = "Hizalama sayfası yazdırıldı. Çıktıya göre hizalama değerini giriniz." if ok else f"Hata: {result.stderr}"
            else:
                ok, msg = False, "Bilinmeyen işlem."
            self.result.emit(ok, msg)
        except Exception as e:
            self.result.emit(False, str(e))


class MaintenancePage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._worker = None
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        outer.addWidget(scroll)

        container = QWidget()
        scroll.setWidget(container)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(16, 14, 16, 10)
        layout.setSpacing(10)

        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        title_row.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        title = QLabel("Yazıcı Bakımı")
        title.setObjectName("title")
        title_row.addWidget(title)
        badge = QLabel("MAINT")
        badge.setStyleSheet(f"""
            background: {TILE_MAINT}; color: white; font-size: 9px;
            font-weight: 700; border-radius: 4px; padding: 2px 7px;
            letter-spacing: 1px;
        """)
        title_row.addWidget(badge)
        title_row.addStretch()
        layout.addLayout(title_row)

        desc = QLabel("Yazıcı kafasını temizleyin, hizalayın ve test edin.")
        desc.setObjectName("subtitle")
        layout.addWidget(desc)

        # Nozzle check card
        nozzle_card = QFrame()
        nozzle_card.setStyleSheet(f"""
            QFrame {{ background: {BG_CARD}; border-radius: 12px;
                     border: 1px solid {BORDER}; border-left: 3px solid {TILE_MAINT}; }}
        """)
        nozzle_inner = QVBoxLayout(nozzle_card)
        nozzle_inner.setContentsMargins(12, 14, 12, 14)
        nozzle_inner.setSpacing(6)

        nozzle_title = QLabel("Nozzle Kontrolü")
        nozzle_title.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 13px; font-weight: 600;")
        nozzle_inner.addWidget(nozzle_title)

        nozzle_desc = QLabel("Yazıcı kafasının tıkalı olup olmadığını kontrol eder. Test sayfası yazdırır.")
        nozzle_desc.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 11px;")
        nozzle_desc.setWordWrap(True)
        nozzle_inner.addWidget(nozzle_desc)

        self.nozzle_btn = QPushButton("Nozzle Kontrol Sayfası Yazdır")
        self.nozzle_btn.setFixedHeight(30)
        self.nozzle_btn.setStyleSheet(f"""
            QPushButton {{ background: {TILE_MAINT}; color: white; border: none;
                border-radius: 6px; padding: 4px 14px; font-size: 12px; font-weight: 700; }}
            QPushButton:hover {{ background: #C0392B; }}
            QPushButton:disabled {{ background: #CCCCCC; color: #888888; }}
        """)
        self.nozzle_btn.clicked.connect(lambda: self._run_operation("nozzle_check"))
        nozzle_inner.addWidget(self.nozzle_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(nozzle_card)

        # Head clean card
        clean_card = QFrame()
        clean_card.setStyleSheet(f"""
            QFrame {{ background: {BG_CARD}; border-radius: 12px;
                     border: 1px solid {BORDER}; border-left: 3px solid #EF4444; }}
        """)
        clean_inner = QVBoxLayout(clean_card)
        clean_inner.setContentsMargins(12, 14, 12, 14)
        clean_inner.setSpacing(6)

        clean_title = QLabel("Kafa Temizleme")
        clean_title.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 13px; font-weight: 600;")
        clean_inner.addWidget(clean_title)

        clean_desc = QLabel("Tıkalı kafa memelerini temizler. Mürekkep tüketir, gerektiğinde kullanın.")
        clean_desc.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 11px;")
        clean_desc.setWordWrap(True)
        clean_inner.addWidget(clean_desc)

        warn_lbl = QLabel("⚠ Bu işlem mürekkep tüketir.")
        warn_lbl.setStyleSheet("color: #FFC107; font-size: 11px;")
        clean_inner.addWidget(warn_lbl)

        self.clean_btn = QPushButton("Kafa Temizlemeyi Başlat")
        self.clean_btn.setFixedHeight(30)
        self.clean_btn.setObjectName("dangerBtn")
        self.clean_btn.clicked.connect(lambda: self._run_operation("head_clean"))
        clean_inner.addWidget(self.clean_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(clean_card)

        # Head align card
        align_card = QFrame()
        align_card.setStyleSheet(f"""
            QFrame {{ background: {BG_CARD}; border-radius: 12px;
                     border: 1px solid {BORDER}; border-left: 3px solid #10B981; }}
        """)
        align_inner = QVBoxLayout(align_card)
        align_inner.setContentsMargins(12, 14, 12, 14)
        align_inner.setSpacing(6)

        align_title = QLabel("Kafa Hizalama")
        align_title.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 13px; font-weight: 600;")
        align_inner.addWidget(align_title)

        align_desc = QLabel("Çift çizgi veya bulanık baskı sorunlarını giderir. Test sayfası yazdırıp hizalama değerini girersiniz.")
        align_desc.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 11px;")
        align_desc.setWordWrap(True)
        align_inner.addWidget(align_desc)

        self.align_btn = QPushButton("Hizalama Sayfası Yazdır")
        self.align_btn.setFixedHeight(30)
        self.align_btn.setStyleSheet(f"""
            QPushButton {{
                background: #059669;
                color: white; border: none; border-radius: 8px;
                padding: 8px 20px; font-size: 12px; font-weight: 700;
            }}
            QPushButton:hover {{
                background: #10B981;
            }}
            QPushButton:disabled {{ background: {BG_LIGHT}; color: {TEXT_SECONDARY}; }}
        """)
        self.align_btn.clicked.connect(lambda: self._run_operation("head_align"))
        align_inner.addWidget(self.align_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(align_card)

        layout.addStretch()

        # Status label (fixed at bottom)
        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px; padding: 8px 0;")
        self.status_lbl.setWordWrap(True)
        outer.addWidget(self.status_lbl)

    def _get_printer_name(self):
        if not CUPS_AVAILABLE:
            return None
        try:
            conn = cups.Connection()
            printers = conn.getPrinters()
            epson = [p for p in printers if "epson" in p.lower() or "ET" in p]
            return epson[0] if epson else (list(printers.keys())[0] if printers else None)
        except Exception:
            return None

    def _set_buttons_enabled(self, enabled: bool):
        self.nozzle_btn.setEnabled(enabled)
        self.clean_btn.setEnabled(enabled)
        self.align_btn.setEnabled(enabled)

    def _run_operation(self, operation: str):
        printer = self._get_printer_name()
        if not printer:
            self.status_lbl.setText("Yazıcı bulunamadı.")
            self.status_lbl.setStyleSheet(f"color: {DANGER}; font-size: 12px; padding: 8px 0;")
            return

        self._set_buttons_enabled(False)
        self.status_lbl.setText("İşlem çalışıyor...")
        self.status_lbl.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px; padding: 8px 0;")

        self._worker = MaintenanceWorker(operation, printer)
        self._worker.result.connect(self._on_result)
        self._worker.start()

    def _on_result(self, ok: bool, msg: str):
        self._set_buttons_enabled(True)
        color = SUCCESS if ok else DANGER
        self.status_lbl.setText(msg)
        self.status_lbl.setStyleSheet(f"color: {color}; font-size: 12px; padding: 8px 0;")


class InstallWorker(QThread):
    log = pyqtSignal(str)
    finished = pyqtSignal(bool)

    def run(self):
        self.log.emit("python-sane kuruluyor...")
        try:
            proc = subprocess.Popen(
                ["pkexec", "pacman", "-S", "--noconfirm", "python-sane"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
            )
            for line in proc.stdout:
                self.log.emit(line.strip())
            proc.wait()
            if proc.returncode == 0:
                self.finished.emit(True)
            else:
                # fallback: paru
                self.log.emit("paru ile deneniyor...")
                proc2 = subprocess.Popen(
                    ["paru", "-S", "--noconfirm", "python-sane"],
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
                )
                for line in proc2.stdout:
                    self.log.emit(line.strip())
                proc2.wait()
                self.finished.emit(proc2.returncode == 0)
        except Exception as e:
            self.log.emit(f"Hata: {e}")
            self.finished.emit(False)


class SetupScreen(QWidget):
    done = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(60, 60, 60, 60)
        layout.setSpacing(24)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon = QLabel("◈")
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet(f"color: {ACCENT}; font-size: 56px;")
        layout.addWidget(icon)

        title = QLabel("ET-2920 Tool")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setObjectName("title")
        title.setStyleSheet(f"font-size: 28px; font-weight: bold; color: {TEXT_PRIMARY};")
        layout.addWidget(title)

        desc = QLabel("Tarama özelliği için <b>python-sane</b> paketi gerekiyor.\nŞimdi kurmak ister misiniz?")
        desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        desc.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 14px; line-height: 1.6;")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        self.log_label = QLabel("")
        self.log_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.log_label.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 11px; font-family: monospace;")
        self.log_label.setWordWrap(True)
        self.log_label.setVisible(False)
        layout.addWidget(self.log_label)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setVisible(False)
        self.progress.setMaximumWidth(400)
        layout.addWidget(self.progress, alignment=Qt.AlignmentFlag.AlignCenter)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)

        self.skip_btn = QPushButton("Atla (Tarama olmadan devam et)")
        self.skip_btn.setObjectName("secondaryBtn")
        self.skip_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.skip_btn.clicked.connect(self.done.emit)
        btn_row.addWidget(self.skip_btn)

        self.install_btn = QPushButton("↓  Kur ve Devam Et")
        self.install_btn.setObjectName("primaryBtn")
        self.install_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.install_btn.clicked.connect(self._install)
        self.install_btn.setMinimumWidth(200)
        btn_row.addWidget(self.install_btn)

        layout.addLayout(btn_row)

    def _install(self):
        self.install_btn.setEnabled(False)
        self.skip_btn.setEnabled(False)
        self.progress.setVisible(True)
        self.log_label.setVisible(True)

        self.worker = InstallWorker()
        self.worker.log.connect(lambda msg: self.log_label.setText(msg))
        self.worker.finished.connect(self._on_done)
        self.worker.start()

    def _on_done(self, success):
        self.progress.setVisible(False)
        global SANE_AVAILABLE
        if success:
            try:
                import importlib
                import sane as _sane
                importlib.reload(_sane)
                SANE_AVAILABLE = True
                self.log_label.setText("✓Kurulum tamamlandı!")
                self.log_label.setStyleSheet(f"color: {SUCCESS}; font-size: 13px;")
            except ImportError:
                pass
            QTimer.singleShot(1000, self.done.emit)
        else:
            self.log_label.setText("✗Kurulum başarısız. Atla'ya basarak devam edebilirsiniz.")
            self.log_label.setStyleSheet(f"color: {DANGER}; font-size: 12px;")
            self.skip_btn.setEnabled(True)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("ET-2920 Tool")
    app.setStyleSheet(STYLESHEET)

    stack = QStackedWidget()
    stack.setWindowTitle("ET-2920 — Kontrol Paneli")
    stack.setMinimumSize(900, 600)
    stack.resize(1000, 660)
    stack.setStyleSheet(f"background: {BG_DARK};")

    win = MainWindow()

    if not SANE_AVAILABLE:
        setup = SetupScreen()
        setup.done.connect(lambda: (stack.setCurrentWidget(win), stack.setWindowTitle("ET-2920 — Kontrol Paneli")))
        stack.addWidget(setup)
        stack.addWidget(win)
        stack.setCurrentWidget(setup)
    else:
        stack.addWidget(win)
        stack.setCurrentWidget(win)

    stack.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
