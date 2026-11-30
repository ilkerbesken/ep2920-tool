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
from PyQt6.QtCore import (
    Qt, QThread, pyqtSignal, QSize, QTimer, QRectF, QPointF, QRect,
    QPropertyAnimation, QVariantAnimation, QEasingCurve, pyqtProperty,
    QSettings, QLocale
)
from PyQt6.QtGui import (
    QIcon, QPixmap, QFont, QColor, QPalette, QImage, QPainter, QPen,
    QPainterPath, QBrush, QFontMetrics
)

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


# ── Design tokens (zinc neutrals, light theme) ──
BG_APP = "#FAFAFA"
BG_SURFACE = "#FFFFFF"
BG_MUTED = "#F4F4F5"
FG = "#09090B"
FG_MUTED = "#71717A"
FG_SUBTLE = "#A1A1AA"
LINE = "#E4E4E7"
LINE_STRONG = "#D4D4D8"
RADIUS_SM = 6
RADIUS_MD = 8
RADIUS_LG = 12

BRAND_BLUE = "#003087"
BRAND_CYAN = "#0071CE"
PRINTER_VENDOR_KEYWORD = "epson"  # matches the device name reported by the system
ACCENT = "#003087"
ACCENT_HOVER = "#004DB3"
SUCCESS = "#27AE60"
DANGER = "#E74C3C"
DESTRUCTIVE = "#E5484D"
SHADOW = "rgba(0,0,0,0.15)"

# Backward-compatible aliases
BG_DARK = BG_APP
BG_CARD = BG_SURFACE
BG_SIDEBAR = BG_SURFACE
BG_LIGHT = BG_MUTED
BG_HOVER = BG_MUTED
TEXT_PRIMARY = FG
TEXT_SECONDARY = FG_MUTED
BORDER = LINE

# Page accent colors
TILE_PRINT = "#9B59B6"
TILE_SCAN = "#27AE60"
TILE_COPY = "#2980B9"
TILE_MAINT = "#E74C3C"

# Motion
DUR_PRESS = 160
DUR_HOVER = 160
DUR_POPUP = 200

FONT_STACK = "'Inter', 'Geist', 'Segoe UI', 'Noto Sans', sans-serif"


def tint(hex_color, alpha=0.10):
    c = QColor(hex_color)
    return f"rgba({c.red()},{c.green()},{c.blue()},{alpha})"


def shade(hex_color, f=0.9):
    c = QColor(hex_color)
    return QColor(
        max(0, min(255, int(c.red() * f))),
        max(0, min(255, int(c.green() * f))),
        max(0, min(255, int(c.blue() * f))),
    ).name()


def ease_out():
    """cubic-bezier(0.23, 1, 0.32, 1)"""
    curve = QEasingCurve(QEasingCurve.Type.BezierSpline)
    curve.addCubicBezierSegment(QPointF(0.23, 1.0), QPointF(0.32, 1.0), QPointF(1.0, 1.0))
    return curve


def _lerp_color(a, b, t):
    return QColor(
        round(a.red() + (b.red() - a.red()) * t),
        round(a.green() + (b.green() - a.green()) * t),
        round(a.blue() + (b.blue() - a.blue()) * t),
        round(a.alpha() + (b.alpha() - a.alpha()) * t),
    )


def _animation(owner, duration, callback):
    """0.0 → 1.0 eased QVariantAnimation; callback receives the current value."""
    anim = QVariantAnimation(owner)
    anim.setDuration(duration)
    anim.setEasingCurve(ease_out())
    anim.setStartValue(0.0)
    anim.setEndValue(1.0)
    anim.valueChanged.connect(lambda v: callback(float(v)))
    return anim


STYLESHEET = f"""
QMainWindow, QWidget#central {{
    background-color: {BG_APP};
}}
QWidget {{
    color: {FG};
    font-family: {FONT_STACK};
    font-size: 13px;
}}

/* ── Legacy nav tile (replaced by SidebarNav in page layout) ── */
QPushButton#navBtn {{
    background: {BG_MUTED};
    border: none;
    color: {FG};
    font-size: 12px;
    font-weight: 600;
    padding: 10px 14px;
    text-align: left;
    border-radius: 0px;
}}

/* ── Primary CTA button ── */
QPushButton#primaryBtn {{
    background: {ACCENT};
    color: white;
    border: none;
    border-radius: {RADIUS_MD}px;
    padding: 9px 24px;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#primaryBtn:hover {{
    background: {ACCENT_HOVER};
}}
QPushButton#primaryBtn:pressed {{
    background: #002060;
}}
QPushButton#primaryBtn:disabled {{
    background: {BG_MUTED};
    color: {FG_SUBTLE};
}}

/* ── Secondary button ── */
QPushButton#secondaryBtn {{
    background: {BG_SURFACE};
    color: {FG};
    border: 1px solid {LINE_STRONG};
    border-radius: {RADIUS_MD}px;
    padding: 8px 18px;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#secondaryBtn:hover {{
    background: {BG_MUTED};
}}
QPushButton#secondaryBtn:pressed {{
    background: {LINE};
}}
QPushButton#secondaryBtn:disabled {{
    background: {BG_MUTED};
    color: {FG_SUBTLE};
}}

/* ── Danger button ── */
QPushButton#dangerBtn {{
    background: {DESTRUCTIVE};
    color: white;
    border: none;
    border-radius: {RADIUS_MD}px;
    padding: 8px 18px;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#dangerBtn:hover {{
    background: #CD3E43;
}}
QPushButton#dangerBtn:pressed {{
    background: #B8363B;
}}
QPushButton#dangerBtn:disabled {{
    background: {BG_MUTED};
    color: {FG_SUBTLE};
}}

/* ── Cards ── */
QFrame#card {{
    background: {BG_SURFACE};
    border-radius: {RADIUS_LG}px;
    border: 1px solid {LINE};
}}
QFrame#previewCard {{
    background: {BG_MUTED};
    border-radius: {RADIUS_LG}px;
    border: 1px solid {LINE};
}}

/* ── Form elements ── */
QLineEdit {{
    background: {BG_SURFACE};
    border: 1px solid {LINE_STRONG};
    border-radius: {RADIUS_MD}px;
    padding: 6px 12px;
    color: {FG};
    min-height: 22px;
    selection-background-color: {tint(ACCENT, 0.2)};
}}
QLineEdit:focus {{
    border: 1px solid {ACCENT};
}}
QComboBox {{
    background: {BG_SURFACE};
    border: 1px solid {LINE_STRONG};
    border-radius: {RADIUS_MD}px;
    padding: 6px 28px 6px 12px;
    color: {FG};
    min-height: 22px;
}}
QComboBox:hover {{
    background: {BG_MUTED};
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
    background: {BG_SURFACE};
    border: 1px solid {LINE};
    border-radius: 0px;
    color: {FG};
    selection-background-color: {BG_MUTED};
    outline: none;
    padding: 0px;
    margin: 0px;
    border-top: none;
    border-bottom: none;
}}
QComboBox QAbstractItemView::item {{
    padding: 6px 12px;
    min-height: 28px;
    border: none;
}}
QComboBox QAbstractItemView::item:selected {{
    background: {BG_MUTED};
    color: {FG};
}}
QComboBox QAbstractScrollArea::viewport {{
    background: {BG_SURFACE};
}}
QComboBox QListView {{
    background: {BG_SURFACE};
    border: none;
    outline: none;
    padding: 0px;
    margin: 0px;
}}
QComboBoxPrivateContainer {{
    background: {BG_SURFACE};
    border: 1px solid {LINE};
    padding: 0px;
    margin: 0px;
}}
QComboBoxPrivateScroller {{
    background: {BG_SURFACE};
}}
QSpinBox, QDoubleSpinBox {{
    background: {BG_SURFACE};
    border: 1px solid {LINE_STRONG};
    border-radius: {RADIUS_MD}px;
    padding: 6px 36px 6px 12px;
    color: {FG};
    min-height: 22px;
}}
QSpinBox:focus, QDoubleSpinBox:focus {{
    border: 1px solid {ACCENT};
}}
QSpinBox::up-button, QDoubleSpinBox::up-button {{
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 26px;
    height: 50%;
    background: {BG_MUTED};
    border: none;
    border-left: 1px solid {LINE};
    border-top-right-radius: {RADIUS_MD}px;
}}
QSpinBox::down-button, QDoubleSpinBox::down-button {{
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 26px;
    height: 50%;
    background: {BG_MUTED};
    border: none;
    border-left: 1px solid {LINE};
    border-bottom-right-radius: {RADIUS_MD}px;
}}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{
    background: {LINE};
}}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
    width: 0; height: 0;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-bottom: 5px solid {FG_MUTED};
}}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
    width: 0; height: 0;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid {FG_MUTED};
}}
QDialog, QMessageBox {{
    background: {BG_SURFACE};
}}
QMenu {{
    background: {BG_SURFACE};
    border: 1px solid {LINE};
    border-radius: {RADIUS_MD}px;
    padding: 4px;
}}
QMenu::item {{
    padding: 6px 12px;
    border-radius: {RADIUS_SM}px;
    color: {FG};
}}
QMenu::item:selected {{
    background: {BG_MUTED};
}}
QMenu::separator {{
    height: 1px;
    background: {LINE};
    margin: 4px 0;
}}
QToolTip {{
    background: {FG};
    color: #FFFFFF;
    border: none;
    border-radius: {RADIUS_SM}px;
    padding: 6px 10px;
    font-size: 12px;
}}

/* ── Labels ── */
QLabel#title {{
    font-size: 22px;
    font-weight: 700;
    letter-spacing: -0.4px;
    color: {FG};
}}
QLabel#subtitle {{
    font-size: 13px;
    color: {FG_MUTED};
}}
QLabel#sectionLabel {{
    font-size: 11px;
    font-weight: 600;
    color: {FG_MUTED};
    letter-spacing: 0.8px;
    text-transform: uppercase;
    border-radius: 0px;
}}
QLabel#pageNum {{
    background: {ACCENT};
    color: white;
    font-size: 10px;
    font-weight: 600;
    border-radius: 8px;
    padding: 2px 7px;
    min-width: 18px;
}}
QLabel#badge {{
    background: {tint(ACCENT, 0.08)};
    color: {ACCENT};
    font-size: 11px;
    font-weight: 600;
    border-radius: {RADIUS_SM}px;
    border: 1px solid {tint(ACCENT, 0.2)};
    padding: 2px 7px;
}}

/* ── Progress bars ── */
QProgressBar {{
    background: {BG_MUTED};
    border-radius: 3px;
    max-height: 6px;
    min-height: 6px;
    text-align: center;
    border: none;
}}
QProgressBar::chunk {{
    background: {ACCENT};
    border-radius: 3px;
}}

/* ── Scrollbars ── */
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px 0;
}}
QScrollBar::handle:vertical {{
    background: {LINE_STRONG};
    border-radius: 4px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: {FG_SUBTLE};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; width: 0; border: none; background: none; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QScrollBar:horizontal {{
    background: transparent;
    height: 8px;
    margin: 0 2px;
}}
QScrollBar::handle:horizontal {{
    background: {LINE_STRONG};
    border-radius: 4px;
    min-width: 24px;
}}
QScrollBar::handle:horizontal:hover {{
    background: {FG_SUBTLE};
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; height: 0; border: none; background: none; }}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: transparent; }}

/* ── Checkboxes (Switch paints itself) ── */
QCheckBox {{
    spacing: 8px;
    color: {FG};
    font-size: 13px;
    background: transparent;
}}

/* ── Sliders ── */
QSlider::groove:horizontal {{
    background: {BG_MUTED};
    height: 4px;
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    background: white;
    border: 2px solid {ACCENT};
    width: 14px;
    height: 14px;
    border-radius: 7px;
    margin: -6px 0;
}}
QSlider::handle:horizontal:hover {{
    background: {ACCENT};
    border: 2px solid white;
}}
QSlider::sub-page:horizontal {{
    background: {ACCENT};
    border-radius: 2px;
}}
"""


# ==== I18N ====
def _detect_language():
    """Ayardan ("auto"/"tr"/"en") etkin dili çözer; QApplication gerekmez."""
    try:
        setting = str(QSettings("et-2920", "et-2920").value("language", "auto"))
    except Exception:
        setting = "auto"
    if setting in ("tr", "en"):
        return setting
    try:
        return "tr" if QLocale.system().name().lower().startswith("tr") else "en"
    except Exception:
        return "en"


LANG = _detect_language()


def _(text, **kw):
    """Türkçe kaynak metin anahtardır; LANG == "en" ise EN sözlüğünden çevrilir."""
    out = EN.get(text, text) if LANG == "en" else text
    return out.format(**kw) if kw else out


def set_language(code):
    """Dil tercihini ("auto"/"tr"/"en") QSettings'e yazar (uygulama yeniden başlayınca geçerli olur)."""
    if code not in ("auto", "tr", "en"):
        code = "auto"
    st = QSettings("et-2920", "et-2920")
    st.setValue("language", code)
    st.sync()


def current_language_setting():
    try:
        v = str(QSettings("et-2920", "et-2920").value("language", "auto"))
    except Exception:
        return "auto"
    return v if v in ("auto", "tr", "en") else "auto"


EN_MAIN = {  # Paket 1 (bu paket)
    "ET-2920 — Kontrol Paneli": "ET-2920 — Control Panel",
    "Kontrol Paneli": "Control Panel",
    "⌘K  Komutlar": "⌘K  Commands",
    "Yazdır": "Print",
    "Tara": "Scan",
    "Kopyala": "Copy",
    "Bakım": "Maintenance",
    "Mürekkep": "Ink",
    "Mürekkep Seviyeleri": "Ink Levels",
    "Siyah": "Black",
    "Sarı": "Yellow",
    "Bilgi alınamadı": "Information unavailable",
    "Kapat": "Close",
    "Yazıcı kontrol ediliyor...": "Checking printer...",
    "CUPS bulunamadı": "CUPS not found",
    "Yazıcı bulunamadı": "Printer not found",
    "CUPS bağlantı hatası": "CUPS connection error",
    "{name} sayfasına git": "Go to {name} page",
    "Sayfa": "Page",
    "Yazdırmak için dosya seç": "Choose a file to print",
    "Yazıcı listesini yenile": "Refresh printer list",
    "Nozul testi yazdır": "Print nozzle test",
    "Baş temizlemeyi başlat": "Start head cleaning",
    "Hizalama sayfası yazdır": "Print alignment page",
    "Dili değiştir: English": "Switch language: English",
    "Dil": "Language",
    "Dil değiştirildi": "Language changed",
    "Uygulama yeniden başlatılsın mı? Taranan kaydedilmemiş sayfalar kaybolur.": "Restart the app now? Unsaved scanned pages will be lost.",
    "Dil değiştirilemedi: {err}": "Could not change the language: {err}",
    "Nozzle kontrol sayfası yazdırıldı.": "Nozzle check page printed.",
    "Hata: {err}": "Error: {err}",
    "Kafa temizleme işlemi başlatıldı.": "Head cleaning started.",
    "CUPS kullanılamıyor.": "CUPS is not available.",
    "Hizalama sayfası yazdırıldı. Çıktıya göre hizalama değerini giriniz.": "Alignment page printed. Enter the alignment value based on the printout.",
    "Bilinmeyen işlem.": "Unknown operation.",
    "Yazıcı Bakımı": "Printer Maintenance",
    "Yazıcı kafasını temizleyin, hizalayın ve test edin.": "Clean, align and test the print head.",
    "Nozzle Kontrol Sayfası Yazdır": "Print Nozzle Check Page",
    "Nozzle Kontrolü": "Nozzle Check",
    "Yazıcı kafasının tıkalı olup olmadığını kontrol eder. Test sayfası yazdırır.": "Checks whether the print head is clogged. Prints a test page.",
    "Kafa Temizlemeyi Başlat": "Start Head Cleaning",
    "Kafa Temizleme": "Head Cleaning",
    "Tıkalı kafa memelerini temizler. Mürekkep tüketir, gerektiğinde kullanın.": "Clears clogged nozzles. Uses ink, so run it only when needed.",
    "⚠ Bu işlem mürekkep tüketir.": "⚠ This operation uses ink.",
    "Hizalama Sayfası Yazdır": "Print Alignment Page",
    "Kafa Hizalama": "Head Alignment",
    "Çift çizgi veya bulanık baskı sorunlarını giderir. Test sayfası yazdırıp hizalama değerini girersiniz.": "Fixes double lines and blurry prints. Print a test page, then enter the alignment value.",
    "İşlem çalışıyor...": "Operation in progress...",
    "Yazıcı bulunamadı.": "Printer not found.",
    "python-sane kuruluyor...": "Installing python-sane...",
    "paru ile deneniyor...": "Trying with paru...",
    "Tarama özelliği için <b>python-sane</b> paketi gerekiyor.\nŞimdi kurmak ister misiniz?": "Scanning requires the <b>python-sane</b> package.\nWould you like to install it now?",
    "Atla (Tarama olmadan devam et)": "Skip (continue without scanning)",
    "↓  Kur ve Devam Et": "↓  Install and Continue",
    "✓Kurulum tamamlandı!": "✓Installation complete!",
    "✗Kurulum başarısız. Atla'ya basarak devam edebilirsiniz.": "✗Installation failed. Press Skip to continue.",
    "Komut ara…": "Search commands…",
    "Sonuç yok": "No results",
}
EN_PRINT_COPY = {
    "python-cups kurulu değil.": "python-cups is not installed.",
    "PDF veya görüntü dosyasını sürükleyin veya tıklayın": "Drag a PDF or image file here, or click",
    "Dosya Seç": "Choose File",
    "Tüm Desteklenen Dosyalar": "All Supported Files",
    "Resimler": "Images",
    "Tüm Dosyalar": "All Files",
    "Dosyalarınızı kolayca yazıcıya gönderin": "Send your files to the printer with ease",
    "YAZICI": "PRINTER",
    "KOPYA SAYISI": "COPIES",
    "KAĞIT BOYUTU": "PAPER SIZE",
    "YÖN": "ORIENTATION",
    "Dikey (Portrait)": "Portrait",
    "Yatay (Landscape)": "Landscape",
    "BASKI KALİTESİ (DPI)": "PRINT QUALITY (DPI)",
    "75 DPI (Taslak)": "75 DPI (Draft)",
    "300 DPI (Normal)": "300 DPI (Normal)",
    "600 DPI (Yüksek)": "600 DPI (High)",
    "2400 DPI (En Yüksek)": "2400 DPI (Highest)",
    "Renkli Yazdır": "Print in Color",
    "Çift Taraflı": "Double-Sided",
    "Önce bir dosya seçin": "Choose a file first",
    "Yazdırmak için bir dosya sürükleyin veya seçin.": "Drag or choose a file to print.",
    "Sistemde tanımlı bir yazıcı yok.": "No printer is set up on this system.",
    "Yazdırılıyor...": "Printing...",
    "Yazdırma kuyruğuna eklendi": "Added to the print queue",
    "Yazdırma başarısız": "Printing failed",
    "Belgeyi tarayın ve anında yazdırın": "Scan a document and print it instantly",
    "Ayarla": "Set up",
    "KALİTE (DPI)": "QUALITY (DPI)",
    "Renkli Kopyala": "Copy in Color",
    "Kopyalamaya Başla": "Start Copying",
    "Taranıyor...": "Scanning...",
    "Kopyalama tamamlandı": "Copy complete",
    "Kopyalama başarısız": "Copy failed",
}
EN_SCAN = {  # Paket 4: ScanPage, PageThumb, CropOverlay, PageEditDialog, ScanWorker
    "Pillow kurulu değil.\nTerminalde: pip install Pillow": "Pillow is not installed.\nIn a terminal run: pip install Pillow",
    "Tarayıcı bulunamadı.\nYazıcının açık ve aynı ağda olduğundan emin olun.": "Scanner not found.\nMake sure the printer is on and connected to the same network.",
    "Tarama hatası:\n{detail}": "Scan error:\n{detail}",
    "Tarayıcı yanıt vermedi (zaman aşımı).": "The scanner did not respond (timed out).",
    "Sayfa {n}": "Page {n}",
    "Sürükle: kesim alanı seç": "Drag to select a crop area",
    "Sayfa Düzenle — Sayfa {n}": "Edit Page — Page {n}",
    "ÖNİZLEME": "PREVIEW",
    "DÖNDÜRME": "ROTATION",
    "GÖRÜNTÜ AYARLARI": "IMAGE ADJUSTMENTS",
    "↺ Sol": "↺ Left",
    "↻ Sağ": "↻ Right",
    "Sıfırla": "Reset",
    "Parlaklık": "Brightness",
    "Kontrast": "Contrast",
    "Keskinlik": "Sharpness",
    "Tüm Ayarları Sıfırla": "Reset All Adjustments",
    "✂  Kırpma Modunu Aç": "✂  Enable Crop Mode",
    "✂  Kırpma Modunu Kapat": "✂  Disable Crop Mode",
    "İptal": "Cancel",
    "⬡  Tüm Sayfalara Uygula": "⬡  Apply to All Pages",
    "✔  Bu Sayfaya Uygula": "✔  Apply to This Page",
    "Belge veya fotoğraflarınızı tarayın": "Scan your documents or photos",
    "Taramak için aşağıdaki butona tıklayın": "Click the button below to scan",
    "Önizleme burada görünecek": "Preview will appear here",
    "ÇÖZÜNÜRLÜK": "RESOLUTION",
    "RENK MODU": "COLOR MODE",
    "SAYFA BOYUTU": "PAGE SIZE",
    "GECİKME (sn)": "DELAY (s)",
    "Renkli": "Color",
    "Gri Tonlama": "Grayscale",
    "Siyah Beyaz": "Black & White",
    "Otomatik": "Auto",
    "SAYFALAR": "PAGES",
    "SAYFA SIRALAMA İŞLEMLERİ": "PAGE ORDER OPERATIONS",
    "⇄  Birleştir (Çift taraflı)": "⇄  Interleave (Double-sided)",
    "⇄↩  Ters Birleştir": "⇄↩  Reverse Interleave",
    "↕₁  Tek Sayfaları Döndür": "↕₁  Rotate Odd Pages",
    "↕₂  Çift Sayfaları Döndür": "↕₂  Rotate Even Pages",
    "⇅  Sırayı Tersine Çevir": "⇅  Reverse Order",
    "Uygulanacak sayfa işlemini seçin": "Choose the page operation to apply",
    "Uygula": "Apply",
    "✏  Seçili Sayfayı Düzenle": "✏  Edit Selected Page",
    "⬡  Tüm Sayfaları Düzenle": "⬡  Edit All Pages",
    "◎  Yeni Sayfa Tara": "◎  Scan New Page",
    "➕  Sayfa Ekle": "➕  Add Page",
    "↓  Tümünü Kaydet": "↓  Save All",
    "⏳  {delay} saniye bekleniyor...": "⏳  Waiting {delay} seconds...",
    "Taranıyor...": "Scanning...",
    "Yeni sayfa taranıyor...": "Scanning new page...",
    "✓Tarama tamamlandı": "✓Scan complete",
    "Tarama tamamlandı": "Scan complete",
    "✓{n} sayfa tarandı": "✓{n} pages scanned",
    "{n} sayfa": "{n} pages",
    "✓Çift taraflı birleştirme yapıldı": "✓Pages interleaved for double-sided scan",
    "✓Ters çift taraflı birleştirme yapıldı": "✓Pages reverse-interleaved for double-sided scan",
    "✓Tek sayfalar döndürüldü": "✓Odd pages rotated",
    "✓Çift sayfalar döndürüldü": "✓Even pages rotated",
    "✓Sayfa sırası tersine çevrildi": "✓Page order reversed",
    "✓Tüm sayfalara uygulandı": "✓Applied to all pages",
    "✓Sayfa güncellendi": "✓Page updated",
    "Tarama başarısız": "Scan failed",
    "Kaydet": "Save",
    "✓Kaydedildi: {name}": "✓Saved: {name}",
    "Kaydedildi": "Saved",
}
EN = {**EN_MAIN, **EN_PRINT_COPY, **EN_SCAN}


def card(parent=None):
    f = QFrame(parent)
    f.setObjectName("card")
    return f


def _find_scanner():
    """Return the best scanner device string from scanimage -L."""
    try:
        out = subprocess.check_output(["scanimage", "-L"], stderr=subprocess.DEVNULL, text=True)
        for line in out.splitlines():
            if PRINTER_VENDOR_KEYWORD in line.lower() or "airscan" in line.lower() or "escl" in line.lower():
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
            self.error.emit(_("Pillow kurulu değil.\nTerminalde: pip install Pillow"))
            return

        device = _find_scanner()
        if not device:
            self.error.emit(_("Tarayıcı bulunamadı.\nYazıcının açık ve aynı ağda olduğundan emin olun."))
            return

        self.progress.emit(20)

        # İçsel anahtarlar dil bağımsızdır; Türkçe adlar CopyPage'in eski çağrısı için korunur.
        mode_map = {"color": "Color", "gray": "Gray", "lineart": "Lineart",
                    "Renkli": "Color", "Gri Tonlama": "Gray", "Siyah Beyaz": "Lineart"}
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
                self.error.emit(_("Tarama hatası:\n{detail}", detail=proc.stderr.strip() or proc.stdout.strip()))
                return
            img = Image.open(tmp.name).copy()
            os.unlink(tmp.name)
            self.progress.emit(100)
            self.finished.emit(img)
        except subprocess.TimeoutExpired:
            self.error.emit(_("Tarayıcı yanıt vermedi (zaman aşımı)."))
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
            self.finished.emit(False, _("python-cups kurulu değil."))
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


class Button(QPushButton):
    """Painted button: primary / secondary / outline / ghost / destructive."""

    def __init__(self, text="", variant="primary", accent=None, parent=None):
        super().__init__(text, parent)
        self._variant = variant
        self._accent = accent or ACCENT
        self._hover_t = 0.0
        self._press_t = 0.0
        self.setMinimumHeight(36)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._hover_anim = _animation(self, DUR_HOVER, self._set_hover)
        self._press_anim = _animation(self, DUR_PRESS, self._set_press)

    # ── API ──
    def setVariant(self, v):
        self._variant = v
        self.update()

    def setAccent(self, hex_color):
        self._accent = hex_color
        self.update()

    # ── helpers ──
    def _set_hover(self, v):
        self._hover_t = v
        self.update()

    def _set_press(self, v):
        self._press_t = v
        self.update()

    def _run(self, anim, target, attr):
        anim.stop()
        start = getattr(self, attr)
        anim.setStartValue(start)
        anim.setEndValue(target)
        anim.start()

    def _btn_font(self):
        f = QFont(self.font())
        f.setPixelSize(13)
        f.setWeight(QFont.Weight.DemiBold)
        return f

    def _colors(self):
        v = self._variant
        if not self.isEnabled():
            c = QColor(BG_MUTED)
            return c, c, QColor(FG_SUBTLE), None
        if v == "primary":
            return QColor(self._accent), QColor(shade(self._accent, 0.9)), QColor("#FFFFFF"), None
        if v == "destructive":
            return QColor(DESTRUCTIVE), QColor(shade(DESTRUCTIVE, 0.9)), QColor("#FFFFFF"), None
        if v == "outline":
            return QColor(BG_SURFACE), QColor(BG_MUTED), QColor(FG), QColor(LINE_STRONG)
        if v == "ghost":
            t = QColor(BG_MUTED)
            t.setAlpha(0)
            return t, QColor(BG_MUTED), QColor(FG), None
        return QColor(BG_MUTED), QColor(LINE), QColor(FG), None  # secondary

    def sizeHint(self):
        fm = QFontMetrics(self._btn_font())
        w = fm.horizontalAdvance(self.text()) + 32
        if not self.icon().isNull():
            w += self.iconSize().width() + (6 if self.text() else 0)
        return QSize(max(w, 36), 36)

    def minimumSizeHint(self):
        return self.sizeHint()

    # ── events ──
    def enterEvent(self, e):
        self._run(self._hover_anim, 1.0, "_hover_t")
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._run(self._hover_anim, 0.0, "_hover_t")
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._run(self._press_anim, 1.0, "_press_t")
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        self._run(self._press_anim, 0.0, "_press_t")
        super().mouseReleaseEvent(e)

    def focusInEvent(self, e):
        super().focusInEvent(e)
        self.update()

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.update()

    def paintEvent(self, event):
        base, hover, fg, border = self._colors()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        scale = 1.0 - 0.03 * self._press_t
        c = QPointF(self.width() / 2, self.height() / 2)
        p.translate(c)
        p.scale(scale, scale)
        p.translate(-c)

        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if self.hasFocus() and self.isEnabled() and self.focusPolicy() != Qt.FocusPolicy.NoFocus:
            ring = QColor(self._accent)
            ring.setAlpha(89)
            p.setPen(QPen(ring, 3))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rect.adjusted(-1, -1, 1, 1), RADIUS_MD + 1, RADIUS_MD + 1)

        p.setBrush(_lerp_color(base, hover, self._hover_t))
        if border is not None:
            p.setPen(QPen(border, 1))
        else:
            p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(rect, RADIUS_MD, RADIUS_MD)

        p.setPen(fg)
        p.setFont(self._btn_font())
        fm = p.fontMetrics()
        tw = fm.horizontalAdvance(self.text())
        icon = self.icon()
        iw = self.iconSize().width() if not icon.isNull() else 0
        gap = 6 if (iw and self.text()) else 0
        x = (self.width() - (iw + gap + tw)) / 2
        if iw:
            ih = self.iconSize().height()
            mode = QIcon.Mode.Normal if self.isEnabled() else QIcon.Mode.Disabled
            pm = icon.pixmap(self.iconSize(), mode)
            p.drawPixmap(int(x), int((self.height() - ih) / 2), pm)
            x += iw + gap
        p.drawText(QRectF(x, 0, tw + 2, self.height()),
                   Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())
        p.end()


class Switch(QCheckBox):
    """36x20 pill switch with animated thumb."""

    def __init__(self, text="", accent=None, parent=None):
        super().__init__(text, parent)
        self._accent = accent or ACCENT
        self._t = 1.0 if self.isChecked() else 0.0
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(24)
        self._anim = _animation(self, DUR_HOVER, self._set_t)
        self.toggled.connect(self._animate)

    def setAccent(self, hex_color):
        self._accent = hex_color
        self.update()

    def _set_t(self, v):
        self._t = v
        self.update()

    def _animate(self, checked):
        self._anim.stop()
        self._anim.setStartValue(self._t)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def _text_font(self):
        f = QFont(self.font())
        f.setPixelSize(13)
        return f

    def sizeHint(self):
        w = 36
        if self.text():
            w += 8 + QFontMetrics(self._text_font()).horizontalAdvance(self.text()) + 2
        return QSize(w, 24)

    def minimumSizeHint(self):
        return self.sizeHint()

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        y = (self.height() - 20) / 2
        track = QRectF(0, y, 36, 20)
        off = QColor(LINE_STRONG)
        on = QColor(self._accent)
        if not self.isEnabled():
            off.setAlpha(120)
            on.setAlpha(120)
        if self.hasFocus():
            ring = QColor(self._accent)
            ring.setAlpha(89)
            p.setPen(QPen(ring, 3))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(track.adjusted(-1, -1, 1, 1), 11, 11)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_lerp_color(off, on, self._t))
        p.drawRoundedRect(track, 10, 10)
        tx = 2 + 16 * self._t
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QRectF(tx, y + 2, 16, 16))
        if self.text():
            p.setPen(QColor(FG) if self.isEnabled() else QColor(FG_SUBTLE))
            p.setFont(self._text_font())
            p.drawText(QRectF(44, 0, self.width() - 44, self.height()),
                       Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())
        p.end()


class RoundCheckBox(Switch):
    """Legacy name for Switch."""

    def __init__(self, text="", parent=None):
        super().__init__(text, None, parent)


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
            popup.setStyleSheet(f"background: {BG_SURFACE}; border: 1px solid {LINE}; padding: 0; margin: 0;")
            self._styled_popup = popup

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = QColor(FG_MUTED) if self.isEnabled() else QColor(FG_SUBTLE)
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


class _CounterButton(QPushButton):
    """Square (no radius) accent button with 120ms hover/press colour transition."""

    def __init__(self, text, color, parent=None):
        super().__init__(text, parent)
        self._color = color
        self._t = 0.0
        self._pressed_t = 0.0
        self.setFixedSize(34, 36)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(120)
        self._anim.setEasingCurve(ease_out())
        self._anim.valueChanged.connect(self._on_anim)
        self._target = 0.0

    def _on_anim(self, v):
        self._t = float(v)
        self.update()

    def _go(self, target):
        self._anim.stop()
        self._anim.setStartValue(self._t)
        self._anim.setEndValue(target)
        self._anim.start()

    def enterEvent(self, e):
        self._go(1.0)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._go(0.0)
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        self._pressed_t = 1.0
        self.update()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        self._pressed_t = 0.0
        self.update()
        super().mouseReleaseEvent(e)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        r = QRectF(self.rect())
        if self.isEnabled():
            base = QColor(self._color)
            hov = QColor(shade(self._color, 0.88))
            bg = _lerp_color(base, hov, self._t)
            if self._pressed_t:
                bg = QColor(shade(self._color, 0.78))
            fg = QColor("#FFFFFF")
        else:
            bg = QColor(BG_MUTED)
            fg = QColor(FG_SUBTLE)
        p.fillRect(r, bg)
        p.setPen(QPen(QColor(LINE_STRONG), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(r.adjusted(0.5, 0.5, -0.5, -0.5))
        f = QFont(self.font())
        f.setPixelSize(16)
        f.setWeight(QFont.Weight.Bold)
        p.setFont(f)
        p.setPen(fg)
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, self.text())
        p.end()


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

        self._btn_dec = _CounterButton("−", color)
        self._btn_inc = _CounterButton("+", color)

        # Square number field: no radius, no accent, thin LINE border.
        self._frame = QFrame()
        self._frame.setObjectName("counterField")
        self._frame.setFixedHeight(36)
        self._frame.setMinimumWidth(50)
        self._frame.setStyleSheet(
            f"QFrame#counterField {{ background: {BG_SURFACE}; border: 1px solid {LINE}; border-radius: 0px; }}"
        )
        fl = QHBoxLayout(self._frame)
        fl.setContentsMargins(0, 0, 0, 0)
        self._lbl = AnimatedNumber(self._value)
        self._lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl.setPixelSize(14)
        self._lbl.setColor(FG)
        fl.addWidget(self._lbl)

        lay.addWidget(self._btn_dec)
        lay.addWidget(self._frame, 1)
        lay.addWidget(self._btn_inc)

        self._btn_dec.clicked.connect(self._decrement)
        self._btn_inc.clicked.connect(self._increment)
        self._update_buttons()

    def _decrement(self):
        if self._value > self._min:
            self._value -= 1
            self._lbl.setValue(self._value)
            self._update_buttons()
            self.valueChanged.emit(self._value)

    def _increment(self):
        if self._value < self._max:
            self._value += 1
            self._lbl.setValue(self._value)
            self._update_buttons()
            self.valueChanged.emit(self._value)

    def _update_buttons(self):
        self._btn_dec.setEnabled(self._value > self._min)
        self._btn_inc.setEnabled(self._value < self._max)

    def value(self):
        return self._value

    def setValue(self, v):
        self._value = max(self._min, min(self._max, v))
        self._lbl.setValue(self._value)
        self._update_buttons()


class SidebarNav(QWidget):
    """Side menu with a gliding hover/active indicator."""
    currentChanged = pyqtSignal(int)

    ROW_H = 44
    PAD_Y = 8

    def __init__(self, items, parent=None):
        super().__init__(parent)
        self._items = list(items)
        self._current = 0
        self._hover = -1
        self._ind_y = float(self._row_y(0))
        self.setFixedWidth(132)
        self.setMinimumHeight(self.PAD_Y * 2 + self.ROW_H * len(self._items))
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(250)
        self._anim.setEasingCurve(ease_out())
        self._anim.valueChanged.connect(self._on_glide)

    def _row_y(self, i):
        return self.PAD_Y + i * self.ROW_H

    def _on_glide(self, v):
        self._ind_y = float(v)
        self.update()

    def _glide_to(self, i):
        target = float(self._row_y(max(0, i)))
        if abs(target - self._ind_y) < 0.5:
            return
        self._anim.stop()
        self._anim.setStartValue(self._ind_y)
        self._anim.setEndValue(target)
        self._anim.start()

    def _row_at(self, pos):
        i = (int(pos.y()) - self.PAD_Y) // self.ROW_H
        return i if 0 <= i < len(self._items) and pos.y() >= self.PAD_Y else -1

    def current(self):
        return self._current

    def setCurrent(self, i):
        if not (0 <= i < len(self._items)) or i == self._current:
            return
        self._current = i
        if self._hover < 0:
            self._glide_to(i)
        self.update()

    def mouseMoveEvent(self, e):
        i = self._row_at(e.position())
        if i != self._hover:
            self._hover = i
            self._glide_to(i if i >= 0 else self._current)
            self.update()

    def leaveEvent(self, e):
        self._hover = -1
        self._glide_to(self._current)
        self.update()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        i = self._row_at(e.position())
        if i >= 0 and e.button() == Qt.MouseButton.LeftButton:
            changed = i != self._current
            self._current = i
            self.update()
            if changed:
                self.currentChanged.emit(i)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        p.fillRect(self.rect(), QColor(BG_SURFACE))
        p.fillRect(QRectF(self.width() - 1, 0, 1, self.height()), QColor(LINE))

        # gliding indicator
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(BG_MUTED))
        p.drawRoundedRect(QRectF(8, self._ind_y + 2, self.width() - 17, self.ROW_H - 4), RADIUS_MD, RADIUS_MD)

        icon_font = QFont(self.font())
        icon_font.setPixelSize(16)
        label_font = QFont(self.font())
        label_font.setPixelSize(13)
        label_font.setWeight(QFont.Weight.Medium)

        for i, (icon, label, accent) in enumerate(self._items):
            y = self._row_y(i)
            active = i == self._current
            if active:
                col = QColor(accent)
            elif i == self._hover:
                col = QColor(FG)
            else:
                col = QColor(FG_MUTED)
            if active:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(col)
                p.drawRoundedRect(QRectF(0, y + 12, 3, self.ROW_H - 24), 1.5, 1.5)
            p.setPen(col)
            p.setFont(icon_font)
            p.drawText(QRectF(18, y, 22, self.ROW_H), Qt.AlignmentFlag.AlignCenter, icon)
            p.setFont(label_font)
            p.drawText(QRectF(46, y, self.width() - 52, self.ROW_H),
                       Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, label)
        p.end()


class StatusDot(QLabel):
    """Status dot; pulses softly while online."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(18, 18)
        self._online = False
        self._pulse = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(2000)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setLoopCount(-1)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_pulse)
        self.setOnline(False)

    def _on_pulse(self, v):
        self._pulse = float(v)
        self.update()

    def setOnline(self, online):
        self._online = bool(online)
        if self._online:
            if self._anim.state() != QVariantAnimation.State.Running:
                self._anim.start()
        else:
            self._anim.stop()
            self._pulse = 0.0
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = QColor(SUCCESS if self._online else DANGER)
        c = QPointF(self.width() / 2, self.height() / 2)
        if self._online:
            ring = QColor(color)
            ring.setAlphaF(0.45 * (1.0 - self._pulse))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(ring)
            r = 5 + 4 * self._pulse
            p.drawEllipse(c, r, r)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawEllipse(c, 5, 5)
        p.end()


class DropZone(QLabel):
    """Drag-and-drop file zone that also responds to clicks."""
    file_dropped = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumHeight(80)
        self._file_mode = False
        self._t = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(150)
        self._anim.setEasingCurve(ease_out())
        self._anim.valueChanged.connect(self._on_anim)
        self._set_idle()

    def _on_anim(self, v):
        self._t = float(v)
        self.update()

    def _go(self, target):
        self._anim.stop()
        self._anim.setStartValue(self._t)
        self._anim.setEndValue(target)
        self._anim.start()

    def _apply_text_style(self, color, size=12):
        self.setStyleSheet(
            f"QLabel {{ background: transparent; border: none; color: {color};"
            f" font-size: {size}px; padding: 12px; }}"
        )

    def _set_idle(self):
        self._file_mode = False
        self._apply_text_style(FG_MUTED)
        self.setText("○\n\n" + _("PDF veya görüntü dosyasını sürükleyin veya tıklayın"))
        self.update()

    def enterEvent(self, e):
        self._go(1.0)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._go(0.0)
        super().leaveEvent(e)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if self._file_mode:
            p.setBrush(QColor(BG_SURFACE))
            p.setPen(QPen(QColor(SUCCESS), 1.5))
        else:
            accent = QColor(ACCENT)
            fill = QColor(BG_SURFACE)
            soft = QColor(accent)
            soft.setAlphaF(0.06)
            # tint over surface
            fill = _lerp_color(fill, QColor(
                round(255 + (accent.red() - 255) * 0.06),
                round(255 + (accent.green() - 255) * 0.06),
                round(255 + (accent.blue() - 255) * 0.06)), self._t)
            pen = QPen(_lerp_color(QColor(LINE_STRONG), accent, self._t), 1.5)
            pen.setStyle(Qt.PenStyle.CustomDashLine)
            pen.setDashPattern([4, 4])
            p.setBrush(fill)
            p.setPen(pen)
        p.drawRoundedRect(rect, RADIUS_LG, RADIUS_LG)
        p.end()
        super().paintEvent(event)

    def mousePressEvent(self, event):
        app = QApplication.instance()
        _ss = app.styleSheet()
        app.setStyleSheet("")
        dlg = QFileDialog(self, _("Dosya Seç"), os.path.expanduser("~"))
        dlg.setNameFilter(
            _("Tüm Desteklenen Dosyalar") + " (*.pdf *.png *.jpg *.jpeg *.txt *.odt *.docx);;"
            "PDF (*.pdf);;" + _("Resimler") + " (*.png *.jpg *.jpeg);;" + _("Tüm Dosyalar") + " (*)"
        )
        result = dlg.exec()
        app.setStyleSheet(_ss)
        path = dlg.selectedFiles()[0] if result else None
        if path:
            self.file_dropped.emit(path)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self._go(1.0)

    def dragLeaveEvent(self, event):
        self._go(1.0 if self.underMouse() else 0.0)

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            self.file_dropped.emit(path)
        self.dragLeaveEvent(event)

    def show_file(self, name):
        self._file_mode = True
        self._apply_text_style(SUCCESS, 11)
        self.setText(f"▪\n\n{name}")
        self.update()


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
        title = QLabel(_("Yazdır"))
        title.setObjectName("title")
        title_row.addWidget(title)
        badge = QLabel("PRINT")
        badge.setStyleSheet(f"""
            background: {tint(TILE_PRINT, 0.12)}; color: {TILE_PRINT}; font-size: 11px;
            font-weight: 600; border-radius: 999px; padding: 2px 10px;
            border: none;
        """)
        title_row.addWidget(badge)
        title_row.addStretch()
        layout.addLayout(title_row)

        sub = QLabel(_("Dosyalarınızı kolayca yazıcıya gönderin"))
        sub.setObjectName("subtitle")
        layout.addWidget(sub)

        # Drag-and-drop file zone
        self.drop_zone = DropZone()
        self.drop_zone.file_dropped.connect(self._on_file_selected)
        layout.addWidget(self.drop_zone)

        # Settings in two columns
        settings_card = card()
        settings_card.setStyleSheet(f"""
            QFrame#card {{ background: {BG_SURFACE}; border: 1px solid {LINE};
                          border-radius: {RADIUS_LG}px; }}
            QLabel#sectionLabel {{ border-radius: 0px; border: none; background: transparent; }}
        """)
        sg = QVBoxLayout(settings_card)
        sg.setContentsMargins(14, 10, 14, 10)
        sg.setSpacing(8)

        # Row: printer + copies
        row1 = QHBoxLayout()
        row1.setSpacing(10)

        col_printer = QVBoxLayout()
        lbl = QLabel(_("YAZICI")); lbl.setObjectName("sectionLabel")
        self.printer_combo = StyledComboBox()
        self.printer_combo.view().setFrameShape(QFrame.Shape.NoFrame)
        col_printer.addWidget(lbl)
        col_printer.addWidget(self.printer_combo)
        row1.addLayout(col_printer, 2)

        col_copies = QVBoxLayout()
        lbl2 = QLabel(_("KOPYA SAYISI")); lbl2.setObjectName("sectionLabel")
        self.copies_spin = CounterWidget(minimum=1, maximum=99, color=TILE_PRINT)
        col_copies.addWidget(lbl2)
        col_copies.addWidget(self.copies_spin)
        row1.addLayout(col_copies, 1)

        sg.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(10)

        col_paper = QVBoxLayout()
        lbl3 = QLabel(_("KAĞIT BOYUTU")); lbl3.setObjectName("sectionLabel")
        self.paper_combo = StyledComboBox()
        self.paper_combo.view().setFrameShape(QFrame.Shape.NoFrame)
        self.paper_combo.addItems(["A4", "A5", "A3", "Letter", "Legal"])
        col_paper.addWidget(lbl3)
        col_paper.addWidget(self.paper_combo)
        row2.addLayout(col_paper, 1)

        col_orient = QVBoxLayout()
        lbl4 = QLabel(_("YÖN")); lbl4.setObjectName("sectionLabel")
        self.orient_combo = StyledComboBox()
        self.orient_combo.view().setFrameShape(QFrame.Shape.NoFrame)
        self.orient_combo.addItems([_("Dikey (Portrait)"), _("Yatay (Landscape)")])
        col_orient.addWidget(lbl4)
        col_orient.addWidget(self.orient_combo)
        row2.addLayout(col_orient, 1)

        sg.addLayout(row2)

        # Row: quality + checkboxes  (right column)
        row3 = QHBoxLayout()
        row3.setSpacing(10)

        col_quality = QVBoxLayout()
        lbl5 = QLabel(_("BASKI KALİTESİ (DPI)")); lbl5.setObjectName("sectionLabel")
        self.quality_combo = StyledComboBox()
        self.quality_combo.view().setFrameShape(QFrame.Shape.NoFrame)
        self.quality_combo.addItems([_("75 DPI (Taslak)"), "150 DPI", _("300 DPI (Normal)"), _("600 DPI (Yüksek)"), "1200 DPI", _("2400 DPI (En Yüksek)")])
        self.quality_combo.setCurrentIndex(2)
        col_quality.addWidget(lbl5)
        col_quality.addWidget(self.quality_combo)
        row3.addLayout(col_quality, 1)

        col_checks = QVBoxLayout()
        col_checks.addSpacing(14)
        self.color_check = Switch(_("Renkli Yazdır"), accent=TILE_PRINT)
        self.color_check.setChecked(True)
        self.duplex_check = Switch(_("Çift Taraflı"), accent=TILE_PRINT)
        col_checks.addWidget(self.color_check)
        col_checks.addWidget(self.duplex_check)
        row3.addLayout(col_checks, 1)

        sg.addLayout(row3)
        layout.addWidget(settings_card)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet(f"color: {FG_MUTED};")
        layout.addWidget(self.status_label)

        layout.addStretch()
        scroll.setWidget(content)
        outer.addWidget(scroll)

        # Print button + copies at bottom, fixed outside scroll
        bottom = QWidget()
        bottom.setObjectName("bottomBar")
        bottom.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        bottom.setStyleSheet(f"QWidget#bottomBar {{ background: {BG_APP}; border-top: 1px solid {LINE}; }}")
        bl = QHBoxLayout(bottom)
        bl.setContentsMargins(16, 8, 16, 12)
        bl.setSpacing(10)

        self.print_btn = Button("▷  " + _("Yazdır"), "primary", accent=TILE_PRINT)
        self.print_btn.clicked.connect(self._print)
        self.print_btn.setMinimumHeight(40)
        bl.addWidget(self.print_btn, 1)

        outer.addWidget(bottom)

    def _load_printers(self):
        self.printer_combo.clear()
        if not CUPS_AVAILABLE:
            self.printer_combo.addItem(_("CUPS bulunamadı"))
            return
        try:
            conn = cups.Connection()
            printers = conn.getPrinters()
            self.printers = list(printers.keys())
            for p in self.printers:
                self.printer_combo.addItem(p)
        except Exception as e:
            self.printer_combo.addItem(_("Hata: {err}", err=e))

    def _on_file_selected(self, path):
        self.filepath = path
        name = os.path.basename(path)
        self.drop_zone.show_file(name)

    def _select_file(self):
        app = QApplication.instance()
        _ss = app.styleSheet()
        app.setStyleSheet("")
        dlg = QFileDialog(self, _("Dosya Seç"), os.path.expanduser("~"))
        dlg.setNameFilter(
            _("Tüm Desteklenen Dosyalar") + " (*.pdf *.png *.jpg *.jpeg *.txt *.odt *.docx);;"
            "PDF (*.pdf);;" + _("Resimler") + " (*.png *.jpg *.jpeg);;" + _("Tüm Dosyalar") + " (*)"
        )
        result = dlg.exec()
        app.setStyleSheet(_ss)
        path = dlg.selectedFiles()[0] if result else None
        if path:
            self._on_file_selected(path)

    def _print(self):
        if not self.filepath:
            show_toast(self, _("Önce bir dosya seçin"), kind="warning",
                       description=_("Yazdırmak için bir dosya sürükleyin veya seçin."))
            return
        if not self.printers:
            show_toast(self, _("Yazıcı bulunamadı"), kind="warning",
                       description=_("Sistemde tanımlı bir yazıcı yok."))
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
        self.status_label.setText(_("Yazdırılıyor..."))
        self.status_label.setStyleSheet(f"color: {FG_MUTED};")

        self.worker = PrintWorker(self.filepath, printer, copies, color,
                                  paper=paper, landscape=landscape,
                                  quality=quality, duplex=duplex)
        self.worker.finished.connect(self._on_print_done)
        self.worker.start()

    def _on_print_done(self, success, err):
        self.progress.setVisible(False)
        self.print_btn.setEnabled(True)
        if success:
            self.status_label.setText("")
            show_toast(self, _("Yazdırma kuyruğuna eklendi"), kind="success")
        else:
            self.status_label.setText("")
            show_toast(self, _("Yazdırma başarısız"), kind="error", description=str(err))


class PageThumb(QWidget):
    """Single page thumbnail in the page strip."""
    remove_requested = pyqtSignal(int)
    move_requested = pyqtSignal(int, int)  # from_idx, direction (-1/+1)

    def __init__(self, pil_img, index, parent=None):
        super().__init__(parent)
        self.index = index
        self._selected = False
        self.setObjectName("pageThumb")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setMinimumWidth(80)
        self.setFixedWidth(100)
        self._apply_style()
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
        thumb_lbl.setStyleSheet(f"background: {BG_MUTED}; border-radius:{RADIUS_SM}px; padding:3px; border:none;")
        thumb_lbl.setMinimumHeight(110)
        layout.addWidget(thumb_lbl)

        # Page number badge
        num_lbl = QLabel(_("Sayfa {n}", n=index + 1))
        num_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        num_lbl.setStyleSheet(f"""
            background: {BG_MUTED};
            color: {FG};
            font-size: 10px;
            font-weight: 600;
            border-radius: {RADIUS_SM}px;
            padding: 1px 4px;
            border: none;
        """)
        layout.addWidget(num_lbl)

        # Arrows + delete
        btn_row = QHBoxLayout()
        btn_row.setSpacing(4)
        btn_row.setContentsMargins(0, 0, 0, 0)

        left_btn = Button("◀", variant="ghost", accent=TILE_SCAN)
        left_btn.setFixedSize(26, 24)
        left_btn.clicked.connect(lambda: self.move_requested.emit(self.index, -1))

        del_btn = Button("✕", variant="destructive", accent=TILE_SCAN)
        del_btn.setFixedSize(26, 24)
        del_btn.clicked.connect(lambda: self.remove_requested.emit(self.index))

        right_btn = Button("▶", variant="ghost", accent=TILE_SCAN)
        right_btn.setFixedSize(26, 24)
        right_btn.clicked.connect(lambda: self.move_requested.emit(self.index, +1))

        btn_row.addWidget(left_btn)
        btn_row.addWidget(del_btn)
        btn_row.addWidget(right_btn)
        layout.addLayout(btn_row)

    def setSelected(self, sel):
        if self._selected != sel:
            self._selected = sel
            self._apply_style()

    def _apply_style(self):
        if self._selected:
            border = f"2px solid {TILE_SCAN}"
            hover = border
            bg = tint(TILE_SCAN, 0.08)
        else:
            border = f"1px solid {LINE}"
            hover = f"1px solid {LINE_STRONG}"
            bg = BG_SURFACE
        self.setStyleSheet(f"""
            QWidget#pageThumb {{
                background: {bg};
                border: {border};
                border-radius: {RADIUS_MD}px;
            }}
            QWidget#pageThumb:hover {{
                border: {hover};
            }}
        """)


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
                from PyQt6.QtGui import QPainterPath
                from PyQt6.QtCore import QRectF
                accent = QColor(TILE_SCAN)
                # 45% black dim outside the crop area
                outer = QPainterPath()
                outer.addRect(QRectF(self.rect()))
                inner = QPainterPath()
                inner.addRect(QRectF(self._rect))
                painter.fillPath(outer.subtracted(inner), QColor(0, 0, 0, 115))
                # Crop frame: 2px accent
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(accent, 2))
                painter.drawRect(self._rect)
                # Corner handles: white fill + accent border
                painter.setBrush(QColor("#FFFFFF"))
                hs = 5
                r = self._rect
                for cx, cy in [(r.left(), r.top()), (r.right(), r.top()),
                               (r.left(), r.bottom()), (r.right(), r.bottom())]:
                    painter.drawEllipse(QRectF(cx - hs, cy - hs, hs * 2, hs * 2))
            else:
                # Subtle overlay + hint label when no rect drawn yet
                painter.fillRect(self.rect(), QColor(0, 0, 0, 40))
                hint_text = _("Sürükle: kesim alanı seç")
                painter.setPen(QColor(FG_MUTED))
                f = QFont()
                f.setPointSize(11)
                painter.setFont(f)
                painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, hint_text)

            painter.end()

    def get_crop_rect(self):
        return self._rect


class PageEditDialog(QDialog):
    def __init__(self, pil_img, page_index, total_pages, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Sayfa Düzenle — Sayfa {n}", n=page_index + 1))
        self.setMinimumSize(780, 520)
        self.resize(880, 580)
        self.setStyleSheet(f"QDialog {{ background:{BG_SURFACE}; color:{FG}; }} QLabel#sectionLabel {{ border-radius:0px; border:none; background:transparent; }}")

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
        left.setStyleSheet(f"background:{BG_SURFACE};")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(12, 12, 12, 10)
        ll.setSpacing(8)

        preview_title = QLabel(_("ÖNİZLEME"))
        preview_title.setObjectName("sectionLabel")
        ll.addWidget(preview_title)

        preview_card = QFrame()
        preview_card.setObjectName("previewCard")
        preview_card.setStyleSheet(f"""
            QFrame#previewCard {{
                background: {BG_MUTED};
                border-radius: {RADIUS_LG}px;
                border: 1px solid {LINE};
            }}
        """)
        preview_card_layout = QVBoxLayout(preview_card)
        preview_card_layout.setContentsMargins(12, 12, 12, 12)

        self.crop_overlay = CropOverlay()
        self.crop_overlay.setMinimumSize(400, 400)
        self.crop_overlay.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.crop_overlay.setStyleSheet("background: transparent; border:none;")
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
        right_scroll.setStyleSheet(f"background:{BG_APP};")

        right = QWidget()
        right.setStyleSheet(f"background:{BG_APP};")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(10, 10, 10, 10)
        rl.setSpacing(8)

        # — Rotation ——————————————————————
        rot_card = card()
        rc = QVBoxLayout(rot_card)
        rc.setContentsMargins(16, 14, 16, 14)
        rc.setSpacing(10)

        rot_lbl = QLabel(_("DÖNDÜRME"))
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
                background:{BG_SURFACE};
                border:1px solid {LINE_STRONG};
                border-radius:{RADIUS_MD}px; padding:6px 10px;
                color:{FG}; font-size:14px; font-weight:600;
            }}
            QDoubleSpinBox:focus {{
                border:1px solid {TILE_SCAN};
            }}
        """)
        self.rot_spin.valueChanged.connect(self._on_rot_spin)

        rot_quick_row = QHBoxLayout()
        rot_quick_row.setSpacing(6)
        for label, delta in [(_("↺ Sol"), -90), (_("↻ Sağ"), 90), ("180°", 180)]:
            b = Button(label, variant="outline", accent=TILE_SCAN)
            b.setMinimumHeight(32)
            b.clicked.connect(lambda _, d=delta: self._rotate_by(d))
            rot_quick_row.addWidget(b)

        rot_input_row.addWidget(self.rot_spin, 1)
        rot_input_row.addLayout(rot_quick_row, 2)
        rc.addLayout(rot_input_row)

        reset_rot = Button(_("Sıfırla"), variant="ghost", accent=TILE_SCAN)
        reset_rot.setFixedHeight(32)
        reset_rot.clicked.connect(lambda: self.rot_spin.setValue(0))
        rc.addWidget(reset_rot)
        rl.addWidget(rot_card)

        # — Adjustments ———————————————————
        adj_card = card()
        ac = QVBoxLayout(adj_card)
        ac.setContentsMargins(16, 14, 16, 14)
        ac.setSpacing(8)

        adj_lbl = QLabel(_("GÖRÜNTÜ AYARLARI"))
        adj_lbl.setObjectName("sectionLabel")
        ac.addWidget(adj_lbl)

        self.brightness_sl, self.brightness_val_lbl = self._slider_row(_("Parlaklık"), ac)
        self.contrast_sl, self.contrast_val_lbl   = self._slider_row(_("Kontrast"),   ac)
        self.sharp_sl,     self.sharp_val_lbl     = self._slider_row(_("Keskinlik"),  ac)

        reset_adj = Button(_("Tüm Ayarları Sıfırla"), variant="ghost", accent=TILE_SCAN)
        reset_adj.setFixedHeight(32)
        reset_adj.clicked.connect(self._reset_all)
        ac.addWidget(reset_adj)
        rl.addWidget(adj_card)

        rl.addStretch()

        right_scroll.setWidget(right)
        main_row.addWidget(right_scroll, 2)

        root.addWidget(main_area, 1)

        # ── BOTTOM: fixed action bar ────────────────────────────────────
        bottom_bar = QWidget()
        bottom_bar.setObjectName("editBottomBar")
        bottom_bar.setStyleSheet(f"""
            QWidget#editBottomBar {{
                background: {BG_SURFACE};
                border-top: 1px solid {LINE};
            }}
        """)
        bl = QHBoxLayout(bottom_bar)
        bl.setContentsMargins(16, 6, 16, 8)
        bl.setSpacing(8)

        self.crop_btn = Button(_("✂  Kırpma Modunu Aç"), variant="outline", accent=TILE_SCAN)
        self.crop_btn.setCheckable(True)
        self.crop_btn.toggled.connect(self._toggle_crop)
        bl.addWidget(self.crop_btn)

        bl.addStretch()

        cancel_btn = Button(_("İptal"), variant="ghost", accent=TILE_SCAN)
        cancel_btn.setMinimumWidth(80)
        cancel_btn.clicked.connect(self.reject)
        bl.addWidget(cancel_btn)

        apply_all_btn = Button(_("⬡  Tüm Sayfalara Uygula"), variant="outline", accent=TILE_SCAN)
        apply_all_btn.clicked.connect(lambda: self._finish(all_pages=True))
        bl.addWidget(apply_all_btn)

        apply_btn = Button(_("✔  Bu Sayfaya Uygula"), variant="primary", accent=TILE_SCAN)
        apply_btn.clicked.connect(lambda: self._finish(all_pages=False))
        bl.addWidget(apply_btn)

        root.addWidget(bottom_bar)

    def _slider_row(self, label, parent_layout):
        header_row = QHBoxLayout()
        lbl = QLabel(label)
        lbl.setStyleSheet(f"color:{FG_MUTED}; font-size:11px;")
        val_lbl = QLabel("0")
        val_lbl.setFixedWidth(36)
        val_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        val_lbl.setStyleSheet(f"color:{FG}; font-size:11px; font-weight:600;")
        header_row.addWidget(lbl)
        header_row.addStretch()
        header_row.addWidget(val_lbl)

        sl = QSlider(Qt.Orientation.Horizontal)
        sl.setRange(-100, 100)
        sl.setValue(0)
        sl.setStyleSheet(f"""
            QSlider::groove:horizontal {{
                height: 4px;
                background: {LINE};
                border-radius: 2px;
            }}
            QSlider::handle:horizontal {{
                background: #FFFFFF;
                border: 2px solid {TILE_SCAN};
                width: 10px; height: 10px;
                margin: -6px 0;
                border-radius: 7px;
            }}
            QSlider::sub-page:horizontal {{
                background: {TILE_SCAN};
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
        self.crop_btn.setText(_("✂  Kırpma Modunu Kapat") if active else _("✂  Kırpma Modunu Aç"))
        self.crop_btn.setVariant("primary" if active else "outline")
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
        title = QLabel(_("Tara"))
        title.setObjectName("title")
        title_row.addWidget(title)
        badge = QLabel("SCAN")
        badge.setStyleSheet(f"""
            background: {tint(TILE_SCAN, 0.12)}; color: {TILE_SCAN}; font-size: 11px;
            font-weight: 600; border-radius: 999px; padding: 2px 10px;
            border: none;
        """)
        title_row.addWidget(badge)
        title_row.addStretch()
        layout.addLayout(title_row)

        sub = QLabel(_("Belge veya fotoğraflarınızı tarayın"))
        sub.setObjectName("subtitle")
        layout.addWidget(sub)

        # Preview card
        preview_card = QFrame()
        preview_card.setObjectName("previewCard")
        preview_card.setMinimumHeight(320)
        preview_card.setStyleSheet(f"""
            QFrame#previewCard {{ background: {BG_MUTED}; border-radius: {RADIUS_LG}px;
                     border: 1px solid {LINE}; }}
        """)
        preview_layout = QVBoxLayout(preview_card)
        preview_layout.setContentsMargins(12, 12, 12, 12)

        self.preview_label = QLabel()
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setStyleSheet(f"color: {FG_MUTED}; font-size: 13px; background: transparent; border: none;")
        self.preview_label.setTextFormat(Qt.TextFormat.RichText)
        self.preview_label.setText(self._empty_html(_("Taramak için aşağıdaki butona tıklayın")))
        self.preview_label.setWordWrap(True)
        self.preview_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        preview_layout.addWidget(self.preview_label)

        self.preview_shimmer = ShimmerBar(RADIUS_MD)
        self.preview_shimmer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.preview_shimmer.setMinimumHeight(260)
        self.preview_shimmer.setVisible(False)
        preview_layout.addWidget(self.preview_shimmer)
        layout.addWidget(preview_card)

        # Scan settings
        scan_card = QFrame()
        scan_card.setObjectName("card")
        scan_card.setStyleSheet(f"""
            QFrame#card {{ background: {BG_SURFACE}; border-radius: {RADIUS_LG}px;
                     border: 1px solid {LINE}; }}
            QLabel#sectionLabel {{ border-radius:0px; border:none; background:transparent; }}
        """)
        sg = QHBoxLayout(scan_card)
        sg.setContentsMargins(24, 16, 24, 16)
        sg.setSpacing(16)

        col1 = QVBoxLayout()
        lbl1 = QLabel(_("ÇÖZÜNÜRLÜK")); lbl1.setObjectName("sectionLabel")
        self.res_combo = StyledComboBox()
        self.res_combo.view().setFrameShape(QFrame.Shape.NoFrame)
        self.res_combo.addItems(["75 DPI", "150 DPI", "300 DPI", "600 DPI", "1200 DPI"])
        self.res_combo.setCurrentIndex(2)
        col1.addWidget(lbl1); col1.addWidget(self.res_combo)
        sg.addLayout(col1)

        col2 = QVBoxLayout()
        lbl2 = QLabel(_("RENK MODU")); lbl2.setObjectName("sectionLabel")
        self.color_combo = StyledComboBox()
        self.color_combo.view().setFrameShape(QFrame.Shape.NoFrame)
        for _label, _key in [(_("Renkli"), "color"), (_("Gri Tonlama"), "gray"), (_("Siyah Beyaz"), "lineart")]:
            self.color_combo.addItem(_label, _key)
        col2.addWidget(lbl2); col2.addWidget(self.color_combo)
        sg.addLayout(col2)

        col3 = QVBoxLayout()
        lbl3 = QLabel(_("SAYFA BOYUTU")); lbl3.setObjectName("sectionLabel")
        self.page_combo = StyledComboBox()
        self.page_combo.view().setFrameShape(QFrame.Shape.NoFrame)
        self.page_combo.addItems([_("Otomatik"), "A4", "A5", "A3", "Letter"])
        col3.addWidget(lbl3); col3.addWidget(self.page_combo)
        sg.addLayout(col3)

        col4 = QVBoxLayout()
        lbl4 = QLabel(_("GECİKME (sn)")); lbl4.setObjectName("sectionLabel")
        self.delay_combo = StyledComboBox()
        self.delay_combo.view().setFrameShape(QFrame.Shape.NoFrame)
        self.delay_combo.addItems(["0", "3", "6", "10", "15"])
        col4.addWidget(lbl4); col4.addWidget(self.delay_combo)
        sg.addLayout(col4)

        layout.addWidget(scan_card)

        # Page strip — visible when >1 page scanned
        self.pages_card = card()
        self.pages_card.setVisible(False)
        self.pages_card.setStyleSheet("QLabel#sectionLabel { border-radius:0px; border:none; background:transparent; }")
        pc = QVBoxLayout(self.pages_card)
        pc.setContentsMargins(16, 14, 16, 14)
        pc.setSpacing(10)

        pages_header = QHBoxLayout()
        pages_title = QLabel(_("SAYFALAR"))
        pages_title.setObjectName("sectionLabel")
        pages_header.addWidget(pages_title)
        self.pages_count_lbl = QLabel("")
        self.pages_count_lbl.setStyleSheet(f"color:{FG_MUTED}; font-size:11px; background:transparent; border:none;")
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
        ops_lbl = QLabel(_("SAYFA SIRALAMA İŞLEMLERİ"))
        ops_lbl.setObjectName("sectionLabel")
        pc.addWidget(ops_lbl)

        ops_row = QHBoxLayout()
        ops_row.setSpacing(8)

        self._ops_combo = StyledComboBox()
        self._ops_combo.view().setFrameShape(QFrame.Shape.NoFrame)
        self._ops_combo.addItems([
            _("⇄  Birleştir (Çift taraflı)"),
            _("⇄↩  Ters Birleştir"),
            _("↕₁  Tek Sayfaları Döndür"),
            _("↕₂  Çift Sayfaları Döndür"),
            _("⇅  Sırayı Tersine Çevir"),
        ])
        self._ops_combo.setToolTip(_("Uygulanacak sayfa işlemini seçin"))
        ops_row.addWidget(self._ops_combo, 1)

        ops_run_btn = Button(_("Uygula"), variant="secondary", accent=TILE_SCAN)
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

        self.edit_page_btn = Button(_("✏  Seçili Sayfayı Düzenle"), variant="outline", accent=TILE_SCAN)
        self.edit_page_btn.clicked.connect(lambda: self._open_edit_dialog(all_pages=False))
        ec.addWidget(self.edit_page_btn)

        self.edit_all_btn = Button(_("⬡  Tüm Sayfaları Düzenle"), variant="outline", accent=TILE_SCAN)
        self.edit_all_btn.clicked.connect(lambda: self._open_edit_dialog(all_pages=True))
        ec.addWidget(self.edit_all_btn)

        layout.addWidget(self.edit_card)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet(f"color: {FG_MUTED};")
        layout.addWidget(self.status_label)

        layout.addStretch()
        scroll.setWidget(content)
        outer.addWidget(scroll)

        # Buttons fixed at bottom
        bottom = QWidget()
        bottom.setStyleSheet(f"background: {BG_APP};")
        bl = QHBoxLayout(bottom)
        bl.setContentsMargins(20, 6, 20, 10)
        bl.setSpacing(8)

        self.scan_btn = Button(_("◎  Yeni Sayfa Tara"), variant="primary", accent=TILE_SCAN)
        self.scan_btn.clicked.connect(self._scan)
        bl.addWidget(self.scan_btn)

        self.add_page_btn = Button(_("➕  Sayfa Ekle"), variant="outline", accent=TILE_SCAN)
        self.add_page_btn.clicked.connect(self._scan_add_page)
        self.add_page_btn.setEnabled(False)
        bl.addWidget(self.add_page_btn)

        self.save_btn = Button(_("↓  Tümünü Kaydet"), variant="primary", accent=TILE_SCAN)
        self.save_btn.clicked.connect(self._save)
        self.save_btn.setEnabled(False)
        bl.addWidget(self.save_btn)

        outer.addWidget(bottom)

    @staticmethod
    def _empty_html(msg):
        return (f"<div style='font-size:36px; color:{FG_SUBTLE};'>◎</div>"
                f"<div style='font-size:13px; color:{FG_MUTED};'>{msg}</div>")

    def _set_scanning(self, on):
        self.preview_shimmer.setVisible(on)
        self.preview_label.setVisible(not on)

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
        mode = self.color_combo.currentData() or "color"

        def go():
            self.worker = ScanWorker(res, mode)
            self.worker.finished.connect(on_done)
            self.worker.error.connect(self._on_scan_error)
            self.worker.progress.connect(self.progress.setValue)
            self.worker.start()

        if delay > 0:
            self.status_label.setText(_("⏳  {delay} saniye bekleniyor...", delay=delay))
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
        self.status_label.setText(_("Taranıyor..."))
        self.status_label.setStyleSheet(f"color: {FG_MUTED};")
        self._set_scanning(True)
        self._start_scan_worker(self._on_scan_done)

    def _scan_add_page(self):
        self.add_page_btn.setEnabled(False)
        self.scan_btn.setEnabled(False)
        self.save_btn.setEnabled(False)
        self.progress.setVisible(True)
        self.progress.setRange(0, 100)
        self.progress.setValue(10)
        self.status_label.setText(_("Yeni sayfa taranıyor..."))
        self.status_label.setStyleSheet(f"color: {FG_MUTED};")
        self._set_scanning(True)
        self._start_scan_worker(self._on_page_added)

    def _on_scan_done(self, pil_img):
        self.progress.setValue(100)
        self._set_scanning(False)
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
        self.status_label.setText(_("✓Tarama tamamlandı"))
        self.status_label.setStyleSheet(f"color: {SUCCESS};")
        show_toast(self, _("Tarama tamamlandı"), kind="success")

    def _on_page_added(self, pil_img):
        self._set_scanning(False)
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
        self.status_label.setText(_("✓{n} sayfa tarandı", n=len(self.pages)))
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
            thumb.setSelected(i == len(self.pages) - 1)
            self.thumb_row.insertWidget(i, thumb)

        count = len(self.pages)
        self.pages_count_lbl.setText(_("{n} sayfa", n=count))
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
                self.preview_label.setText(self._empty_html(_("Önizleme burada görünecek")))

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
        self.status_label.setText(_("✓Çift taraflı birleştirme yapıldı"))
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
        self.status_label.setText(_("✓Ters çift taraflı birleştirme yapıldı"))
        self.status_label.setStyleSheet(f"color:{SUCCESS};")

    def _op_rotate_odd(self):
        for i in range(0, len(self.pages), 2):
            self.pages[i] = self.pages[i].rotate(180, expand=True)
        self._refresh_thumbs()
        self.status_label.setText(_("✓Tek sayfalar döndürüldü"))
        self.status_label.setStyleSheet(f"color:{SUCCESS};")

    def _op_rotate_even(self):
        for i in range(1, len(self.pages), 2):
            self.pages[i] = self.pages[i].rotate(180, expand=True)
        self._refresh_thumbs()
        self.status_label.setText(_("✓Çift sayfalar döndürüldü"))
        self.status_label.setStyleSheet(f"color:{SUCCESS};")

    def _op_reverse(self):
        self.pages = list(reversed(self.pages))
        self._refresh_thumbs()
        self.status_label.setText(_("✓Sayfa sırası tersine çevrildi"))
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
                self.status_label.setText(_("✓Tüm sayfalara uygulandı"))
            else:
                self.pages[idx] = result
                self.status_label.setText(_("✓Sayfa güncellendi"))
            self.status_label.setStyleSheet(f"color:{SUCCESS};")
            self._refresh_thumbs()
            self._update_preview(self.pages[-1])

    def _on_scan_error(self, msg):
        self._set_scanning(False)
        self.progress.setVisible(False)
        self.scan_btn.setEnabled(True)
        self.add_page_btn.setEnabled(bool(self.pages))
        self.save_btn.setEnabled(bool(self.pages))
        self.status_label.setText(f"✗{msg}")
        self.status_label.setStyleSheet(f"color: {DESTRUCTIVE};")
        show_toast(self, _("Tarama başarısız"), kind="error", description=str(msg))

    def _save(self):
        if not self.pages and self.scanned_image is None:
            return
        default_name = "Tarama.pdf" if len(self.pages) > 1 else "Tarama.png"
        app = QApplication.instance()
        _ss = app.styleSheet()
        app.setStyleSheet("")
        dlg = QFileDialog(self, _("Kaydet"), os.path.expanduser(f"~/{default_name}"))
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
        self.status_label.setText(_("✓Kaydedildi: {name}", name=os.path.basename(path)))
        self.status_label.setStyleSheet(f"color: {SUCCESS};")
        show_toast(self, _("Kaydedildi"), kind="success", description=os.path.basename(path))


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
        title = QLabel(_("Kopyala"))
        title.setObjectName("title")
        title_row.addWidget(title)
        badge = QLabel("COPY")
        badge.setStyleSheet(f"""
            background: {tint(TILE_COPY, 0.12)}; color: {TILE_COPY}; font-size: 11px;
            font-weight: 600; border-radius: 999px; padding: 2px 10px;
            border: none;
        """)
        title_row.addWidget(badge)
        title_row.addStretch()
        layout.addLayout(title_row)

        sub = QLabel(_("Belgeyi tarayın ve anında yazdırın"))
        sub.setObjectName("subtitle")
        layout.addWidget(sub)

        # Visual step indicator: 1. Ayarla → 2. Tara → 3. Yazdır
        steps_card = card()
        steps_card.setStyleSheet(f"""
            QFrame#card {{ background: {BG_SURFACE}; border: 1px solid {LINE};
                          border-radius: {RADIUS_LG}px; }}
        """)
        sl = QHBoxLayout(steps_card)
        sl.setContentsMargins(14, 10, 14, 10)
        sl.setSpacing(0)

        self._step_circles = []
        self._step_labels_list = []
        self._step_lines = []
        self._step_nums = ["1", "2", "3"]
        step_defs = [("1", _("Ayarla")), ("2", _("Tara")), ("3", _("Yazdır"))]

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
                background: {BG_MUTED}; border: none;
                border-radius: 11px;
                color: {FG_SUBTLE};
                font-weight: 600;
                font-size: 11px;
            """)
            step_col.addWidget(circle, alignment=Qt.AlignmentFlag.AlignCenter)

            lbl = QLabel(label)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet(f"color: {FG_SUBTLE}; font-size: 11px; background: transparent; border: none;")
            step_col.addWidget(lbl)

            self._step_circles.append(circle)
            self._step_labels_list.append(lbl)
            sl.addWidget(step_w, 1)

            if i < len(step_defs) - 1:
                line = QFrame()
                line.setFrameShape(QFrame.Shape.HLine)
                line.setFixedHeight(2)
                line.setStyleSheet(f"background: {LINE}; border: none;")
                self._step_lines.append(line)
                sl.addWidget(line, 1)

        layout.addWidget(steps_card)
        self._set_active_step(1)

        # Settings card: quality + copies + color side by side
        settings_card = card()
        settings_card.setStyleSheet(f"""
            QFrame#card {{ background: {BG_SURFACE}; border: 1px solid {LINE};
                          border-radius: {RADIUS_LG}px; }}
            QLabel#sectionLabel {{ border-radius: 0px; border: none; background: transparent; }}
        """)
        sg = QVBoxLayout(settings_card)
        sg.setContentsMargins(14, 10, 14, 10)
        sg.setSpacing(8)

        row1 = QHBoxLayout()
        row1.setSpacing(10)

        col1 = QVBoxLayout()
        lbl1 = QLabel(_("YAZICI")); lbl1.setObjectName("sectionLabel")
        self.printer_combo = StyledComboBox()
        self.printer_combo.view().setFrameShape(QFrame.Shape.NoFrame)
        self._load_printers()
        col1.addWidget(lbl1); col1.addWidget(self.printer_combo)
        row1.addLayout(col1, 2)

        col2 = QVBoxLayout()
        lbl2 = QLabel(_("KOPYA SAYISI")); lbl2.setObjectName("sectionLabel")
        self.copies_spin = CounterWidget(minimum=1, maximum=99, color=TILE_COPY)
        col2.addWidget(lbl2); col2.addWidget(self.copies_spin)
        row1.addLayout(col2, 1)

        sg.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(10)

        col3 = QVBoxLayout()
        lbl3 = QLabel(_("KALİTE (DPI)")); lbl3.setObjectName("sectionLabel")
        self.quality_combo = StyledComboBox()
        self.quality_combo.view().setFrameShape(QFrame.Shape.NoFrame)
        self.quality_combo.addItems([_("75 DPI (Taslak)"), "150 DPI", _("300 DPI (Normal)"), _("600 DPI (Yüksek)")])
        self.quality_combo.setCurrentIndex(2)
        col3.addWidget(lbl3); col3.addWidget(self.quality_combo)
        row2.addLayout(col3, 2)

        col4 = QVBoxLayout()
        col4.addSpacing(14)
        self.color_check = Switch(_("Renkli Kopyala"), accent=TILE_COPY)
        self.color_check.setChecked(True)
        col4.addWidget(self.color_check)
        row2.addLayout(col4, 1)

        sg.addLayout(row2)
        layout.addWidget(settings_card)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet(f"color: {FG_MUTED};")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        layout.addStretch()
        scroll.setWidget(content)
        outer.addWidget(scroll)

        # Copy button fixed at bottom
        bottom = QWidget()
        bottom.setObjectName("bottomBar")
        bottom.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        bottom.setStyleSheet(f"QWidget#bottomBar {{ background: {BG_APP}; border-top: 1px solid {LINE}; }}")
        bl = QVBoxLayout(bottom)
        bl.setContentsMargins(16, 8, 16, 12)
        self.copy_btn = Button("◈  " + _("Kopyalamaya Başla"), "primary", accent=TILE_COPY)
        self.copy_btn.clicked.connect(self._copy)
        self.copy_btn.setMinimumHeight(40)
        bl.addWidget(self.copy_btn)
        outer.addWidget(bottom)

    def _set_active_step(self, step_num):
        """Highlight the given step number (1-based); others dimmed."""
        for i, (circle, lbl) in enumerate(zip(self._step_circles, self._step_labels_list)):
            active = (i + 1 == step_num)
            done = (i + 1 < step_num)
            circle.setText("✓" if done else self._step_nums[i])
            if active:
                circle.setStyleSheet(f"""
                    background: {TILE_COPY}; border: none;
                    border-radius: 11px;
                    color: white;
                    font-weight: 600;
                    font-size: 11px;
                """)
                lbl.setStyleSheet(f"color: {FG}; font-size: 11px; font-weight: 600; background: transparent; border: none;")
            elif done:
                circle.setStyleSheet(f"""
                    background: {SUCCESS}; border: none;
                    border-radius: 11px;
                    color: white;
                    font-weight: 600;
                    font-size: 11px;
                """)
                lbl.setStyleSheet(f"color: {FG_MUTED}; font-size: 11px; background: transparent; border: none;")
            else:
                circle.setStyleSheet(f"""
                    background: {BG_MUTED}; border: none;
                    border-radius: 11px;
                    color: {FG_SUBTLE};
                    font-weight: 600;
                    font-size: 11px;
                """)
                lbl.setStyleSheet(f"color: {FG_SUBTLE}; font-size: 11px; background: transparent; border: none;")
        for i, line in enumerate(self._step_lines):
            filled = (i + 1 < step_num)
            line.setStyleSheet(f"background: {SUCCESS if filled else LINE}; border: none;")

    def _load_printers(self):
        self.printer_combo.clear()
        if not CUPS_AVAILABLE:
            self.printer_combo.addItem(_("CUPS bulunamadı"))
            return
        try:
            conn = cups.Connection()
            printers = list(conn.getPrinters().keys())
            for p in printers:
                self.printer_combo.addItem(p)
        except Exception as e:
            self.printer_combo.addItem(_("Hata: {err}", err=e))

    def _copy(self):
        self.copy_btn.setEnabled(False)
        self.progress.setVisible(True)
        self.progress.setRange(0, 100)
        self.progress.setValue(5)
        self.status_label.setText("📡  " + _("Taranıyor..."))
        self.status_label.setStyleSheet(f"color: {FG_MUTED};")
        self._set_active_step(2)

        self.scan_worker = ScanWorker(300, "Renkli" if self.color_check.isChecked() else "Gri Tonlama")
        self.scan_worker.finished.connect(self._on_scanned)
        self.scan_worker.error.connect(self._on_error)
        self.scan_worker.progress.connect(lambda v: self.progress.setValue(int(v * 0.6)))
        self.scan_worker.start()

    def _on_scanned(self, pil_img):
        self.progress.setValue(65)
        self.status_label.setText("▷  " + _("Yazdırılıyor..."))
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
            self.status_label.setText("")
            show_toast(self, _("Kopyalama tamamlandı"), kind="success")
            QTimer.singleShot(3000, lambda: self.progress.setVisible(False))
            QTimer.singleShot(3000, lambda: self._set_active_step(1))
        else:
            self._on_error(err)

    def _on_error(self, msg):
        self.progress.setVisible(False)
        self.copy_btn.setEnabled(True)
        self.status_label.setText("")
        show_toast(self, _("Kopyalama başarısız"), kind="error", description=str(msg))
        self._set_active_step(1)


class InkLevelWidget(QDialog):
    _levels_ready = pyqtSignal(object)

    INK_COLORS = {
        "Siyah": "#1F2937",
        "Cyan": "#06B6D4",
        "Magenta": "#EC4899",
        "Sarı": "#EAB308",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Mürekkep Seviyeleri"))
        self.setMinimumSize(340, 240)
        self.setObjectName("inkDialog")
        self.setStyleSheet(
            f"QDialog#inkDialog {{ background: {BG_SURFACE}; border-radius: {RADIUS_LG}px; }}"
            f" QLabel {{ background: transparent; }}")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(12)

        title = QLabel(_("Mürekkep Seviyeleri"))
        title.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {FG};")
        layout.addWidget(title)

        self._rows = {}
        for name, color in self.INK_COLORS.items():
            row = QHBoxLayout()
            row.setSpacing(10)

            lbl = QLabel(_(name))
            lbl.setFixedWidth(60)
            lbl.setStyleSheet(f"color: {FG}; font-size: 12px; font-weight: 600;")
            row.addWidget(lbl)

            shimmer = ShimmerBar(4)
            shimmer.setFixedHeight(8)
            shimmer.setMinimumWidth(160)
            row.addWidget(shimmer, 1)

            bar = QProgressBar()
            bar.setFixedHeight(8)
            bar.setRange(0, 100)
            bar.setTextVisible(False)
            bar.setValue(0)
            bar.setVisible(False)
            bar.setStyleSheet(f"""
                QProgressBar {{ background: {BG_MUTED}; border: none; border-radius: 4px; }}
                QProgressBar::chunk {{ background: {color}; border-radius: 4px; }}
            """)
            row.addWidget(bar, 1)

            pct = AnimatedNumber(0)
            pct.setPixelSize(13)
            pct.setColor(QColor(FG_MUTED))
            pct.setSuffix("%")
            pct.setFixedWidth(44)
            pct.setVisible(False)
            row.addWidget(pct)

            unknown = QLabel("?")
            unknown.setFixedWidth(44)
            unknown.setAlignment(Qt.AlignmentFlag.AlignCenter)
            unknown.setStyleSheet(f"color: {FG_SUBTLE}; font-size: 13px;")
            unknown.setVisible(False)
            row.addWidget(unknown)

            layout.addLayout(row)
            self._rows[name] = (shimmer, bar, pct, unknown)

        self._info = QLabel(_("Bilgi alınamadı"))
        self._info.setStyleSheet(f"color: {FG_MUTED}; font-size: 12px;")
        self._info.setVisible(False)
        layout.addWidget(self._info)

        layout.addStretch()

        close_btn = Button(_("Kapat"), variant="outline", accent=ACCENT)
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)

        self._levels_ready.connect(self._apply_levels)
        import threading
        threading.Thread(target=lambda: self._levels_ready.emit(self._get_ink_levels()),
                         daemon=True).start()

    def _apply_levels(self, levels):
        try:
            for name, (shimmer, bar, pct, unknown) in self._rows.items():
                shimmer.stop()
                shimmer.setVisible(False)
                val = levels.get(name, -1)
                if val >= 0:
                    bar.setValue(val)
                    bar.setVisible(True)
                    pct.setVisible(True)
                    pct.setValue(val)
                else:
                    bar.setVisible(True)
                    unknown.setVisible(True)
            if all(v < 0 for v in levels.values()):
                self._info.setVisible(True)
        except RuntimeError:
            pass  # dialog kapatılmış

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
                if PRINTER_VENDOR_KEYWORD in line.lower() and "IPv4" in line and "=" in line:
                    parts = line.split(";")
                    if len(parts) >= 8:
                        return parts[7]
        except Exception:
            pass
        try:
            import cups, re
            conn = cups.Connection()
            printers = conn.getPrinters()
            vendor_printers = [p for p in printers if PRINTER_VENDOR_KEYWORD in p.lower() or "ET" in p]
            if vendor_printers:
                uri = printers[vendor_printers[0]].get("device-uri", "")
                m = re.search(r'(\d{1,3}(?:\.\d{1,3}){3})', uri)
                if m:
                    return m.group(1)
        except Exception:
            pass
        return None


class StatusBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("statusBar")
        self.setFixedHeight(36)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            QWidget#statusBar {{
                background: {BG_SURFACE};
                border-top: 1px solid {LINE};
            }}
            QWidget#statusBar QLabel {{ background: transparent; }}
        """)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 0, 14, 0)
        layout.setSpacing(8)

        self.dot = StatusDot()
        layout.addWidget(self.dot)

        self.printer_label = QLabel(_("Yazıcı kontrol ediliyor..."))
        self.printer_label.setStyleSheet(f"color: {FG_MUTED}; font-size: 12px;")
        layout.addWidget(self.printer_label)

        self.conn_label = QLabel()
        self.conn_label.setStyleSheet(f"color: {FG_SUBTLE}; font-size: 12px;")
        layout.addWidget(self.conn_label)

        self.shimmer = ShimmerBar(4)
        self.shimmer.setFixedSize(80, 8)
        self.shimmer.setVisible(False)
        layout.addWidget(self.shimmer)

        layout.addStretch()

        self.ink_warning_dot = QLabel("●")
        self.ink_warning_dot.setStyleSheet("color: #FFC107; font-size: 10px;")
        self.ink_warning_dot.setVisible(False)
        layout.addWidget(self.ink_warning_dot)

        ink_btn = Button(_("Mürekkep"), variant="outline", accent=ACCENT)
        ink_btn.setFixedHeight(26)
        ink_btn.setMinimumHeight(26)
        ink_btn.clicked.connect(self._open_ink_dialog)
        layout.addWidget(ink_btn)
        self.ink_btn = ink_btn

        ver = QLabel("v1.0.1")
        ver.setStyleSheet(f"color: {FG_SUBTLE}; font-size: 11px;")
        layout.addWidget(ver)

        self.shimmer.setVisible(True)
        self.shimmer.start()
        QTimer.singleShot(60, self._check_printer_with_shimmer)

    def _check_printer_with_shimmer(self):
        try:
            self._check_printer()
        finally:
            self.shimmer.stop()
            self.shimmer.setVisible(False)

    def _open_ink_dialog(self):
        dlg = InkLevelWidget(self)
        dlg.exec()

    def _check_printer(self):
        if not CUPS_AVAILABLE:
            self.printer_label.setText(_("CUPS bulunamadı"))
            self.conn_label.setText("")
            return
        try:
            conn = cups.Connection()
            printers = conn.getPrinters()
            vendor_printers = [p for p in printers if PRINTER_VENDOR_KEYWORD in p.lower() or "ET" in p]
            target = vendor_printers[0] if vendor_printers else (list(printers.keys())[0] if printers else None)
            if target:
                attrs = printers[target]
                self.dot.setOnline(True)
                self.printer_label.setStyleSheet(f"color: {FG_MUTED}; font-size: 12px;")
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
                            if PRINTER_VENDOR_KEYWORD in _line.lower() and "IPv4" in _line and "=" in _line:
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
                self.printer_label.setText(_("Yazıcı bulunamadı"))
                self.conn_label.setText("")
        except Exception:
            self.printer_label.setText(_("CUPS bağlantı hatası"))
            self.conn_label.setText("")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(_("ET-2920 — Kontrol Paneli"))
        self.setMinimumSize(820, 540)
        self.resize(920, 600)
        self._palette = None
        self._build()

    def _build(self):
        central = QWidget()
        central.setObjectName("central")
        central.setStyleSheet(f"QWidget#central {{ background: {BG_APP}; }}")
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Üst çubuk ──
        header = QWidget()
        header.setObjectName("topBar")
        header.setFixedHeight(52)
        header.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        header.setStyleSheet(f"""
            QWidget#topBar {{ background: {BG_SURFACE}; border-bottom: 1px solid {LINE}; }}
            QWidget#topBar QLabel {{ background: transparent; }}
        """)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(20, 0, 16, 0)
        header_layout.setSpacing(10)

        wordmark = QLabel("ET-2920")
        wordmark.setStyleSheet(f"color: {FG}; font-size: 15px; font-weight: 700; letter-spacing: 0.5px;")
        subtitle = QLabel(_("Kontrol Paneli"))
        subtitle.setStyleSheet(f"color: {FG_MUTED}; font-size: 13px;")
        header_layout.addWidget(wordmark)
        header_layout.addWidget(subtitle)
        header_layout.addStretch()

        header_layout.addWidget(self._build_lang_switch())

        self.cmd_btn = Button(_("⌘K  Komutlar"), variant="outline", accent=ACCENT)
        self.cmd_btn.setFixedHeight(28)
        self.cmd_btn.setMinimumHeight(28)
        self.cmd_btn.clicked.connect(self._open_palette)
        header_layout.addWidget(self.cmd_btn)
        root.addWidget(header)

        # ── İçerik ──
        content = QHBoxLayout()
        content.setSpacing(0)
        content.setContentsMargins(0, 0, 0, 0)

        nav_wrap = QWidget()
        nav_wrap.setObjectName("navWrap")
        nav_wrap.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        nav_wrap.setStyleSheet(
            f"QWidget#navWrap {{ background: {BG_SURFACE}; border-right: 1px solid {LINE}; }}")
        nav_layout = QVBoxLayout(nav_wrap)
        nav_layout.setContentsMargins(0, 8, 0, 8)
        nav_layout.setSpacing(0)
        self.nav = SidebarNav([
            ("▷", _("Yazdır"), TILE_PRINT),
            ("◎", _("Tara"), TILE_SCAN),
            ("◈", _("Kopyala"), TILE_COPY),
            ("⚙", _("Bakım"), TILE_MAINT),
        ])
        self.nav.currentChanged.connect(self._switch_page)
        nav_layout.addWidget(self.nav)
        nav_layout.addStretch()
        content.addWidget(nav_wrap)

        self.stack = QStackedWidget()
        self.stack.setStyleSheet(f"QStackedWidget {{ background: {BG_APP}; }}")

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

        install_shortcut(self, "Ctrl+K", self._open_palette)
        self._switch_page(0)

    def _switch_page(self, index):
        if self.nav.current() != index:
            self.nav.setCurrent(index)
        if self.stack.currentIndex() == index and self.stack.currentWidget() is not None \
                and getattr(self, "_page_shown", False):
            return
        self._page_shown = True
        self.stack.setCurrentIndex(index)
        self._fade_in(self.stack.currentWidget())

    def _fade_in(self, page):
        if page is None:
            return
        try:
            eff = QGraphicsOpacityEffect(page)
            page.setGraphicsEffect(eff)
            anim = QPropertyAnimation(eff, b"opacity", page)
            anim.setDuration(150)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setEasingCurve(ease_out())
            anim.finished.connect(lambda: page.setGraphicsEffect(None))
            anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
        except Exception:
            pass

    def _commands(self):
        cmds = []
        pages = [("▷", _("Yazdır"), 0), ("◎", _("Tara"), 1), ("◈", _("Kopyala"), 2), ("⚙", _("Bakım"), 3)]
        for icon, name, idx in pages:
            cmds.append((icon, _("{name} sayfasına git", name=name), _("Sayfa"),
                         lambda i=idx: self._switch_page(i)))

        def go_and(page_idx, fn):
            def run():
                self._switch_page(page_idx)
                fn()
            return run

        sel = getattr(self.print_page, "_select_file", None)
        if callable(sel):
            cmds.append(("▷", _("Yazdırmak için dosya seç"), _("Yazdır"), go_and(0, sel)))
        refresh = getattr(self.print_page, "_load_printers", None)
        if callable(refresh):
            cmds.append(("↻", _("Yazıcı listesini yenile"), _("Yazdır"), go_and(0, refresh)))
        mp = self.maintenance_page
        for attr, title in (("nozzle_btn", _("Nozul testi yazdır")),
                            ("clean_btn", _("Baş temizlemeyi başlat")),
                            ("align_btn", _("Hizalama sayfası yazdır"))):
            btn = getattr(mp, attr, None)
            if btn is not None and hasattr(btn, "click"):
                cmds.append(("⚙", title, _("Bakım"), go_and(3, btn.click)))
        other = "en" if LANG == "tr" else "tr"
        lang_title = (_("Dili değiştir: English") if other == "en"
                      else _("Switch language: Türkçe"))
        cmds.append(("🌐", lang_title, _("Dil"),
                     lambda c=other: self._request_language(c)))
        return cmds

    # ── Dil değiştirme ──
    def _build_lang_switch(self):
        wrap = QFrame()
        wrap.setObjectName("langSwitch")
        wrap.setFixedHeight(28)
        wrap.setStyleSheet(
            f"QFrame#langSwitch {{ background: transparent; border: 1px solid {LINE};"
            f" border-radius: {RADIUS_MD}px; }}")
        lay = QHBoxLayout(wrap)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(0)
        self._lang_btns = {}
        for code, label in (("tr", "TR"), ("en", "EN")):
            b = QPushButton(label)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFixedSize(34, 22)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.clicked.connect(lambda _checked=False, c=code: self._request_language(c))
            lay.addWidget(b)
            self._lang_btns[code] = b
        self._refresh_lang_switch()
        return wrap

    def _refresh_lang_switch(self):
        for code, b in self._lang_btns.items():
            if code == LANG:
                b.setStyleSheet(
                    f"QPushButton {{ background: {BG_MUTED}; color: {FG}; border: none;"
                    f" border-radius: {RADIUS_SM}px; font-size: 12px; font-weight: 700; }}")
            else:
                b.setStyleSheet(
                    f"QPushButton {{ background: transparent; color: {FG_MUTED}; border: none;"
                    f" border-radius: {RADIUS_SM}px; font-size: 12px; font-weight: 600; }}"
                    f"QPushButton:hover {{ color: {FG}; }}")

    def _request_language(self, code):
        if code == LANG:
            self._refresh_lang_switch()
            return
        ans = QMessageBox.question(
            self, _("Dil değiştirildi"),
            _("Uygulama yeniden başlatılsın mı? Taranan kaydedilmemiş sayfalar kaybolur."),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if ans != QMessageBox.StandardButton.Yes:
            self._refresh_lang_switch()
            return
        set_language(code)
        self._restart_app()

    def _restart_app(self):
        try:
            os.execv(sys.executable, [sys.executable] + sys.argv)
        except OSError as ex:
            try:
                subprocess.Popen([sys.executable] + sys.argv)
                QApplication.quit()
            except Exception:
                show_toast(self, _("Dil değiştirilemedi: {err}", err=ex), "error")

    def _open_palette(self):
        try:
            pal = CommandPalette(self, self._commands())
            self._palette = pal
            pal.open_palette()
        except Exception as ex:
            print(f"[palette] hata: {ex}")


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
                msg = _("Nozzle kontrol sayfası yazdırıldı.") if ok else _("Hata: {err}", err=result.stderr)
            elif self.operation == "head_clean":
                if CUPS_AVAILABLE:
                    conn = cups.Connection()
                    conn.printTestPage(self.printer_name)
                    ok, msg = True, _("Kafa temizleme işlemi başlatıldı.")
                else:
                    ok, msg = False, _("CUPS kullanılamıyor.")
            elif self.operation == "head_align":
                result = subprocess.run(
                    ["lp", "-d", self.printer_name, "/usr/share/cups/data/testprint"],
                    capture_output=True, text=True, timeout=30
                )
                ok = result.returncode == 0
                msg = _("Hizalama sayfası yazdırıldı. Çıktıya göre hizalama değerini giriniz.") if ok else _("Hata: {err}", err=result.stderr)
            else:
                ok, msg = False, _("Bilinmeyen işlem.")
            self.result.emit(ok, msg)
        except Exception as e:
            self.result.emit(False, str(e))


class MaintenancePage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._worker = None
        self._build()

    def _make_card(self, title_text, desc_text, btn, warn_text=None):
        c = card()
        inner = QVBoxLayout(c)
        inner.setContentsMargins(16, 14, 16, 14)
        inner.setSpacing(6)
        t = QLabel(title_text)
        t.setStyleSheet(f"color: {FG}; font-size: 13px; font-weight: 600; border: none; background: transparent;")
        inner.addWidget(t)
        d = QLabel(desc_text)
        d.setStyleSheet(f"color: {FG_MUTED}; font-size: 12px; border: none; background: transparent;")
        d.setWordWrap(True)
        inner.addWidget(d)
        if warn_text:
            w = QLabel(warn_text)
            w.setStyleSheet(f"color: {_K_WARN}; font-size: 12px; border: none; background: transparent;")
            inner.addWidget(w)
        inner.addSpacing(4)
        inner.addWidget(btn, alignment=Qt.AlignmentFlag.AlignLeft)
        return c

    def _build(self):
        self.setStyleSheet(f"MaintenancePage {{ background: {BG_APP}; }}")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        outer.addWidget(scroll)

        container = QWidget()
        container.setObjectName("maintContainer")
        container.setStyleSheet("QWidget#maintContainer { background: transparent; }")
        scroll.setWidget(container)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 20, 24, 16)
        layout.setSpacing(12)

        title_row = QHBoxLayout()
        title_row.setSpacing(10)
        title_row.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        title = QLabel(_("Yazıcı Bakımı"))
        title.setObjectName("title")
        title_row.addWidget(title)
        badge = QLabel("MAINT")
        badge.setStyleSheet(f"""
            background: {tint(TILE_MAINT, 0.12)}; color: {TILE_MAINT}; font-size: 10px;
            font-weight: 700; border-radius: 9px; padding: 2px 9px;
            letter-spacing: 1px;
        """)
        title_row.addWidget(badge)
        title_row.addStretch()
        layout.addLayout(title_row)

        desc = QLabel(_("Yazıcı kafasını temizleyin, hizalayın ve test edin."))
        desc.setObjectName("subtitle")
        layout.addWidget(desc)

        self.nozzle_btn = Button(_("Nozzle Kontrol Sayfası Yazdır"), variant="primary", accent=TILE_MAINT)
        self.nozzle_btn.clicked.connect(lambda: self._run_operation("nozzle_check"))
        layout.addWidget(self._make_card(
            _("Nozzle Kontrolü"),
            _("Yazıcı kafasının tıkalı olup olmadığını kontrol eder. Test sayfası yazdırır."),
            self.nozzle_btn))

        self.clean_btn = Button(_("Kafa Temizlemeyi Başlat"), variant="outline", accent=TILE_MAINT)
        self.clean_btn.clicked.connect(lambda: self._run_operation("head_clean"))
        layout.addWidget(self._make_card(
            _("Kafa Temizleme"),
            _("Tıkalı kafa memelerini temizler. Mürekkep tüketir, gerektiğinde kullanın."),
            self.clean_btn, warn_text=_("⚠ Bu işlem mürekkep tüketir.")))

        self.align_btn = Button(_("Hizalama Sayfası Yazdır"), variant="outline", accent=TILE_MAINT)
        self.align_btn.clicked.connect(lambda: self._run_operation("head_align"))
        layout.addWidget(self._make_card(
            _("Kafa Hizalama"),
            _("Çift çizgi veya bulanık baskı sorunlarını giderir. Test sayfası yazdırıp hizalama değerini girersiniz."),
            self.align_btn))

        layout.addStretch()

        # Durum etiketi (alt kısım); bildirimler toast ile de gösterilir
        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet(f"color: {FG_MUTED}; font-size: 12px; padding: 8px 24px;")
        self.status_lbl.setWordWrap(True)
        outer.addWidget(self.status_lbl)

    def _get_printer_name(self):
        if not CUPS_AVAILABLE:
            return None
        try:
            conn = cups.Connection()
            printers = conn.getPrinters()
            vendor_printers = [p for p in printers if PRINTER_VENDOR_KEYWORD in p.lower() or "ET" in p]
            return vendor_printers[0] if vendor_printers else (list(printers.keys())[0] if printers else None)
        except Exception:
            return None

    def _set_buttons_enabled(self, enabled: bool):
        self.nozzle_btn.setEnabled(enabled)
        self.clean_btn.setEnabled(enabled)
        self.align_btn.setEnabled(enabled)

    def _run_operation(self, operation: str):
        printer = self._get_printer_name()
        if not printer:
            self.status_lbl.setText("")
            show_toast(self, _("Yazıcı bulunamadı."), "error")
            return

        self._set_buttons_enabled(False)
        self.status_lbl.setText(_("İşlem çalışıyor..."))
        self.status_lbl.setStyleSheet(f"color: {FG_MUTED}; font-size: 12px; padding: 8px 24px;")

        self._worker = MaintenanceWorker(operation, printer)
        self._worker.result.connect(self._on_result)
        self._worker.start()

    def _on_result(self, ok: bool, msg: str):
        self._set_buttons_enabled(True)
        self.status_lbl.setText("")
        show_toast(self, msg, "success" if ok else "error")


class InstallWorker(QThread):
    log = pyqtSignal(str)
    finished = pyqtSignal(bool)

    def run(self):
        self.log.emit(_("python-sane kuruluyor..."))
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
                self.log.emit(_("paru ile deneniyor..."))
                proc2 = subprocess.Popen(
                    ["paru", "-S", "--noconfirm", "python-sane"],
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
                )
                for line in proc2.stdout:
                    self.log.emit(line.strip())
                proc2.wait()
                self.finished.emit(proc2.returncode == 0)
        except Exception as e:
            self.log.emit(_("Hata: {err}", err=e))
            self.finished.emit(False)


class SetupScreen(QWidget):
    done = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build()

    def _build(self):
        self.setObjectName("setupScreen")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"QWidget#setupScreen {{ background: {BG_APP}; }}")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(40, 40, 40, 40)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        panel = QFrame()
        panel.setObjectName("setupCard")
        panel.setMaximumWidth(520)
        panel.setStyleSheet(f"""
            QFrame#setupCard {{
                background: {BG_SURFACE}; border: 1px solid {LINE};
                border-radius: {RADIUS_LG}px;
            }}
            QFrame#setupCard QLabel {{ background: transparent; border: none; }}
        """)
        outer.addWidget(panel)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(32, 32, 32, 28)
        layout.setSpacing(16)

        icon = QLabel("◈")
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet(f"color: {ACCENT}; font-size: 44px;")
        layout.addWidget(icon)

        title = QLabel("ET-2920")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(f"font-size: 18px; font-weight: 700; color: {FG};")
        layout.addWidget(title)

        desc = QLabel(_("Tarama özelliği için <b>python-sane</b> paketi gerekiyor.\nŞimdi kurmak ister misiniz?"))
        desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        desc.setStyleSheet(f"color: {FG_MUTED}; font-size: 13px;")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        self.log_label = QLabel("")
        self.log_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.log_label.setStyleSheet(f"color: {FG_MUTED}; font-size: 11px; font-family: monospace;")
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

        self.skip_btn = Button(_("Atla (Tarama olmadan devam et)"), variant="outline")
        self.skip_btn.clicked.connect(self.done.emit)
        btn_row.addWidget(self.skip_btn)

        self.install_btn = Button(_("↓  Kur ve Devam Et"), variant="primary")
        self.install_btn.clicked.connect(self._install)
        self.install_btn.setMinimumWidth(180)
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
                self.log_label.setText(_("✓Kurulum tamamlandı!"))
                self.log_label.setStyleSheet(f"color: {SUCCESS}; font-size: 12px; font-family: monospace;")
            except ImportError:
                pass
            QTimer.singleShot(1000, self.done.emit)
        else:
            self.log_label.setText(_("✗Kurulum başarısız. Atla'ya basarak devam edebilirsiniz."))
            self.log_label.setStyleSheet(f"color: {DANGER}; font-size: 12px;")
            self.skip_btn.setEnabled(True)


# ═══════════════════════════════════════════════════════════════════
#  Yeni bileşenler: AnimatedNumber, ShimmerBar, Toast, CommandPalette
# ═══════════════════════════════════════════════════════════════════
import html as _k_html
from PyQt6.QtCore import (Qt, QEasingCurve, QEvent, QElapsedTimer, QObject, QPoint,
                          QPointF, QPropertyAnimation, QRect, QRectF, QSize, QTimer,
                          QVariantAnimation)
from PyQt6.QtGui import (QColor, QFont, QFontMetrics, QKeySequence, QLinearGradient,
                         QPainter, QPainterPath, QShortcut)
from PyQt6.QtWidgets import (QDialog, QFrame, QGraphicsDropShadowEffect,
                             QGraphicsOpacityEffect, QHBoxLayout, QLabel, QLineEdit,
                             QListWidget, QListWidgetItem, QVBoxLayout, QWidget)

_K_BG = "#FFFFFF"
_K_MUTED = "#F4F4F5"
_K_FG = "#09090B"
_K_FG_MUTED = "#71717A"
_K_LINE = "#E4E4E7"
_K_LINE_STRONG = "#D4D4D8"
_K_SUCCESS = "#16A34A"
_K_ERROR = "#E5484D"
_K_WARN = "#D97706"
_K_INFO = "#2563EB"


def _k_ease_out():
    """cubic-bezier(0.23, 1, 0.32, 1)"""
    c = QEasingCurve(QEasingCurve.Type.BezierSpline)
    c.addCubicBezierSegment(QPointF(0.23, 1.0), QPointF(0.32, 1.0), QPointF(1.0, 1.0))
    return c


# ── AnimatedNumber (NumberFlow) ─────────────────────────────────────
class AnimatedNumber(QWidget):
    DURATION = 250

    def __init__(self, value=0, parent=None):
        super().__init__(parent)
        self._value = int(value)
        self._old = str(self._value)
        self._new = str(self._value)
        self._dir = 1
        self._t = 1.0
        self._px = 14
        self._color = QColor(_K_FG)
        self._suffix = ""
        self._align = Qt.AlignmentFlag.AlignCenter
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(self.DURATION)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(_k_ease_out())
        self._anim.valueChanged.connect(self._on_tick)
        self._anim.finished.connect(self._on_done)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    # -- API
    def value(self):
        return self._value

    def setValue(self, v):
        v = int(v)
        if v == self._value:
            return
        if self._anim.state() == QVariantAnimation.State.Running:
            self._anim.stop()
        self._old = str(self._value)
        self._new = str(v)
        self._dir = 1 if v > self._value else -1
        self._value = v
        self._t = 0.0
        self._anim.start()
        self.updateGeometry()

    def setAlignment(self, a):
        self._align = a
        self.update()

    def setPixelSize(self, px):
        self._px = int(px)
        self.updateGeometry()
        self.update()

    def setColor(self, c):
        self._color = QColor(c)
        self.update()

    def setSuffix(self, s):
        self._suffix = s or ""
        self.updateGeometry()
        self.update()

    # -- internals
    def _font(self):
        f = QFont(self.font())
        f.setPixelSize(self._px)
        return f

    def _digit_w(self, fm):
        return max(fm.horizontalAdvance(str(d)) for d in range(10))

    def _on_tick(self, v):
        self._t = float(v)
        self.update()

    def _on_done(self):
        self._t = 1.0
        self._old = self._new
        self.update()

    def _cell_w(self, i, n_old, n_new, dw, t):
        if i >= n_new:
            return dw * (1.0 - t)
        if i >= n_old:
            return dw * t
        return dw

    def _content_width(self, fm):
        dw = self._digit_w(fm)
        n_old, n_new = len(self._old), len(self._new)
        n = max(n_old, n_new)
        w = sum(self._cell_w(i, n_old, n_new, dw, self._t) for i in range(n))
        return w + fm.horizontalAdvance(self._suffix)

    def sizeHint(self):
        fm = QFontMetrics(self._font())
        n = max(len(self._old), len(self._new))
        return QSize(int(self._digit_w(fm) * n + fm.horizontalAdvance(self._suffix)) + 2,
                     fm.height() + 2)

    def minimumSizeHint(self):
        return self.sizeHint()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        font = self._font()
        p.setFont(font)
        fm = QFontMetrics(font)
        dw = self._digit_w(fm)
        n_old, n_new = len(self._old), len(self._new)
        n = max(n_old, n_new)
        t = self._t
        widths = [self._cell_w(i, n_old, n_new, dw, t) for i in range(n)]  # i = sağdan
        total = sum(widths) + fm.horizontalAdvance(self._suffix)
        if self._align & Qt.AlignmentFlag.AlignLeft:
            x = 0.0
        elif self._align & Qt.AlignmentFlag.AlignRight:
            x = self.width() - total
        else:
            x = (self.width() - total) / 2.0
        h = self.height()
        base = (h - fm.height()) / 2.0 + fm.ascent()
        travel = fm.height() * 0.8
        p.setClipRect(self.rect())
        for i in range(n - 1, -1, -1):
            w = widths[i]
            oc = self._old[-1 - i] if i < n_old else None
            nc = self._new[-1 - i] if i < n_new else None
            cell = QRectF(x, 0, w, h)
            if t >= 1.0 or oc == nc:
                ch = nc if nc is not None else oc
                if ch is not None:
                    self._draw_char(p, fm, ch, cell, base, 0.0, 1.0, dw)
            else:
                if oc is not None:
                    self._draw_char(p, fm, oc, cell, base, -self._dir * t * travel, 1.0 - t, dw)
                if nc is not None:
                    self._draw_char(p, fm, nc, cell, base, self._dir * (1.0 - t) * travel, t, dw)
            x += w
        c = QColor(self._color)
        p.setOpacity(1.0)
        p.setPen(c)
        p.drawText(QPointF(x, base), self._suffix)
        p.end()

    def _draw_char(self, p, fm, ch, cell, base, dy, alpha, dw):
        p.setOpacity(max(0.0, min(1.0, alpha)))
        p.setPen(self._color)
        cx = cell.right() - dw + (dw - fm.horizontalAdvance(ch)) / 2.0
        p.drawText(QPointF(cx, base + dy), ch)


# ── ShimmerBar (yükleme iskeleti) ───────────────────────────────────
class ShimmerBar(QWidget):
    def __init__(self, radius=6, parent=None):
        super().__init__(parent)
        self._radius = radius
        self._pos = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(1200)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.Linear)
        self._anim.setLoopCount(-1)
        self._anim.valueChanged.connect(self._on_tick)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def start(self):
        if self._anim.state() != QVariantAnimation.State.Running:
            self._anim.start()

    def stop(self):
        self._anim.stop()
        self._pos = 0.0
        self.update()

    def showEvent(self, e):
        super().showEvent(e)
        self.start()

    def hideEvent(self, e):
        super().hideEvent(e)
        self.stop()

    def _on_tick(self, v):
        self._pos = float(v)
        self.update()

    def sizeHint(self):
        return QSize(120, 12)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, w, h), self._radius, self._radius)
        p.fillPath(path, QColor(_K_MUTED))
        if self._anim.state() == QVariantAnimation.State.Running:
            band = max(60.0, w * 0.5)
            x0 = -band + self._pos * (w + band)
            g = QLinearGradient(x0, 0, x0 + band, 0)
            clear = QColor(255, 255, 255, 0)
            mid = QColor(255, 255, 255, 190)
            g.setColorAt(0.0, clear)
            g.setColorAt(0.5, mid)
            g.setColorAt(1.0, clear)
            p.setClipPath(path)
            p.fillRect(QRectF(x0, 0, band, h), g)
        p.end()


# ── Toast (Sonner) ──────────────────────────────────────────────────
_K_TOAST_W = 320
_K_TOAST_MARGIN = 16
_K_TOAST_GAP = 8
_K_TOAST_MAX = 3
_K_TOAST_KINDS = {
    "info": ("i", _K_INFO),
    "success": ("✓", _K_SUCCESS),
    "error": ("✗", _K_ERROR),
    "warning": ("!", _K_WARN),
}


class Toast(QFrame):
    def __init__(self, host, window, message, kind="info", description="", duration_ms=4000):
        super().__init__(window)
        self._host = host
        self._closing = False
        self._remaining = max(500, int(duration_ms))
        self._elapsed = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.dismiss)
        self._pos_anim = None
        self._op_anim = None

        glyph, color = _K_TOAST_KINDS.get(kind, _K_TOAST_KINDS["info"])
        self.setFixedWidth(_K_TOAST_W)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(24)
        shadow.setOffset(0, 6)
        shadow.setColor(QColor(0, 0, 0, 28))
        self.setGraphicsEffect(shadow)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self._card = QFrame(self)
        self._card.setObjectName("k_toast_card")
        self._card.setStyleSheet(
            f"QFrame#k_toast_card {{ background: {_K_BG}; border: 1px solid {_K_LINE};"
            f" border-radius: 10px; }}")
        self._opacity = QGraphicsOpacityEffect(self._card)
        self._opacity.setOpacity(0.0)
        self._card.setGraphicsEffect(self._opacity)
        outer.addWidget(self._card)

        row = QHBoxLayout(self._card)
        row.setContentsMargins(16, 12, 16, 12)
        row.setSpacing(10)
        icon = QLabel(glyph)
        icon.setFixedSize(16, 16)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet(
            f"background: {color}; color: #FFFFFF; border: none; border-radius: 8px;"
            f" font-size: 10px; font-weight: 700;")
        row.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(2)
        title = QLabel(message)
        title.setWordWrap(True)
        title.setStyleSheet(
            f"color: {_K_FG}; font-size: 13px; font-weight: 600; background: transparent; border: none;")
        col.addWidget(title)
        if description:
            desc = QLabel(description)
            desc.setWordWrap(True)
            desc.setStyleSheet(
                f"color: {_K_FG_MUTED}; font-size: 12px; background: transparent; border: none;")
            col.addWidget(desc)
        row.addLayout(col, 1)
        for w in self._card.findChildren(QLabel):
            w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.adjustSize()

    # animasyon yardımcıları
    def move_to(self, pt, duration=250):
        if self._pos_anim is not None:
            self._pos_anim.stop()
        if duration <= 0:
            self.move(pt)
            return
        a = QPropertyAnimation(self, b"pos", self)
        a.setDuration(duration)
        a.setStartValue(self.pos())
        a.setEndValue(pt)
        a.setEasingCurve(_k_ease_out())
        a.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
        self._pos_anim = a

    def _fade(self, end, duration, curve):
        if self._op_anim is not None:
            self._op_anim.stop()
        a = QPropertyAnimation(self._opacity, b"opacity", self)
        a.setDuration(duration)
        a.setStartValue(self._opacity.opacity())
        a.setEndValue(end)
        a.setEasingCurve(curve)
        a.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
        self._op_anim = a
        return a

    def appear(self, target):
        self.move(QPoint(target.x(), target.y() + 16))
        self.show()
        self.raise_()
        self.move_to(target, 400)
        self._fade(1.0, 400, _k_ease_out())
        self._start_timer()

    def _start_timer(self):
        self._elapsed.start()
        self._timer.start(max(1, self._remaining))

    def enterEvent(self, e):
        if not self._closing and self._timer.isActive():
            self._remaining = max(300, self._remaining - self._elapsed.elapsed())
            self._timer.stop()
        super().enterEvent(e)

    def leaveEvent(self, e):
        if not self._closing and not self._timer.isActive():
            self._start_timer()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        self.dismiss()

    def dismiss(self):
        if self._closing:
            return
        self._closing = True
        self._timer.stop()
        self._host.remove(self)
        self.move_to(QPoint(self.x(), self.y() + 16), 200)
        a = self._fade(0.0, 200, QEasingCurve(QEasingCurve.Type.OutQuad))
        a.finished.connect(self.deleteLater)


class _ToastHost(QObject):
    def __init__(self, window):
        super().__init__(window)
        self._window = window
        self._toasts = []
        window.installEventFilter(self)

    def eventFilter(self, obj, ev):
        if obj is self._window and ev.type() in (QEvent.Type.Resize, QEvent.Type.Move):
            self.relayout(animate=False)
        return False

    def _target(self, toast, bottom):
        x = self._window.width() - _K_TOAST_MARGIN - toast.width()
        return QPoint(x, bottom - toast.height())

    def relayout(self, animate=True):
        bottom = self._window.height() - _K_TOAST_MARGIN
        for t in reversed(self._toasts):
            pt = self._target(t, bottom)
            t.move_to(pt, 250 if animate else 0)
            bottom = pt.y() - _K_TOAST_GAP

    def remove(self, toast):
        if toast in self._toasts:
            self._toasts.remove(toast)
            self.relayout()

    def push(self, toast):
        while len(self._toasts) >= _K_TOAST_MAX:
            self._toasts[0].dismiss()
        toast.adjustSize()
        bottom = self._window.height() - _K_TOAST_MARGIN
        for t in reversed(self._toasts):
            bottom -= t.height() + _K_TOAST_GAP
        self._toasts.append(toast)
        self.relayout()
        toast.appear(self._target(toast, bottom))


def show_toast(parent, message, kind="info", description="", duration_ms=4000):
    if parent is None:
        return None
    try:
        window = parent.window()
        if window is None:
            return None
        host = window.findChild(_ToastHost, options=Qt.FindChildOption.FindDirectChildrenOnly)
        if host is None:
            host = _ToastHost(window)
        toast = Toast(host, window, message, kind, description, duration_ms)
        host.push(toast)
        return toast
    except Exception as ex:
        print(f"[toast] hata: {ex}")
        return None


# ── CommandPalette (cmdk) ───────────────────────────────────────────
class CommandPalette(QDialog):
    ROW_H = 36
    MAX_ROWS = 8

    def __init__(self, parent, commands):
        super().__init__(parent)
        self._commands = list(commands)
        self._visible = []
        self.setWindowFlags(Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedWidth(520)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        frame = QFrame(self)
        frame.setObjectName("k_pal_frame")
        frame.setStyleSheet(
            f"QFrame#k_pal_frame {{ background: {_K_BG}; border: 1px solid {_K_LINE};"
            f" border-radius: 12px; }}")
        root.addWidget(frame)
        col = QVBoxLayout(frame)
        col.setContentsMargins(1, 1, 1, 1)
        col.setSpacing(0)

        self._search = QLineEdit()
        self._search.setPlaceholderText(_("Komut ara…"))
        self._search.setFixedHeight(44)
        self._search.setStyleSheet(
            f"QLineEdit {{ background: transparent; border: none; border-bottom: 1px solid {_K_LINE};"
            f" border-top-left-radius: 11px; border-top-right-radius: 11px; border-radius: 0;"
            f" padding: 0 16px; font-size: 14px; color: {_K_FG}; }}")
        self._search.textChanged.connect(self._refilter)
        self._search.installEventFilter(self)
        col.addWidget(self._search)

        self._list = QListWidget()
        self._list.setFrameShape(QFrame.Shape.NoFrame)
        self._list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._list.setStyleSheet(
            f"QListWidget {{ background: transparent; border: none; outline: none; padding: 4px; }}"
            f"QListWidget::item {{ background: transparent; border-radius: 6px; }}"
            f"QListWidget::item:selected {{ background: {_K_MUTED}; }}")
        self._list.itemClicked.connect(lambda it: self._run(self._list.row(it)))
        col.addWidget(self._list)

        self._empty = QLabel(_("Sonuç yok"))
        self._empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty.setFixedHeight(60)
        self._empty.setStyleSheet(
            f"color: {_K_FG_MUTED}; font-size: 13px; background: transparent; border: none;")
        col.addWidget(self._empty)

        self._refilter("")

    def open_palette(self):
        self._search.clear()
        self._refilter("")
        win = self.parentWidget().window() if self.parentWidget() else None
        if win is not None:
            top_left = win.mapToGlobal(QPoint(0, 0))
            x = top_left.x() + (win.width() - self.width()) // 2
            y = top_left.y() + int(win.height() * 0.18)
            self.move(x, y)
        self.show()
        self._search.setFocus()

    def _refilter(self, text):
        q = text.strip().lower()
        self._visible = []
        self._list.clear()
        for cmd in self._commands:
            icon, title, hint, _cb = cmd
            if not q or q in f"{title} {hint}".lower():
                self._visible.append(cmd)
                self._add_row(icon, title, hint, q)
        has = bool(self._visible)
        self._list.setVisible(has)
        self._empty.setVisible(not has)
        if has:
            self._list.setCurrentRow(0)
            rows = min(len(self._visible), self.MAX_ROWS)
            self._list.setFixedHeight(rows * self.ROW_H + 8)
        self.adjustSize()

    def _add_row(self, icon, title, hint, q):
        item = QListWidgetItem()
        item.setSizeHint(QSize(0, self.ROW_H))
        self._list.addItem(item)
        row = QWidget()
        row.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        lay = QHBoxLayout(row)
        lay.setContentsMargins(10, 0, 10, 0)
        lay.setSpacing(10)
        ic = QLabel(icon)
        ic.setFixedWidth(20)
        ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ic.setStyleSheet(f"color: {_K_FG_MUTED}; font-size: 14px; background: transparent;")
        lay.addWidget(ic)
        tl = QLabel(self._highlight(title, q))
        tl.setTextFormat(Qt.TextFormat.RichText)
        tl.setStyleSheet(f"color: {_K_FG}; font-size: 13px; background: transparent;")
        lay.addWidget(tl, 1)
        hl = QLabel(hint)
        hl.setStyleSheet(f"color: {_K_FG_MUTED}; font-size: 12px; background: transparent;")
        lay.addWidget(hl)
        self._list.setItemWidget(item, row)

    @staticmethod
    def _highlight(title, q):
        i = title.lower().find(q) if q else -1
        if i < 0:
            return _k_html.escape(title)
        j = i + len(q)
        return (f"{_k_html.escape(title[:i])}<b style='font-weight:600'>"
                f"{_k_html.escape(title[i:j])}</b>{_k_html.escape(title[j:])}")

    def _move(self, d):
        n = self._list.count()
        if n:
            self._list.setCurrentRow((self._list.currentRow() + d) % n)

    def _run(self, idx):
        if not (0 <= idx < len(self._visible)):
            return
        cb = self._visible[idx][3]
        self.accept()

        def _call():
            try:
                cb()
            except Exception as ex:
                print(f"[palette] komut hatası: {ex}")
        QTimer.singleShot(0, _call)

    def eventFilter(self, obj, ev):
        if obj is self._search and ev.type() == QEvent.Type.KeyPress:
            k = ev.key()
            if k == Qt.Key.Key_Down:
                self._move(1)
                return True
            if k == Qt.Key.Key_Up:
                self._move(-1)
                return True
            if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self._run(self._list.currentRow())
                return True
        return super().eventFilter(obj, ev)


def install_shortcut(window, sequence, callback):
    sc = QShortcut(QKeySequence(sequence), window)
    sc.activated.connect(callback)
    return sc



def main():
    app = QApplication(sys.argv)
    app.setApplicationName("ET-2920 Tool")
    app.setStyleSheet(STYLESHEET)

    stack = QStackedWidget()
    stack.setWindowTitle(_("ET-2920 — Kontrol Paneli"))
    stack.setMinimumSize(900, 600)
    stack.resize(1000, 660)
    stack.setStyleSheet(f"background: {BG_DARK};")

    win = MainWindow()

    if not SANE_AVAILABLE:
        setup = SetupScreen()
        setup.done.connect(lambda: (stack.setCurrentWidget(win), stack.setWindowTitle(_("ET-2920 — Kontrol Paneli"))))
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
