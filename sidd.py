"""
SiDD - sidd-simple-desktop-dashboard
- Calendario sincronizzato con Google Calendar (indirizzo segreto iCal, solo lettura)
- Task con scadenza (compaiono anche nel calendario)
- Sticky notes
- Lanciatore di programmi e link con un click
- S&P 500: ultimi 3 giorni, questo mese, ultimo anno

Tutti i dati restano sul computer, in un file JSON nella cartella dati dell'utente.
"""
import sys
import os
import json
import uuid
import random
import shutil
import bisect
import hashlib
import threading
import html
import platform
import subprocess
import datetime as dt
from pathlib import Path

import requests

from i18n import _, LANGUAGES, QT_LOCALES, set_language, language
import glass
from brands import brand_for

try:
    from icalendar import Calendar
except ImportError:  # pragma: no cover
    Calendar = None
try:
    import recurring_ical_events
except ImportError:  # pragma: no cover
    recurring_ical_events = None

from PySide6.QtCore import (Qt, QTimer, QDate, QUrl, QObject, Signal, QRunnable, QThreadPool, QPoint,
                            QAbstractNativeEventFilter, QUrlQuery, QEvent, QFileSystemWatcher,
                            QStandardPaths, QLocale, QPointF, QRectF, QSize, QFileInfo, QByteArray, QRect, QLockFile)
from PySide6.QtGui import (QDesktopServices, QTextCharFormat, QColor, QPainter, QPen, QPainterPath,
                           QFont, QLinearGradient, QBrush, QIcon, QAction, QPixmap, QKeySequence,
                           QShortcut, QGuiApplication, QPalette, QImage, QImageReader, QCursor)
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QFrame, QLabel, QPushButton,
                               QToolButton, QHBoxLayout, QVBoxLayout, QGridLayout, QCalendarWidget,
                               QListWidget, QListWidgetItem, QLineEdit, QDateEdit, QCheckBox,
                               QPlainTextEdit, QScrollArea, QMenu, QFileDialog, QInputDialog,
                               QMessageBox, QFileIconProvider, QSizePolicy, QToolTip, QTabBar, QKeySequenceEdit, QDialog,
                               QDialogButtonBox, QStackedLayout, QTableWidget, QTableWidgetItem, QHeaderView,
                               QComboBox, QLayout, QGraphicsOpacityEffect)

import datadir
from google_calendar import GoogleCalendar
import meals
import media

APP_NAME = "SiDD"
APP_VERSION = "1.10.0"
# Aggiornamenti automatici: solo la build ufficiale li riceve. Il file official.py (non su git)
# esiste solo sul PC di chi pubblica le release; chi compila la propria versione modificata non
# riceve aggiornamenti che la sovrascriverebbero, a meno di indicare il proprio repository con
# "update_repo" in config.local.json.
try:
    import official as _official
except ImportError:
    _official = None
UPDATE_REPO = getattr(_official, "UPDATE_REPO", "")
# Segnalazioni bug: indirizzo di un modulo Formspree (o simile). L'email di chi le riceve resta sul
# server del servizio: nel programma e nel traffico c'è solo il codice del modulo.
BUG_REPORT_URL = getattr(_official, "BUG_REPORT_URL", "")
PROJECT_REPO = "Fabio-Va/sidd-simple-desktop-dashboard"  # progetto originale (pagina delle segnalazioni)
OLD_APP_NAME = "Dashboard"  # nome precedente: dati e avvio automatico vengono migrati
IT = QLocale(QLocale.Italian, QLocale.Italy)
SYSTEM = platform.system()  # "Windows", "Darwin", "Linux"

# ---------------------------------------------------------------- tema (colori di sistema Apple)
LIGHT = dict(bg="#F2F2F7", surface="#FFFFFF", surface2="#EFEFF4", ink="#1C1C1E", muted="#8A8A8E",
             line="#E3E3E8", accent="#007AFF", accent_ink="#FFFFFF", chip="#DCEBFF", chip_ink="#0057D9",
             up="#248A3D", down="#D70015", board="#FFFFFF")
DARK = dict(bg="#000000", surface="#1C1C1E", surface2="#2C2C2E", ink="#F5F5F7", muted="#98989F",
            line="#2C2C2E", accent="#0A84FF", accent_ink="#FFFFFF", chip="#0A3A70", chip_ink="#CFE4FF",
            up="#30D158", down="#FF453A", board="#1C1C1E")
# vetro smerigliato: colori semi-trasparenti (#AARRGGBB) sopra lo sfondo sfocato di Windows
GLASS = dict(bg="#2E000000", surface="#26FFFFFF", surface2="#1FFFFFFF", ink="#FFFFFF", muted="#B8FFFFFF",
             line="#2EFFFFFF", accent="#0A84FF", accent_ink="#FFFFFF", chip="#660A84FF", chip_ink="#CFE4FF",
             up="#30D158", down="#FF453A", board="#26FFFFFF", flat="transparent", popup="#2C2C2E", glass=True)
for _t in (LIGHT, DARK):
    _t.update(flat=_t["surface"], popup=_t["surface"], glass=False)
NOTE_COLORS = {"giallo": "#FFE27A", "rosa": "#FFC4D3", "menta": "#BFF0D4", "azzurro": "#C7E0FF"}
NOTE_INK = "#26261F"
FONT = '"Segoe UI Variable Text", "Segoe UI", "SF Pro Text", sans-serif'
FONT_DISPLAY = '"Segoe UI Variable Display", "Segoe UI", "SF Pro Display", sans-serif'
DOCK_WIDTH = 0.30  # frazione della larghezza dello schermo
WIDE_WIDTH = 0.50  # con il tasto «allarga»
T = LIGHT  # tema attivo, impostato all'avvio


# ---------------------------------------------------------------- squircle
def squircle_path(rect, radius, n=4.0, steps=18):
    """Rettangolo con angoli a superellisse (stile Apple, 'continuous corners')."""
    import math
    r = max(0.0, min(radius, rect.width() / 2, rect.height() / 2))
    path = QPainterPath()
    if r <= 0:
        path.addRect(rect)
        return path
    e = 2.0 / n
    L, Tp, R, B = rect.left(), rect.top(), rect.right(), rect.bottom()
    # (centro dell'angolo, segno x, segno y, verso)
    corners = [((R - r, Tp + r), 1, -1, False), ((R - r, B - r), 1, 1, True),
               ((L + r, B - r), -1, 1, False), ((L + r, Tp + r), -1, -1, True)]
    first = True
    for (cx, cy), sx, sy, forward in corners:
        rng = range(steps + 1) if forward else range(steps, -1, -1)
        for k in rng:
            t = (math.pi / 2) * k / steps
            px = cx + sx * r * (math.cos(t) ** e)
            py = cy + sy * r * (math.sin(t) ** e)
            if first:
                path.moveTo(px, py)
                first = False
            else:
                path.lineTo(px, py)
    path.closeSubpath()
    return path


class Squircle(QFrame):
    """QFrame disegnato come squircle; colori presi dal tema o passati a mano."""

    def __init__(self, radius=26, fill="surface", stroke=None):
        super().__init__()
        self.radius, self.fill, self.stroke = radius, fill, stroke
        self.stroke_w = 1.0

    def _c(self, v):
        return QColor(T.get(v, v)) if isinstance(v, str) else v

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        inset = self.stroke_w / 2 if self.stroke else 0
        path = squircle_path(QRectF(self.rect()).adjusted(inset, inset, -inset, -inset), self.radius)
        p.fillPath(path, self._c(self.fill))
        if self.stroke:
            p.setPen(QPen(self._c(self.stroke), self.stroke_w))
            p.drawPath(path)


def draw_spotify(p, size, ink="#000000"):
    """Le tre onde del logo Spotify, da disegnare sul verde."""
    pen = QPen(QColor(ink))
    pen.setCapStyle(Qt.RoundCap)
    p.setBrush(Qt.NoBrush)
    cx = size * 0.5
    for hw, y, w in ((0.31, 0.38, 0.088), (0.26, 0.535, 0.072), (0.21, 0.675, 0.058)):
        pen.setWidthF(size * w)
        p.setPen(pen)
        path = QPainterPath()
        path.moveTo(cx - hw * size, y * size)
        path.quadTo(cx, (y - hw * 0.42) * size, cx + hw * size * 0.98, (y + hw * 0.1) * size)
        p.drawPath(path)


def draw_claude(p, size):
    """Il "sole" di Claude: raggi crema di lunghezza diversa su fondo corallo."""
    import math
    pen = QPen(QColor("#FAF9F5"))
    pen.setCapStyle(Qt.RoundCap)
    c = size / 2
    for i in range(12):
        a = math.radians(i * 30 + 8)
        long_ = (0.33, 0.27, 0.31, 0.25)[i % 4]
        pen.setWidthF(size * (0.075 if i % 2 == 0 else 0.062))
        p.setPen(pen)
        p.drawLine(QPointF(c + math.cos(a) * size * 0.05, c + math.sin(a) * size * 0.05),
                   QPointF(c + math.cos(a) * size * long_, c + math.sin(a) * size * long_))


def draw_chatgpt(p, size):
    """Il "fiore" di OpenAI: sei anelli allungati intrecciati attorno al centro, bianco su nero."""
    pen = QPen(QColor("#FFFFFF"))
    pen.setWidthF(size * 0.05)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    c = size / 2
    for i in range(6):
        p.save()
        p.translate(c, c)
        p.rotate(i * 60)
        p.drawRoundedRect(QRectF(-size * 0.09, -size * 0.30, size * 0.18, size * 0.36), size * 0.09, size * 0.09)
        p.restore()


def _star4(size, r, k=0.18):
    """Stella a quattro punte con i lati curvi (come quella di Gemini)."""
    c, path = size / 2, QPainterPath()
    pts = [(c, c - r), (c + r, c), (c, c + r), (c - r, c)]
    path.moveTo(*pts[0])
    for i in range(4):
        path.quadTo(c + (pts[i][0] + pts[(i + 1) % 4][0] - 2 * c) * k,
                    c + (pts[i][1] + pts[(i + 1) % 4][1] - 2 * c) * k, *pts[(i + 1) % 4])
    return path


def draw_gemini(p, size):
    g = QLinearGradient(size * 0.2, size * 0.8, size * 0.8, size * 0.2)
    g.setColorAt(0, QColor("#1C7DFF"))
    g.setColorAt(0.5, QColor("#6C8BF5"))
    g.setColorAt(1, QColor("#C774E8"))
    p.fillPath(_star4(size, size * 0.34), QBrush(g))


def draw_copilot(p, size):
    """Due petali colorati intrecciati, ispirati al logo di Copilot."""
    for (x, y), cols in (((0.22, 0.18), ("#2870EA", "#1BC5D9")), ((0.40, 0.40), ("#FF9A3C", "#E043A0"))):
        g = QLinearGradient(size * x, size * y, size * (x + 0.38), size * (y + 0.42))
        g.setColorAt(0, QColor(cols[0]))
        g.setColorAt(1, QColor(cols[1]))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(g))
        p.drawRoundedRect(QRectF(size * x, size * y, size * 0.38, size * 0.42), size * 0.13, size * 0.13)


def draw_perplexity(p, size):
    """Il segno di Perplexity: linee che si aprono dal centro come un libro, su fondo scuro."""
    pen = QPen(QColor("#20B8CD"))
    pen.setWidthF(size * 0.045)
    pen.setJoinStyle(Qt.MiterJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    s = size
    l, r, t, b, c = s * 0.27, s * 0.73, s * 0.2, s * 0.8, s * 0.5
    p.drawLine(QPointF(l, s * 0.36), QPointF(r, s * 0.36))               # orizzontale in alto
    p.drawLine(QPointF(c, t), QPointF(c, b))                             # asse
    for x in (l, r):
        p.drawLine(QPointF(x, t), QPointF(c, s * 0.36))                  # dall'alto verso il centro
        p.drawLine(QPointF(c, s * 0.36), QPointF(x, s * 0.56))           # dal centro verso i lati
        p.drawLine(QPointF(x, s * 0.36), QPointF(x, s * 0.70))           # lati
        p.drawLine(QPointF(x, s * 0.70), QPointF(c, s * 0.52))


DRAWINGS = {"spotify": draw_spotify, "claude": draw_claude, "chatgpt": draw_chatgpt, "gemini": draw_gemini,
            "copilot": draw_copilot, "perplexity": draw_perplexity}


def squircle_tile(size, bg, icon=None, letter=None, ink="#FFFFFF", draw=None):
    """Icona quadrata con angoli squircle, come quelle di iOS/macOS. draw = disegno di un logo (DRAWINGS)."""
    dpr = QGuiApplication.primaryScreen().devicePixelRatio() if QGuiApplication.primaryScreen() else 1.0
    pm = QPixmap(int(size * dpr), int(size * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    path = squircle_path(QRectF(0, 0, size, size), size * 0.36, n=5)
    p.fillPath(path, QColor(bg))
    if draw in DRAWINGS:
        p.setClipPath(path)
        DRAWINGS[draw](p, size)
    elif icon is not None:
        s = size * 0.62
        src = icon.pixmap(QSize(int(s * dpr), int(s * dpr)))
        p.drawPixmap(QRectF((size - s) / 2, (size - s) / 2, s, s), src, QRectF(src.rect()))
    elif letter:
        f = QFont()
        f.setPixelSize(int(size * (0.46 if len(letter) == 1 else 0.36)))
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(QColor(ink))
        p.drawText(QRectF(0, 0, size, size), Qt.AlignCenter, letter)
    p.end()
    return QIcon(pm)


def paint_glyph(p, kind, s, color):
    """Disegna un simbolo (più, giro, frecce…) esattamente al centro di un quadrato s x s: i caratteri di un font
    hanno margini diversi e finiscono fuori centro."""
    c = QColor(color)
    pen = QPen(c, s * 0.12, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    pt = lambda x, y: QPointF(x * s, y * s)
    if kind == "plus":
        p.drawLine(pt(0.5, 0.22), pt(0.5, 0.78))
        p.drawLine(pt(0.22, 0.5), pt(0.78, 0.5))
    elif kind == "minus":
        p.drawLine(pt(0.24, 0.5), pt(0.76, 0.5))
    elif kind == "close":
        p.drawLine(pt(0.27, 0.27), pt(0.73, 0.73))
        p.drawLine(pt(0.73, 0.27), pt(0.27, 0.73))
    elif kind in ("left", "right"):
        a, b = (0.6, 0.4) if kind == "left" else (0.4, 0.6)
        path = QPainterPath(pt(a, 0.26))
        path.lineTo(pt(b, 0.5))
        path.lineTo(pt(a, 0.74))
        p.drawPath(path)
    elif kind in ("up", "down"):
        a, b = (0.6, 0.4) if kind == "up" else (0.4, 0.6)
        path = QPainterPath(pt(0.26, a))
        path.lineTo(pt(0.5, b))
        path.lineTo(pt(0.74, a))
        p.drawPath(path)
    elif kind == "pause":
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        for x in (0.3, 0.56):
            p.drawRoundedRect(QRectF(x * s, 0.24 * s, 0.14 * s, 0.52 * s), s * 0.04, s * 0.04)
    elif kind == "play":
        p.setPen(QPen(c, s * 0.06, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(c)
        p.drawPolygon([pt(0.36, 0.24), pt(0.36, 0.76), pt(0.74, 0.5)])
    elif kind == "refresh":
        rect = QRectF(0.24 * s, 0.24 * s, 0.52 * s, 0.52 * s)
        path = QPainterPath()
        path.arcMoveTo(rect, 340)
        path.arcTo(rect, 340, -280)  # in senso orario, finisce in alto a destra
        end = path.currentPosition()
        p.drawPath(path)
        h = s * 0.17  # punta della freccia, nel verso di rotazione
        t, n = QPointF(0.866, 0.5), QPointF(-0.5, 0.866)
        p.setPen(QPen(c, s * 0.05, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(c)
        p.drawPolygon([end + n * h, end - n * h, end + t * (h * 1.4)])
    elif kind == "wide":
        p.drawLine(pt(0.2, 0.5), pt(0.8, 0.5))
        for x, d in ((0.2, 1), (0.8, -1)):
            path = QPainterPath(pt(x + d * 0.13, 0.36))
            path.lineTo(pt(x, 0.5))
            path.lineTo(pt(x + d * 0.13, 0.64))
            p.drawPath(path)
    elif kind == "expand":
        for cx, cy in ((0.22, 0.22), (0.78, 0.22), (0.22, 0.78), (0.78, 0.78)):
            dx, dy = (0.2 if cx < 0.5 else -0.2), (0.2 if cy < 0.5 else -0.2)
            path = QPainterPath(pt(cx + dx, cy))
            path.lineTo(pt(cx, cy))
            path.lineTo(pt(cx, cy + dy))
            p.drawPath(path)


def vec_icon(kind, color, on=None, hover=None, size=18):
    """Icona disegnata (vedi paint_glyph). on = colore da selezionata, hover = colore al passaggio del mouse."""
    dpr = QGuiApplication.primaryScreen().devicePixelRatio() if QGuiApplication.primaryScreen() else 1.0
    icon = QIcon()
    for mode, state, col in ((QIcon.Normal, QIcon.Off, color), (QIcon.Active, QIcon.Off, hover or color),
                             (QIcon.Normal, QIcon.On, on or color), (QIcon.Active, QIcon.On, on or color)):
        pm = QPixmap(int(size * dpr), int(size * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        paint_glyph(p, kind, size, col)
        p.end()
        icon.addPixmap(pm, mode, state)
    return icon


def is_dark():
    try:
        return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
    except Exception:
        return QApplication.palette().window().color().lightness() < 128


def stylesheet(t):
    return f"""
    QWidget {{ color:{t['ink']}; font-family:{FONT}; font-size:14px; }}
    QMainWindow, #root {{ background:{t['bg']}; }}
    #h2 {{ font-family:{FONT_DISPLAY}; font-size:18px; font-weight:600; }}
    #h3 {{ font-family:{FONT_DISPLAY}; font-size:15px; font-weight:600; }}
    #greet {{ font-family:{FONT_DISPLAY}; font-size:26px; font-weight:700; }}
    #clock {{ font-family:{FONT_DISPLAY}; font-size:40px; font-weight:600; }}
    #muted, #status {{ color:{t['muted']}; }}
    #status {{ font-size:12px; }}
    #price {{ font-family:{FONT_DISPLAY}; font-size:28px; font-weight:700; }}
    #msg {{ background:{t['surface2']}; border-radius:12px; padding:9px 12px; color:{t['muted']}; }}
    QPushButton, QToolButton#btn {{ background:{t['accent']}; color:{t['accent_ink']}; border:none;
        border-radius:14px; padding:5px 13px; min-height:18px; font-weight:600; }}
    QPushButton:hover {{ background:{t['chip_ink']}; }}
    QPushButton:disabled {{ background:{t['surface2']}; color:{t['muted']}; }}
    QToolButton#btn {{ background:{t['surface2']}; color:{t['accent']}; }}
    QToolButton#btn:hover {{ background:{t['line']}; }}
    QPushButton#quiet, QDialogButtonBox QPushButton {{ background:{t['surface2']}; color:{t['accent']}; }}
    QPushButton#quiet:hover, QDialogButtonBox QPushButton:hover {{ background:{t['line']}; }}
    QDialogButtonBox QPushButton#primary {{ background:{t['accent']}; color:{t['accent_ink']}; }}
    QDialogButtonBox QPushButton#primary:hover {{ background:{t['chip_ink']}; }}
    QPushButton[compact="true"] {{ padding:0; min-height:28px; max-height:28px; min-width:32px; max-width:32px;
        font-size:15px; }}
    QPushButton#quiet:disabled, QDialogButtonBox QPushButton:disabled {{ background:{t['surface2']};
        color:{t['muted']}; }}
    QToolButton#btn::menu-indicator {{ image:none; width:0; }}
    QToolButton#round {{ background:{t['surface']}; color:{t['muted']}; border:none; border-radius:15px;
        min-width:30px; max-width:30px; min-height:30px; max-height:30px; font-size:14px; }}
    QToolButton#round:hover {{ background:{t['surface2']}; color:{t['ink']}; }}
    QToolButton#round::menu-indicator {{ image:none; width:0; }}
    QToolButton#app {{ background:transparent; border:none; border-radius:14px; padding:4px 2px;
        color:{t['ink']}; font-size:12px; }}
    QToolButton#app:hover {{ background:{t['surface2']}; }}
    QLineEdit, QDateEdit {{ background:{t['surface2']}; border:1.5px solid transparent;
        border-radius:11px; padding:7px 10px; }}
    QLineEdit:focus, QDateEdit:focus {{ border-color:{t['accent']}; }}
    QDateEdit::drop-down {{ border:none; width:22px; }}
    QListWidget {{ background:transparent; border:none; outline:none; }}
    QListWidget::item {{ padding:5px 6px; border-radius:10px; }}
    QListWidget::item:hover {{ background:{t['surface2']}; }}
    QListWidget::item:selected {{ background:{t['chip']}; color:{t['ink']}; }}
    QListWidget::indicator, QCheckBox::indicator {{ width:16px; height:16px; border:1.5px solid {t['muted']};
        border-radius:9px; background:transparent; }}
    QListWidget::indicator:checked, QCheckBox::indicator:checked {{ background:{t['accent']}; border-color:{t['accent']}; }}
    QCalendarWidget QWidget#qt_calendar_navigationbar {{ background:{t['flat']}; }}
    QCalendarWidget QToolButton {{ color:{t['ink']}; background:transparent; font-size:13px; font-weight:600;
        padding:2px 4px; border-radius:8px; }}
    QCalendarWidget QToolButton:hover {{ background:{t['surface2']}; }}
    QCalendarWidget QToolButton::menu-indicator {{ image:none; width:0; }}
    QCalendarWidget QSpinBox {{ font-size:13px; font-weight:600; background:{t['surface2']}; border:none;
        border-radius:6px; padding:1px 2px; }}
    QCalendarWidget QAbstractItemView {{ background:{t['flat']}; selection-background-color:transparent;
        selection-color:{t['ink']}; outline:none; border:none; }}
    QCheckBox {{ spacing:8px; }}
    QPushButton#seg {{ background:{t['surface2']}; color:{t['ink']}; font-weight:500; }}
    QPushButton#seg:hover {{ background:{t['line']}; }}
    QPushButton#seg:checked:hover {{ background:{t['accent']}; }}
    QPushButton#seg:checked {{ background:{t['accent']}; color:{t['accent_ink']}; }}
    QPushButton#seg[day="true"] {{ border:2px solid transparent; }}
    QPushButton#seg[today="true"] {{ border:2px solid {t['accent']}; font-weight:700; }}
    QToolButton#round:checked {{ background:{t['accent']}; color:{t['accent_ink']}; }}
    QTabBar#tabs {{ background:transparent; border:none; border-bottom:1px solid {t['line']}; }}
    QTabBar#tabs::tab {{ background:transparent; color:{t['muted']}; border:none; padding:6px 12px;
        margin-right:2px; border-top-left-radius:10px; border-top-right-radius:10px; font-size:13px;
        font-weight:600; min-width:40px; }}
    QTabBar#tabs::tab:hover {{ background:{t['surface2']}; color:{t['ink']}; }}
    QTabBar#tabs::tab:selected {{ background:{t['surface2']}; color:{t['ink']};
        border-bottom:2px solid {t['accent']}; }}
    QTabBar QToolButton {{ background:{t['surface']}; border:none; border-radius:8px; color:{t['ink']}; }}
    QTabBar QToolButton:disabled {{ background:transparent; }}
    QScrollArea {{ background:transparent; border:none; }}
    QScrollArea > QWidget > QWidget {{ background:transparent; }}
    QScrollArea > QWidget > QWidget#overlay {{ background:{'#F5141416' if t.get('glass') else t['bg']}; }}
    QScrollBar:vertical {{ background:transparent; width:8px; margin:4px 1px; }}
    QScrollBar::handle:vertical {{ background:{t['muted']}; border-radius:3px; min-height:40px; }}
    QScrollBar::handle:vertical:!hover {{ background:{t['line']}; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height:0; width:0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background:none; }}
    QMenu {{ background:{t['popup']}; border:1px solid {t['line']}; padding:5px; }}
    QMenu::item {{ padding:7px 20px; border-radius:8px; }}
    QMenu::item:selected {{ background:{t['chip']}; color:{t['ink']}; }}
    QMenu::separator {{ height:1px; background:{t['line']}; margin:4px 8px; }}
    QDialog, QMessageBox, QInputDialog {{ background:{t['popup']}; }}
    QPlainTextEdit#bugtext {{ background:{t['surface2']}; border:1.5px solid transparent; border-radius:11px;
        padding:6px 8px; }}
    QPlainTextEdit#bugtext:focus {{ border-color:{t['accent']}; }}
    QKeySequenceEdit QLineEdit {{ padding:5px 8px; }}
    QTableWidget {{ background:{t['surface2']}; border:none; border-radius:10px; gridline-color:{t['line']};
        selection-background-color:{t['chip']}; selection-color:{t['ink']}; }}
    QTableWidget QLineEdit {{ padding:2px 4px; border-radius:4px; }}
    QHeaderView::section {{ background:transparent; color:{t['muted']}; border:none; padding:4px 6px;
        font-weight:600; }}
    QComboBox {{ background:transparent; border:none; padding:2px 6px; }}
    QFrame#mealcard {{ background:{t['surface2']}; border:2px solid transparent; border-radius:16px; }}
    QFrame#mealcard[next="true"] {{ border:2px solid {t['accent']}; }}
    #mealicon {{ background:{t['surface']}; border-radius:19px; font-size:20px; }}
    #dish {{ font-family:{FONT_DISPLAY}; font-size:15px; font-weight:600; }}
    QLabel#chip, QLabel#chipprep {{ background:{t['surface']}; border-radius:10px; padding:3px 9px; font-size:12px; }}
    QLabel#chipprep {{ border:1px dashed {t['muted']}; }}
    QComboBox QAbstractItemView {{ background:{t['popup']}; }}
    QToolTip {{ background:{t['popup']}; color:{t['ink']}; border:1px solid {t['line']}; padding:4px 6px; }}
    """


def it_num(v, dec=2):
    """Numero formattato secondo la lingua scelta (1.234,56 / 1,234.56 / 1 234,56)."""
    return IT.toString(float(v), "f", dec)


def apply_language(store):
    """Imposta lingua dei testi e formato di date/numeri."""
    global IT
    set_language(store.data.get("lang", "it"))
    IT = QLocale(QT_LOCALES[language()])
    QLocale.setDefault(IT)


def it_short(dstr):
    d = QDate.fromString(dstr, "yyyy-MM-dd")
    return IT.toString(d, "d MMM")


# ---------------------------------------------------------------- dati
def data_folder():
    """Cartella dei dati: quella di sidd_dir.txt (accanto al programma) se c'è, altrimenti AppData."""
    return datadir.override() or Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation))


class Store:
    DEFAULTS = {"ical_urls": [], "tasks": [], "notes": [], "apps": [],
                "on_bottom": False, "side": "right", "theme": "dark", "hidden": ["meals", "carousel"],
                "presets": {}, "music": "", "ai": "", "collapsed": [], "lang": "it", "markets": ["spx"],
                "custom_markets": [], "weather_loc": None, "hotkey": "Ctrl+Alt+D", "market_labels": "name",
                "wide": False, "detached": False, "screen": "", "order": {}}
    # impostazioni (ripristinabili); il resto sono i tuoi contenuti: note, task, app, calendari,
    # località del meteo e titoli personalizzati
    SETTINGS = ("on_bottom", "side", "theme", "hidden", "presets", "music", "ai", "collapsed", "lang", "markets",
                "hotkey", "market_labels", "wide", "detached", "screen", "order")

    def __init__(self):
        self.dir = data_folder()
        self.google_calendar = GoogleCalendar(app_dir() / "google-calendar-oauth.json")
        self.deleted_events = []
        self.dir.mkdir(parents=True, exist_ok=True)
        self.path = self.dir / "data.json"
        old = self.dir.parent / OLD_APP_NAME / "data.json"
        if not self.path.exists() and self.dir.name == APP_NAME and old.exists():
            try:  # prima installazione col nuovo nome: riprendo i dati della vecchia "Dashboard"
                self.path.write_bytes(old.read_bytes())
            except OSError:
                pass
        self.bak = self.path.with_suffix(".bak.json")  # copia del salvataggio precedente
        self.data = json.loads(json.dumps(self.DEFAULTS))
        # se il file c'è ma non si riesce a leggere, non salvo mai sopra: perderei i dati veri
        self.locked = False
        if self.path.exists():
            loaded = self._read(self.path)
            if not isinstance(loaded, dict) and self.bak.exists():
                prev = self._read(self.bak)
                if isinstance(prev, dict):  # uso il salvataggio precedente
                    if loaded == "corrupt":
                        self._set_aside()
                    loaded = prev
            if isinstance(loaded, dict):
                self.data.update(loaded)
                for k in ("meals", "carousel"):  # pannelli nuovi: partono nascosti
                    if k not in loaded and k not in self.data["hidden"]:
                        self.data["hidden"] = list(self.data["hidden"]) + [k]
            elif loaded == "corrupt":  # file rovinato e niente copia: lo metto da parte e riparto pulito
                self.locked = not self._set_aside()
            else:
                self.locked = True
        self._timer = QTimer(singleShot=True, interval=600)
        self._timer.timeout.connect(self.save_now)
        # modifiche da fuori (es. le skill di Claude che scrivono note): ricarico il file
        # funzione(tipo): "data" = data.json cambiato, "calendar" = aggiorna il calendario, "close" = chiudi
        self.on_external = None
        (self.dir / "chiudi").unlink(missing_ok=True)  # richiesta di chiusura rimasta da prima: non vale più
        self._own_mtime = self._mtime()
        self._base = self._copy(self.data)  # com'è il file: serve a capire cosa ha cambiato SiDD e cosa altri
        self._watch = QFileSystemWatcher([str(self.dir)])
        self._watch.directoryChanged.connect(lambda _p: self._check_timer.start())
        self._check_timer = QTimer(singleShot=True, interval=300)  # aspetto che chi scrive abbia finito
        self._check_timer.timeout.connect(self._check_external)

    def _mtime(self):
        try:
            return self.path.stat().st_mtime_ns
        except OSError:
            return None

    def _check_external(self):
        quit_flag = self.dir / "chiudi"  # comando close di sidd_api
        if quit_flag.exists():
            try:
                quit_flag.unlink()
            except OSError:
                pass
            if self.on_external:
                self.on_external("close")
            return
        flag = self.dir / "aggiorna-calendario"
        if flag.exists():
            try:
                flag.unlink()
            except OSError:
                pass
            if self.on_external:
                self.on_external("calendar")
        if not self.locked:
            self._take_external()

    @staticmethod
    def _copy(data):
        return json.loads(json.dumps(data))

    def _take_external(self):
        """Se il file è cambiato da fuori lo rilegge, tenendo le modifiche di SiDD non ancora scritte che non lo
        toccano. False se c'è una versione nuova ma adesso non si riesce a leggere."""
        m = self._mtime()
        if m is None or m == self._own_mtime:
            return True
        loaded = self._read(self.path, tries=4)
        if not isinstance(loaded, dict):
            return loaded == "corrupt"  # rovinato: lo riscrivo; bloccato o a metà: riprovo
        theirs = self._copy(self.DEFAULTS)
        theirs.update(loaded)
        self.data = datadir.merge(self._base, self._copy(self.data), theirs)
        self._base = theirs
        self._own_mtime = m
        if self.data == theirs:
            self._timer.stop()  # di mio non c'è più niente da scrivere
        else:
            self._timer.start()
        if self.on_external:
            self.on_external("data")
        return True

    def _set_aside(self):
        try:
            self.path.replace(self.path.with_suffix(".corrotto.json"))
            return True
        except OSError:
            return False

    @staticmethod
    def _read(path, tries=20):
        """Contenuto del file; None se non si riesce ad aprirlo, "corrupt" se non è JSON valido.
        All'accensione del PC il file può essere bloccato per qualche istante (antivirus,
        sincronizzazione): riprovo per una decina di secondi prima di arrendermi."""
        import time
        for _i in range(tries):
            try:
                text = path.read_text(encoding="utf-8-sig")
            except OSError:
                time.sleep(0.5 if tries > 4 else 0.1)
                continue
            try:
                return json.loads(text)
            except ValueError:
                return "corrupt"
        return None

    def save(self):
        self._timer.start()

    def save_now(self):
        if self.locked:
            return
        try:
            with datadir.writing(self.path):  # sidd_api non scrive finché non ho finito
                # qualcun altro (le skill, sidd_api) può aver cambiato il file e non l'ho ancora riletto
                if not self._take_external():
                    self._timer.start()  # riprovo tra poco, senza coprire la sua versione
                    return
                self._timer.stop()
                tmp = self.path.with_suffix(".tmp")
                tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
                if self.path.exists():
                    try:
                        shutil.copyfile(self.path, self.bak)
                    except OSError:
                        pass
                datadir.replace(tmp, self.path)
                self._own_mtime = self._mtime()
                self._base = self._copy(self.data)
        except (TimeoutError, PermissionError):
            self._timer.start()  # file occupato: riprovo tra poco


# ---------------------------------------------------------------- lavori in background
class WorkerSignals(QObject):
    done = Signal(object)
    failed = Signal(str)


class Worker(QRunnable):
    def __init__(self, fn, *args):
        super().__init__()
        self.fn, self.args = fn, args
        self.signals = WorkerSignals()

    def run(self):
        try:
            try:
                result = self.fn(*self.args)
            except Exception as e:  # noqa: BLE001
                self.signals.failed.emit(str(e) or e.__class__.__name__)
            else:
                self.signals.done.emit(result)
        except RuntimeError:  # il programma si è chiuso mentre scaricava
            pass


_alive = set()


def run_bg(fn, args, on_done, on_fail):
    w = Worker(fn, *args)
    _alive.add(w)
    w.setAutoDelete(False)
    def safe(fn, v):
        _alive.discard(w)
        try:
            fn(v)
        except RuntimeError:  # il pannello è stato ricostruito (cambio tema) nel frattempo
            pass
    w.signals.done.connect(lambda r: safe(on_done, r))
    w.signals.failed.connect(lambda m: safe(on_fail, m))
    QThreadPool.globalInstance().start(w)


# ---------------------------------------------------------------- calendario (iCal)
def _to_local(x):
    if isinstance(x, dt.datetime):
        return x.astimezone() if x.tzinfo else x
    return x


def calendar_source(url):
    """Servizio da cui viene un indirizzo iCal: ("google", id calendario) / ("outlook", host) / ("apple", "") / (None, "")."""
    import re
    from urllib.parse import urlparse, unquote
    if os.path.exists(url):
        return None, ""
    p = urlparse(url)
    host = (p.hostname or "").lower()
    if host == "google.com" or host.endswith(".google.com"):
        m = re.search(r"/calendar/ical/([^/]+)/", p.path)
        return "google", unquote(m.group(1)) if m else ""
    if any(h in host for h in ("outlook", "office365", "office.com", "live.com")):
        return "outlook", "outlook.office.com" if ("office" in host) else "outlook.live.com"
    if host.endswith("icloud.com"):
        return "apple", ""
    return None, ""


def event_link(source, ev, start, series=()):
    """Indirizzo che apre l'evento (o almeno il suo giorno) nel servizio del calendario.
    series = UID degli eventi ricorrenti: le loro occorrenze hanno un id proprio."""
    import base64
    from urllib.parse import urlencode, urlsplit
    kind, ref = source
    day = start.date() if isinstance(start, dt.datetime) else start
    if kind == "google":
        uid = str(ev.get("UID", "") or "")
        if uid.endswith("@google.com") and ref:
            eid = uid[:-len("@google.com")]
            orig = None
            if uid in series:
                rid = ev.get("RECURRENCE-ID")
                orig = rid.dt if rid is not None else start
            if isinstance(orig, dt.datetime):  # occorrenza di una serie: id_AAAAMMGGTHHMMSSZ
                o = orig if orig.tzinfo else orig.astimezone()
                eid += "_" + o.astimezone(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            elif isinstance(orig, dt.date):
                eid += "_" + orig.strftime("%Y%m%d")
            short = ref.replace("@gmail.com", "@m").replace("@group.calendar.google.com", "@g")  # come fa Google
            code = base64.urlsafe_b64encode(f"{eid} {short}".encode()).decode().rstrip("=")
            link = "https://calendar.google.com/calendar/event?eid=" + code
            if "@" in ref and "calendar.google.com" not in ref:  # calendario personale: apri con quell'account
                link += "&" + urlencode({"authuser": ref})
            return link
    explicit = str(ev.get("URL", "") or "")
    parsed = urlsplit(explicit)
    if parsed.scheme in ("https", "http") and parsed.hostname:
        return explicit
    if kind == "google":
        return f"https://calendar.google.com/calendar/r/day/{day.year}/{day.month}/{day.day}"
    if kind == "outlook":
        mid = "/calendar/0/view/day/" if ref == "outlook.live.com" else "/calendar/view/day/"
        return f"https://{ref}{mid}{day.year}/{day.month}/{day.day}"
    if kind == "apple":
        return "https://www.icloud.com/calendar/"
    return ""


SERVICE_NAMES = {"google": "Google Calendar", "outlook": "Outlook", "apple": "iCloud Calendar"}


def fetch_calendar(urls):
    if Calendar is None:
        raise RuntimeError("Manca il pacchetto icalendar")
    today = dt.date.today()
    start, end = today - dt.timedelta(days=62), today + dt.timedelta(days=200)
    days, errors, ok = {}, [], 0
    for feed_index, raw in enumerate(urls):
        u = raw.strip()
        if not u:
            continue
        if u.lower().startswith("webcal://"):
            u = "https://" + u[9:]
        try:
            if os.path.exists(u):
                content = Path(u).read_bytes()
            else:
                r = requests.get(u, timeout=25, headers={"User-Agent": "SiDD/1.0"})
                r.raise_for_status()
                content = r.content
            cal = Calendar.from_ical(content)
        except Exception as e:  # noqa: BLE001
            errors.append(str(e))
            continue
        ok += 1
        cal_name = str(cal.get("X-WR-CALNAME", "") or "")
        source = calendar_source(u)
        series = {str(c["UID"]) for c in cal.walk("VEVENT")
                  if "UID" in c and any(key in c for key in ("RRULE", "RDATE", "RECURRENCE-ID"))}
        if recurring_ical_events is not None:
            comps = recurring_ical_events.of(cal).between(start, end)
        else:
            comps = list(cal.walk("VEVENT"))
        for event_index, ev in enumerate(comps):
            if str(ev.get("STATUS", "")).upper() == "CANCELLED":
                continue
            ds = ev.get("DTSTART")
            if ds is None:
                continue
            s = _to_local(ds.dt)
            de = ev.get("DTEND")
            e = _to_local(de.dt) if de is not None else None
            title = str(ev.get("SUMMARY", "") or _("(senza titolo)"))
            try:
                link = event_link(source, ev, s, series)
            except Exception:  # noqa: BLE001 - senza link l'evento si vede lo stesso
                link = ""
            uid = str(ev.get("UID", ""))
            original = ev.get("RECURRENCE-ID", ds).dt
            if isinstance(original, dt.datetime):
                original = original.astimezone(dt.timezone.utc)
            metadata = {"title": title, "cal": cal_name, "link": link, "via": source[0],
                        "uid": uid, "recurring": uid in series, "original": original,
                        "calendar_id": source[1] if source[0] == "google" else "",
                        "occurrence": (feed_index, uid or event_index, original.isoformat())}
            if isinstance(s, dt.datetime):
                if not isinstance(e, dt.datetime) or e < s:
                    e = s
                first = s.date()
                last = (e - dt.timedelta(seconds=1)).date() if e > s else first
                label = s.strftime("%H:%M") + ("–" + e.strftime("%H:%M") if e > s else "")
                d = first
                while d <= last and (d - first).days < 31:
                    if start <= d <= end:
                        days.setdefault(d.isoformat(), []).append(
                            {**metadata, "time": label, "sort": s.strftime("%H:%M")})
                    d += dt.timedelta(days=1)
            else:
                if not isinstance(e, dt.date) or e <= s:
                    e = s + dt.timedelta(days=1)
                d = s
                while d < e and (d - s).days < 31:
                    if start <= d <= end:
                        days.setdefault(d.isoformat(), []).append(
                            {**metadata, "time": "tutto il giorno", "sort": "00:00"})
                    d += dt.timedelta(days=1)
    if ok == 0 and errors:
        raise RuntimeError(errors[0])
    for lst in days.values():
        lst.sort(key=lambda x: (x["time"] != "tutto il giorno", x["sort"]))
    return {"days": days, "errors": errors, "fetched": dt.datetime.now().strftime("%H:%M")}


# ---------------------------------------------------------------- mercati
# chiave -> nome, simbolo Yahoo Finance, simbolo Stooq (riserva), unità
MARKETS = {
    "spx": ("S&P 500", "^GSPC", "^spx", "punti"),
    "ndx": ("Nasdaq 100", "^NDX", "^ndx", "punti"),
    "dji": ("Dow Jones", "^DJI", "^dji", "punti"),
    "ftsemib": ("FTSE MIB", "FTSEMIB.MI", None, "punti"),
    "btc": ("Bitcoin", "BTC-USD", "btcusd", "USD"),
    "gold": ("Oro", "GC=F", "xauusd", "USD/oz"),
    "gsci": ("Materie prime", "^SPGSCI", None, "punti"),           # S&P GSCI
    "world": ("MSCI World", "^990100-USD-STRD", None, "punti"),
    "spxt": ("S&P 500 senza tech", "SPXT", None, "USD"),           # ETF S&P 500 ex Information Technology
    "china": ("Cina (Shanghai)", "000001.SS", None, "punti"),     # Shanghai Composite
    "em": ("Paesi emergenti", "EEM", None, "USD"),                 # ETF MSCI Emerging Markets
}
DEFAULT_MARKETS = ["spx"]
# sigla da mostrare nelle schede (impostazione "Sigla"); i titoli personalizzati usano il loro simbolo
TICKERS = {"spx": "SPX", "ndx": "NDX", "dji": "DJI", "ftsemib": "FTSEMIB", "btc": "BTC", "gold": "XAU",
           "gsci": "GSCI", "world": "MXWO", "spxt": "SPXT", "china": "SHCOMP", "em": "EEM"}


def market_ticker(key):
    return key[2:] if key.startswith("c:") else TICKERS.get(key, key.upper())


def sync_custom_markets(store):
    """Aggiunge a MARKETS i titoli personalizzati (chiave "c:SIMBOLO", unità = valuta di Yahoo)."""
    for k in [k for k in MARKETS if k.startswith("c:")]:
        del MARKETS[k]
    for c in store.data.get("custom_markets", []):
        if isinstance(c, dict) and c.get("symbol"):
            MARKETS["c:" + c["symbol"]] = (c.get("name") or c["symbol"], c["symbol"], None, None)


def _yahoo(symbol):
    r = requests.get("https://query1.finance.yahoo.com/v8/finance/chart/" + requests.utils.quote(symbol, safe=""),
                     params={"range": "10y", "interval": "1d"},
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
    r.raise_for_status()
    res = r.json()["chart"]["result"][0]
    closes = res["indicators"]["quote"][0]["close"]
    pts = [(dt.datetime.fromtimestamp(t, dt.timezone.utc).date().isoformat(), float(c))
           for t, c in zip(res["timestamp"], closes) if c is not None]
    meta = res.get("meta", {})
    price = meta.get("regularMarketPrice")
    if price and pts:
        pts[-1] = (pts[-1][0], float(price))
    return pts, "Yahoo Finance", meta.get("currency") or ""


def _stooq(symbol):
    r = requests.get("https://stooq.com/q/d/l/", params={"s": symbol, "i": "d"},
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
    r.raise_for_status()
    lines = r.text.strip().splitlines()
    if not lines or not lines[0].lower().startswith("date"):
        raise RuntimeError("risposta Stooq non valida")
    cutoff = (dt.date.today() - dt.timedelta(days=10 * 366 + 15)).isoformat()
    pts = []
    for ln in lines[1:]:
        p = ln.split(",")
        if len(p) >= 5 and p[0] >= cutoff:
            pts.append((p[0], float(p[4])))
    return pts, "Stooq", ""


def fetch_market(key):
    _name, ysym, ssym, _unit = MARKETS[key]
    errs = []
    for fn, sym in ((_yahoo, ysym), (_stooq, ssym)):
        if not sym:
            continue
        try:
            pts, src, currency = fn(sym)
            if len(pts) >= 5:
                return {"points": pts, "source": src, "currency": currency,
                        "fetched": dt.datetime.now().strftime("%H:%M"), "day": dt.date.today().isoformat()}
            errs.append(f"{src}: pochi dati")
        except Exception as e:  # noqa: BLE001
            errs.append(str(e))
    raise RuntimeError("; ".join(errs))


def fetch_markets(keys, cached=None, force=False):
    """Un titolo si scarica una volta al giorno: se ne ho già uno di oggi (cached) lo riuso, salvo force.
    Se il download fallisce uso l'ultimo salvato (anche di un giorno fa); solo senza nulla do l'errore."""
    today = dt.date.today().isoformat()
    cached = cached or {}
    out = {}
    for k in keys:
        c = cached.get(k)
        has = isinstance(c, dict) and bool(c.get("points"))
        if has and not force and c.get("day") == today:
            out[k] = c
            continue
        try:
            out[k] = fetch_market(k)
        except Exception as e:  # noqa: BLE001
            out[k] = c if has else {"error": str(e)}
    return out


def load_market_cache(path):
    """I dati di mercato salvati sul disco ({titolo: dati}); vuoto se il file manca o è rovinato."""
    try:
        c = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in c.items() if isinstance(v, dict) and v.get("points")} if isinstance(c, dict) else {}


def save_market_cache(path, cache):
    path = Path(path)
    tmp = path.with_suffix(".tmp")
    try:
        tmp.write_text(json.dumps(cache, separators=(",", ":")), encoding="utf-8")
        tmp.replace(path)
    except OSError:
        pass


def range_points(pts, key):
    if len(pts) < 2:
        return []
    last = pts[-1]
    if key == "d3":
        return pts[-4:]
    if key == "mtd":
        ym = last[0][:7]
        idx = next((i for i, p in enumerate(pts) if p[0][:7] == ym), len(pts) - 1)
        return pts[max(0, idx - 1):]
    days = {"y1": 365, "y5": 5 * 365 + 1, "y10": 10 * 365 + 2}.get(key, 365)
    cutoff = (dt.date.fromisoformat(last[0]) - dt.timedelta(days=days)).isoformat()
    idx = next((i for i, p in enumerate(pts) if p[0] >= cutoff), 0)
    return pts[max(0, idx - 1):]


# ---------------------------------------------------------------- meteo (Open-Meteo, gratuito e senza chiave)
# codice meteo WMO -> (emoji di giorno, emoji di notte, descrizione)
WMO = [((0,), "☀️", "🌙", "Sereno"), ((1,), "🌤️", "🌙", "Poco nuvoloso"), ((2,), "⛅", "☁️", "Parzialmente nuvoloso"),
       ((3,), "☁️", "☁️", "Coperto"), ((45, 48), "🌫️", "🌫️", "Nebbia"), ((51, 53, 55, 56, 57), "🌦️", "🌧️", "Pioggerella"),
       ((61, 63, 65, 66, 67), "🌧️", "🌧️", "Pioggia"), ((71, 73, 75, 77), "🌨️", "🌨️", "Neve"),
       ((80, 81, 82), "🌦️", "🌧️", "Rovesci"), ((85, 86), "🌨️", "🌨️", "Rovesci di neve"),
       ((95, 96, 99), "⛈️", "⛈️", "Temporale")]


def wmo(code, day=True):
    for codes, d, n, text in WMO:
        if code in codes:
            return (d if day else n), text
    return "🌡️", ""


def geocode(name):
    """Cerca una località per nome: lista di {"name", "lat", "lon", "label"}."""
    r = requests.get("https://geocoding-api.open-meteo.com/v1/search",
                     params={"name": name, "count": 8, "language": language(), "format": "json"},
                     headers={"User-Agent": f"{APP_NAME}/{APP_VERSION}"}, timeout=20)
    r.raise_for_status()
    out = []
    for x in r.json().get("results", []) or []:
        parts = [x.get("name"), x.get("admin1"), x.get("country")]
        label = ", ".join(dict.fromkeys(p for p in parts if p))
        out.append({"name": x.get("name", name), "lat": x["latitude"], "lon": x["longitude"], "label": label})
    return out


def fetch_weather(lat, lon):
    r = requests.get("https://api.open-meteo.com/v1/forecast", params={
        "latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": 6,
        "current": "temperature_2m,apparent_temperature,weather_code,is_day,wind_speed_10m,relative_humidity_2m",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max"},
        headers={"User-Agent": f"{APP_NAME}/{APP_VERSION}"}, timeout=20)
    r.raise_for_status()
    j = r.json()
    j["fetched"] = dt.datetime.now().strftime("%H:%M")
    return j


# ---------------------------------------------------------------- aggiornamenti (release GitHub)
def version_tuple(v):
    parts = []
    for x in str(v).lstrip("vV").split("."):
        num = "".join(ch for ch in x if ch.isdigit())
        parts.append(int(num) if num else 0)
    return tuple(parts + [0] * (3 - len(parts)))


def update_repo():
    """Repository GitHub da cui arrivano gli aggiornamenti ("" = aggiornamenti disattivati)."""
    return str(LOCAL.get("update_repo") or UPDATE_REPO).strip()


def fetch_latest_release():
    """Ultima release pubblicata: versione, pagina e indirizzo di SiDD.exe."""
    repo = update_repo()
    if not repo:
        return None
    r = requests.get(f"https://api.github.com/repos/{repo}/releases/latest",
                     headers={"Accept": "application/vnd.github+json", "User-Agent": f"{APP_NAME}/{APP_VERSION}"},
                     timeout=20)
    if r.status_code == 404:
        return None  # nessuna release (o repository non pubblico)
    r.raise_for_status()
    j = r.json()
    exe = next((a for a in j.get("assets", []) if a.get("name", "").lower() == "sidd.exe"), None)
    return {"version": j.get("tag_name", "").lstrip("vV"), "page": j.get("html_url", ""),
            "notes": j.get("body") or "",
            "url": exe["browser_download_url"] if exe else None, "size": exe.get("size", 0) if exe else 0}


def download_update(url, size):
    """Scarica la nuova versione accanto all'exe attuale (SiDD.exe.new)."""
    dest = Path(sys.executable).with_suffix(".exe.new")
    with requests.get(url, stream=True, timeout=60, headers={"User-Agent": f"{APP_NAME}/{APP_VERSION}"}) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in r.iter_content(1 << 16):
                f.write(chunk)
    got = dest.stat().st_size
    if got < 1_000_000 or (size and got != size):
        dest.unlink(missing_ok=True)
        raise RuntimeError(_("Download incompleto."))
    return str(dest)


def install_update(new_path):
    """Sostituisce l'exe appena il programma si chiude e lo riapre (script temporaneo)."""
    exe = sys.executable
    script = Path(os.environ.get("TEMP", str(Path(exe).parent))) / "sidd-update.cmd"
    script.write_text(
        "@echo off\r\n"
        "set n=0\r\n"
        ":retry\r\n"
        "timeout /t 1 /nobreak >nul\r\n"
        f'move /y "{new_path}" "{exe}" >nul 2>nul && goto ok\r\n'
        "set /a n+=1\r\n"
        "if %n% lss 30 goto retry\r\n"
        "goto end\r\n"
        ":ok\r\n"
        f'start "" "{exe}"\r\n'
        ":end\r\n"
        'del "%~f0"\r\n', encoding="mbcs" if SYSTEM == "Windows" else "utf-8", errors="replace")
    subprocess.Popen(["cmd", "/c", str(script)], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                     | getattr(subprocess, "DETACHED_PROCESS", 0), close_fds=True)


# ---------------------------------------------------------------- scorciatoia globale (Windows)
HOTKEY_ID = 0x51DD
WM_HOTKEY = 0x0312


def _vk(key):
    """Tasto Qt -> codice virtuale Windows (lettere, numeri, F1–F24, spazio e pochi altri)."""
    k = int(getattr(key, "value", key))
    if 0x41 <= k <= 0x5A or 0x30 <= k <= 0x39:
        return k
    if Qt.Key_F1.value <= k <= Qt.Key_F24.value:
        return 0x70 + k - Qt.Key_F1.value
    return {Qt.Key_Space.value: 0x20, Qt.Key_Home.value: 0x24, Qt.Key_End.value: 0x23,
            Qt.Key_Insert.value: 0x2D, Qt.Key_PageUp.value: 0x21, Qt.Key_PageDown.value: 0x22,
            Qt.Key_Pause.value: 0x13}.get(k)


def set_global_hotkey(text):
    """Registra la combinazione (es. "Ctrl+Alt+D"); "" la toglie. False se non è possibile."""
    if SYSTEM != "Windows":
        return not text
    import ctypes
    user32 = ctypes.windll.user32
    user32.UnregisterHotKey(None, HOTKEY_ID)
    if not text:
        return True
    seq = QKeySequence(text, QKeySequence.PortableText)
    if seq.isEmpty():
        return False
    comb = seq[0]
    mods, flags = comb.keyboardModifiers(), 0x4000  # MOD_NOREPEAT
    for qt_mod, win_mod in ((Qt.AltModifier, 1), (Qt.ControlModifier, 2), (Qt.ShiftModifier, 4),
                            (Qt.MetaModifier, 8)):
        if mods & qt_mod:
            flags |= win_mod
    vk = _vk(comb.key())
    if vk is None or not (flags & 0xB):  # serve almeno Ctrl, Alt o Win
        return False
    return bool(user32.RegisterHotKey(None, HOTKEY_ID, flags, vk))


def screen_key(scr):
    """Come ricordare uno schermo: il nome del monitor; con due monitor uguali anche la posizione."""
    same = [s for s in QGuiApplication.screens() if s.name() == scr.name()]
    if len(same) > 1:
        g = scr.geometry()
        return f"{scr.name()}@{g.x()},{g.y()}"
    return scr.name()


def toggle_window():
    if not _windows:
        return
    w = _windows[-1]
    if w.isVisible() and not w.isMinimized():
        w.hide()
    else:
        w.showNormal()
        w.dock_to_screen(follow=True)  # «dove c'è il mouse»: arriva sullo schermo che stai usando
        w.raise_()
        w.activateWindow()


class HotkeyFilter(QAbstractNativeEventFilter):
    """Riceve da Windows il messaggio della scorciatoia globale."""

    def nativeEventFilter(self, etype, message):
        if bytes(etype) == b"windows_generic_MSG":
            from ctypes import wintypes
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                QTimer.singleShot(0, toggle_window)
                return True, 0
        return False, 0


# ---------------------------------------------------------------- segnalazione bug
def system_info():
    return f"{APP_NAME} {APP_VERSION} · {platform.platform()} · Python {platform.python_version()}"


# ---------------------------------------------------------------- registro degli errori
ERROR_LOG = None  # percorso di errori.log nella cartella dati (lo imposta main)
ERROR_LOG_MAX = 200_000  # oltre questa dimensione tengo solo la seconda metà


def log_error(source, msg):
    """Annota un errore in errori.log (data, scheda, messaggio). Non deve mai far fallire l'app."""
    if not ERROR_LOG:
        return
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} [{source}] {' '.join(str(msg).split())}\n"
    try:
        with open(ERROR_LOG, "a", encoding="utf-8") as f:
            f.write(line)
        if ERROR_LOG.stat().st_size > ERROR_LOG_MAX:
            text = ERROR_LOG.read_text(encoding="utf-8", errors="replace")
            ERROR_LOG.write_text(text[len(text) // 2:].split("\n", 1)[-1], encoding="utf-8")
    except OSError:
        pass


def send_bug_report(text, contact, info):
    """Invia la segnalazione al modulo configurato. Restituisce True se è partita."""
    payload = {"_subject": f"{APP_NAME} – bug report", "message": text,
               "version": APP_VERSION, "system": info or ""}
    if contact:
        payload["email"] = contact  # risposta a chi ha segnalato, se l'ha indicata
    r = requests.post(BUG_REPORT_URL, json=payload, timeout=20,
                      headers={"Accept": "application/json", "User-Agent": f"{APP_NAME}/{APP_VERSION}"})
    r.raise_for_status()
    return True


def github_issue_url(text, info):
    q = QUrlQuery()
    q.addQueryItem("title", "Bug: " + text.strip().splitlines()[0][:80] if text.strip() else "Bug")
    q.addQueryItem("body", text + ("\n\n---\n" + info if info else ""))
    u = QUrl(f"https://github.com/{update_repo() or PROJECT_REPO}/issues/new")
    u.setQuery(q)
    return u.toString(QUrl.FullyEncoded)


class BugDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(_("Segnala un bug"))
        self.setMinimumWidth(420)
        lay = QVBoxLayout(self)
        lay.setSpacing(8)
        lay.addWidget(label(_("Cosa non funziona? Descrivi cosa stavi facendo e cosa è successo."), wrap=True))
        self.text = QPlainTextEdit()
        self.text.setObjectName("bugtext")
        self.text.setMinimumHeight(150)
        lay.addWidget(self.text)
        self.contact = QLineEdit()
        self.contact.setPlaceholderText(_("La tua email (facoltativa, per poterti rispondere)"))
        lay.addWidget(self.contact)
        self.info = QCheckBox(_("Includi versione e sistema operativo"))
        self.info.setChecked(True)
        self.info.setToolTip(system_info())
        lay.addWidget(self.info)
        note = (_("La segnalazione arriva direttamente allo sviluppatore.") if BUG_REPORT_URL else
                _("Si apre la pagina delle segnalazioni su GitHub (serve un account GitHub)."))
        lay.addWidget(label(note, "status", wrap=True))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText(_("Invia"))
        bb.button(QDialogButtonBox.Ok).setObjectName("primary")
        bb.button(QDialogButtonBox.Cancel).setText(_("Annulla"))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)


# ---------------------------------------------------------------- utilità UI
def label(text="", name=None, wrap=False):
    lb = QLabel(text)
    if name:
        lb.setObjectName(name)
    lb.setWordWrap(wrap)
    return lb


class Panel(Squircle):
    """Scheda bianca con angoli squircle, titolo, riga di stato e pulsanti a destra."""

    collapsedChanged = Signal(bool)

    def __init__(self, title, name="panel", compact=False):
        super().__init__(radius=26 if compact else 30, fill="surface")
        self.setObjectName(name)
        sp = 8 if compact else 10
        self.outer = QVBoxLayout(self)
        if compact:
            self.outer.setContentsMargins(12, 12, 12, 12)
        else:
            self.outer.setContentsMargins(18, 14, 18, 18)
        self.outer.setSpacing(sp)
        self.head = QHBoxLayout()
        self.head.setSpacing(4 if compact else 6)
        titles = QVBoxLayout()
        titles.setSpacing(0)
        self.title = label(title, "h3" if compact else "h2")
        self.title.setVisible(bool(title))
        titles.addWidget(self.title)
        self.status = label("", "status")
        self.status.hide()
        titles.addWidget(self.status)
        self.head.addLayout(titles)
        # pallino rosso quando qualcosa non va: il dettaglio finisce nel registro errori
        self.err_dot = QLabel("●")
        self.err_dot.setStyleSheet(f"color:{T['down']}; font-size:11px; padding:{5 if compact else 7}px 2px 0 2px;")
        self.err_dot.hide()
        self.head.addWidget(self.err_dot, 0, Qt.AlignTop)
        self.head.addStretch(1)
        self.outer.addLayout(self.head)
        # contenuto della scheda: si nasconde quando la scheda è ridotta
        self.body = QWidget()
        self.lay = QVBoxLayout(self.body)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(sp)
        self.outer.addWidget(self.body, 1)
        self.collapsed = False
        self.chevron = None
        if T.get("glass"):
            glass.Light.get().register(self)

    def paintEvent(self, ev):
        if not T.get("glass"):
            return super().paintEvent(ev)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = squircle_path(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), self.radius)
        glass.paint_glass(self, p, path)

    def set_status(self, text):
        self.status.setText(text)
        self.status.setVisible(bool(text))

    def set_error(self, summary=None, detail="", log=True):
        """Mostra (o toglie, senza argomenti) il pallino rosso e annota l'errore nel registro."""
        if not summary:
            self.err_dot.hide()
            return
        if log:
            log_error(self.title.text() or self.objectName(), f"{summary} — {detail}" if detail else summary)
        self.err_dot.setToolTip(summary + "\n" + _("Dettagli: ⚙ → Altro → Esporta log errori"))
        self.err_dot.show()

    def enable_collapse(self, store, key):
        """Aggiunge in alto a destra il pulsante per ridurre/espandere la scheda."""
        self.store, self.collapse_key = store, key
        self.chevron = ChevronButton()
        self.chevron.clicked.connect(lambda: self.set_collapsed(not self.collapsed))
        self.head.addWidget(self.chevron)
        self.set_collapsed(key in store.data.get("collapsed", []), save=False)

    def set_collapsed(self, on, save=True):
        self.collapsed = on
        self.body.setVisible(not on)
        for i in range(self.head.count()):  # nasconde i pulsanti d'azione, non il titolo né il pallino
            w = self.head.itemAt(i).widget()
            if w is not None and w is not self.chevron and w is not self.err_dot:
                w.setVisible(not on)
        m = self.outer.contentsMargins()
        self.outer.setContentsMargins(m.left(), m.top(), m.right(),
                                      m.top() if on else (12 if self.radius == 26 else 18))
        self.chevron.set_up(not on)
        self.chevron.setToolTip(_("Espandi") if on else _("Riduci"))
        if save:
            lst = [k for k in self.store.data.get("collapsed", []) if k != self.collapse_key]
            if on:
                lst.append(self.collapse_key)
            self.store.data["collapsed"] = lst
            self.store.save()
        self.collapsedChanged.emit(on)


class ChevronButton(QToolButton):
    """Pulsantino rotondo con una freccetta disegnata (su = riduci, giù = espandi)."""

    def __init__(self):
        super().__init__()
        self.up = True
        self.setFixedSize(26, 26)
        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet("QToolButton{background:transparent;border:none;}")

    def set_up(self, up):
        self.up = up
        self.update()

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        bg = QColor(T["line"] if self.underMouse() else T["surface2"])
        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        p.drawEllipse(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5))
        c = QRectF(self.rect()).center()
        dy = -2.0 if self.up else 2.0
        path = QPainterPath(QPointF(c.x() - 4.5, c.y() - dy))
        path.lineTo(QPointF(c.x(), c.y() + dy))
        path.lineTo(QPointF(c.x() + 4.5, c.y() - dy))
        p.setPen(QPen(QColor(T["muted"]), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)

    def enterEvent(self, e):
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.update()
        super().leaveEvent(e)


class ResponsiveGrid(QWidget):
    """Griglia che sceglie da sola il numero di colonne in base alla larghezza."""

    def __init__(self, min_item_w, spacing=10, item_h=None):
        super().__init__()
        self.min_w, self.sp, self.item_h = min_item_w, spacing, item_h
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(spacing)
        self.items = []
        self._cols = 0
        self.align_right = False

    def set_align_right(self, on):
        if on != self.align_right:
            self.align_right = on
            self._cols = 0
            self.relayout()

    def set_items(self, widgets):
        for w in self.items:
            w.setParent(None)
            w.deleteLater()
        self.items = list(widgets)
        self._cols = 0
        self.relayout()

    def relayout(self):
        w = max(1, self.width())
        cols = max(1, (w + self.sp) // (self.min_w + self.sp))
        if cols == self._cols and self.grid.count() == len(self.items):
            return
        self._cols = cols
        while self.grid.count():
            self.grid.takeAt(0)
        for c in range(max(cols, self.grid.columnCount())):
            self.grid.setColumnStretch(c, 1 if c < cols else 0)
            self.grid.setColumnMinimumWidth(c, 0)
        n = len(self.items)
        for i, it in enumerate(self.items):
            it.setMinimumWidth(0)
            it.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            if self.item_h:
                it.setFixedHeight(self.item_h)
            row, c = divmod(i, cols)
            if self.align_right:
                in_row = min(cols, n - row * cols)  # l'ultima riga può essere incompleta
                c += cols - in_row
            self.grid.addWidget(it, row, c)
        self.updateGeometry()

    def minimumSizeHint(self):
        return QSize(self.min_w, super().minimumSizeHint().height())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.relayout()


def fit_list(lw, min_h=40):
    """Rende una lista alta quanto il suo contenuto (scorre la colonna intera, non la lista)."""
    ls = lw.fontMetrics().lineSpacing()
    for i in range(lw.count()):
        it = lw.item(i)
        it.setSizeHint(QSize(-1, ls * (it.text().count("\n") + 1) + 6))
    lw.doItemsLayout()
    h = sum(lw.sizeHintForRow(i) for i in range(lw.count())) + 2 * lw.frameWidth() + 6
    lw.setFixedHeight(max(min_h, h))


class AutoList(QListWidget):
    """Lista senza barra di scorrimento che si adatta all'altezza del contenuto."""

    def __init__(self):
        super().__init__()
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setWordWrap(False)
        self.setTextElideMode(Qt.ElideRight)
        self._w = -1

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if e.size().width() != self._w:
            self._w = e.size().width()
            QTimer.singleShot(0, lambda: fit_list(self))

    def wheelEvent(self, e):
        e.ignore()  # lascia scorrere la colonna


class TabBar(QTabBar):
    """Schede che non cambiano con la rotella del mouse: la rotella fa scorrere la dashboard."""

    def wheelEvent(self, e):
        e.ignore()


GLYPH_BUTTONS = {"+": "plus", "↻": "refresh", "✕": "close", "‹": "left", "›": "right"}  # testo → simbolo disegnato, al centro


def round_icon(kind):
    """Icona per i pulsanti tondi (#round): grigia, scura al passaggio, bianca sul colore principale se attivi."""
    return vec_icon(kind, T["muted"], on=T["accent_ink"], hover=T["ink"], size=16)


def small_button(text, tip, fn, name=None):
    """Pulsante pieno, nel colore principale (come «+ Nota»). name="quiet" = grigio, per le azioni che tolgono."""
    kind = GLYPH_BUTTONS.get(text)
    b = QPushButton("" if kind else text)
    if kind:
        b.setIcon(vec_icon(kind, T["ink"] if name == "quiet" else T["accent_ink"], size=16))
        b.setIconSize(QSize(16, 16))
        if name != "quiet":
            b.setMinimumWidth(36)
    if name:
        b.setObjectName(name)
    b.setToolTip(tip)
    b.setCursor(Qt.PointingHandCursor)
    if fn is not None:
        b.clicked.connect(fn)
    return b


def open_url(u):
    QDesktopServices.openUrl(QUrl(u))


def gcal_template(text="", day=None):
    from urllib.parse import urlencode
    p = {"action": "TEMPLATE"}
    if text:
        p["text"] = text
    if day:
        d = dt.date.fromisoformat(day)
        p["dates"] = d.strftime("%Y%m%d") + "/" + (d + dt.timedelta(days=1)).strftime("%Y%m%d")
    return "https://calendar.google.com/calendar/render?" + urlencode(p)


# ---------------------------------------------------------------- lanciatore
ICON_BG = ["#007AFF", "#FF9500", "#34C759", "#AF52DE", "#FF2D55", "#32ADE6", "#5856D6", "#FF3B30"]
TILE = 52


def is_link(target):
    t = target.strip().lower()
    return "://" in t or t.startswith(("mailto:", "spotify:", "steam:", "ms-")) and not os.path.exists(target)


def launch(target, args=None):
    if args:
        subprocess.Popen([os.path.expandvars(target)] + list(args), cwd=os.path.dirname(target) or None,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return
    if target.lower().startswith("shell:") and SYSTEM == "Windows":
        os.startfile(target)  # noqa: S606  (app dello Store, es. iTunes)
        return
    if is_link(target):
        open_url(target)
        return
    path = os.path.expanduser(target)
    if not os.path.exists(path):
        raise FileNotFoundError(_("Non trovo «{path}»", path=path))
    if SYSTEM == "Windows":
        os.startfile(path)  # noqa: S606
    elif SYSTEM == "Darwin":
        subprocess.Popen(["open", path])
    else:
        if path.endswith(".desktop"):
            subprocess.Popen(["gio", "launch", path]) if _which("gio") else subprocess.Popen(["xdg-open", path])
        elif os.access(path, os.X_OK) and os.path.isfile(path):
            subprocess.Popen([path], start_new_session=True, cwd=os.path.dirname(path) or None)
        else:
            subprocess.Popen(["xdg-open", path])


# ---- app predefinite, attivabili dalle impostazioni
def app_dir():
    """Cartella del programma (accanto a SiDD.exe o a sidd.py)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent


def window_icon():
    """L'icona di SiDD (icon.ico), dentro l'exe o accanto a sidd.py."""
    return QIcon(str(Path(getattr(sys, "_MEIPASS", app_dir())) / "icon.ico"))


def load_local_config():
    """config.local.json (facoltativo, non va su git): app personali e percorsi di questo PC.
    Vedi config.example.json."""
    p = app_dir() / "config.local.json"
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except (OSError, ValueError):
        return {}


LOCAL = load_local_config()

PRESETS = {
    "epicpen": {"name": "Epic Pen", "color": "#FF2D55", "glyph": "✎",
                "candidates": [r"%ProgramFiles(x86)%\Epic Pen\EpicPen.exe", r"%ProgramFiles%\Epic Pen\EpicPen.exe",
                               r"%LOCALAPPDATA%\Programs\Epic Pen\EpicPen.exe"]},
    "screenshot": {"name": "Screenshot", "color": "#5856D6", "glyph": "✂", "candidates": ["ms-screenclip:"]},
}
PRESET_DEFAULTS = {"epicpen": False, "screenshot": False}
# app personali dal config locale (vedi config.example.json):
#   {"chiave": {"name", "color", "glyph", "ink", "path" | "choices": [{"label", "path", "args", "check"}]}}
# con "choices" il pulsante apre un fumetto con più scelte (es. più versioni dello stesso programma)
for _k, _p in LOCAL.get("presets", {}).items():
    if not (isinstance(_p, dict) and _p.get("name")):
        continue
    _d = {"name": _p["name"], "color": _p.get("color", "#8E8E93"), "ink": _p.get("ink", "#FFFFFF"),
          "glyph": _p.get("glyph", _p["name"][:1].upper()), "tip": _p.get("tip", "")}
    if isinstance(_p.get("choices"), list) and _p["choices"]:
        _d["choices"] = [c for c in _p["choices"] if isinstance(c, dict) and c.get("path")]
    elif _p.get("path"):
        _d["candidates"] = [_p["path"]]
    else:
        continue
    PRESETS[_k] = _d
    PRESET_DEFAULTS.setdefault(_k, True)
PRESET_DEFAULTS.update({k: bool(v) for k, v in LOCAL.get("preset_defaults", {}).items()})
MUSIC = {
    "vlc": {"name": "VLC", "color": "#FF8800", "glyph": "▶",
            "candidates": [r"%ProgramFiles%\VideoLAN\VLC\vlc.exe", r"%ProgramFiles(x86)%\VideoLAN\VLC\vlc.exe"]},
    "itunes": {"name": "iTunes", "color": "#FA2D48", "glyph": "♪",
               "candidates": [r"%ProgramFiles%\iTunes\iTunes.exe",
                              r"shell:AppsFolder\AppleInc.iTunes_nzyj5cx40ttqa!iTunes"]},
    "spotify": {"name": "Spotify", "color": "#1ED760", "glyph": "♫", "draw": "spotify",
                "candidates": [r"%APPDATA%\Spotify\Spotify.exe", "spotify:"]},
}
# assistente IA preferito: l'app installata se c'è, altrimenti il sito
AI_APPS = {
    "claude": {"name": "Claude", "color": "#D97757", "glyph": "C", "draw": "claude",
               "candidates": [r"%LOCALAPPDATA%\AnthropicClaude\claude.exe",
                              r"shell:AppsFolder\Claude_pzs8sxrjxfjjc!Claude", "https://claude.ai/new"]},
    "chatgpt": {"name": "ChatGPT", "color": "#000000", "glyph": "G", "draw": "chatgpt",
                "candidates": [r"shell:AppsFolder\OpenAI.ChatGPT-Desktop_2p2nqsd0c76g0!ChatGPT",
                               "https://chatgpt.com"]},
    "gemini": {"name": "Gemini", "color": "#FFFFFF", "glyph": "G", "draw": "gemini",
               "candidates": ["https://gemini.google.com/app"]},
    "copilot": {"name": "Copilot", "color": "#F3F3F3", "glyph": "C", "draw": "copilot",
                "candidates": ["ms-copilot:", "https://copilot.microsoft.com"]},
    "perplexity": {"name": "Perplexity", "color": "#091717", "glyph": "P", "draw": "perplexity",
                   "candidates": [r"%LOCALAPPDATA%\Programs\Perplexity\Perplexity.exe",
                                  "https://www.perplexity.ai"]},
}


def site_host(url):
    """Sito di un link web (senza "www."), oppure "" se non è un indirizzo http/https."""
    from urllib.parse import urlparse
    if not url.lower().startswith(("http://", "https://")):
        return ""
    return (urlparse(url).hostname or "").lower().removeprefix("www.")


def largest_image(data):
    """L'immagine più grande contenuta nei dati (un .ico ne ha di più misure), o None."""
    from PySide6.QtCore import QBuffer
    from PySide6.QtGui import QImageReader
    buf = QBuffer()
    buf.setData(QByteArray(data))
    buf.open(QBuffer.ReadOnly)
    reader = QImageReader(buf)
    best = None
    for _i in range(max(1, reader.imageCount())):
        img = reader.read()
        if not img.isNull() and (best is None or img.width() > best.width()):
            best = img
        if not reader.jumpToNextImage():
            break
    return best


def fetch_favicon(url, dest):
    """Scarica l'icona di un sito, dal sito stesso, e la salva come PNG in dest.
    Preferisce le icone grandi dichiarate nella pagina (apple-touch-icon, icon con sizes), poi /favicon.ico."""
    import base64
    from html.parser import HTMLParser
    from urllib.parse import urljoin
    hdr = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) SiDD/" + APP_VERSION}
    found = []  # (punteggio, indirizzo)

    class Links(HTMLParser):
        def handle_starttag(self, tag, attrs):
            if tag != "link":
                return
            a = {k.lower(): (v or "") for k, v in attrs}
            rel, href = a.get("rel", "").lower(), a.get("href", "").strip()
            if "icon" not in rel or not href or "mask-icon" in rel:
                return
            if href.lower().split("?")[0].endswith(".svg") or "svg" in a.get("type", ""):
                return  # le SVG non si possono leggere
            sizes = [int(s.split("x")[0]) for s in a.get("sizes", "").lower().split() if s.split("x")[0].isdigit()]
            score = max(sizes) if sizes else (180 if "apple-touch" in rel else 32)
            found.append((min(score, 256), href))  # oltre 256 px non serve: le ridimensiono comunque

    base = url
    try:
        r = requests.get(url, headers=hdr, timeout=12)
        base = r.url
        if "html" in r.headers.get("Content-Type", "html"):
            Links().feed(r.text[:400_000])
    except Exception:  # noqa: BLE001 - provo comunque /favicon.ico
        pass
    cands = [h for _s, h in sorted(found, key=lambda x: -x[0])] + ["/favicon.ico"]
    for href in cands:
        try:
            if href.startswith("data:image/") and ";base64," in href:
                data = base64.b64decode(href.split(",", 1)[1])
            else:
                rr = requests.get(urljoin(base, href), headers=hdr, timeout=12)
                rr.raise_for_status()
                data = rr.content
            img = largest_image(data)
            if img is not None and img.width() >= 16:
                if img.width() > 256:
                    img = img.scaled(256, 256, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                Path(dest).parent.mkdir(parents=True, exist_ok=True)
                img.save(str(dest), "PNG")
                return str(dest)
        except Exception:  # noqa: BLE001 - provo la prossima
            continue
    raise RuntimeError("nessuna icona per " + url)


_favicon_tried = set()  # siti già cercati in questa sessione (anche se non hanno un'icona)


def protocol_registered(scheme):
    """True se un programma gestisce i link "scheme:" (es. claude:, ms-copilot:)."""
    if SYSTEM != "Windows":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, scheme) as k:
            winreg.QueryValueEx(k, "URL Protocol")
        return True
    except OSError:
        return False


def candidate_available(c):
    """Il candidato c'è su questo PC? Percorso esistente, app dello Store installata, link gestito da un'app."""
    if os.path.exists(os.path.expanduser(os.path.expandvars(c))):
        return True
    low = c.lower()
    if low.startswith("shell:appsfolder\\"):  # app dello Store: ha la sua cartella in %LOCALAPPDATA%\Packages
        family = c.split("\\", 1)[1].split("!")[0]
        return (Path(os.environ.get("LOCALAPPDATA", "")) / "Packages" / family).is_dir()
    if low.startswith(("http://", "https://")):
        return False
    scheme = low.split(":", 1)[0] if ":" in low else ""
    return len(scheme) > 1 and protocol_registered(scheme)


def resolve_target(candidates):
    """Il primo candidato presente sul PC (programma, app dello Store, link gestito);
    altrimenti il primo indirizzo/URI (sito web, spotify:, shell:…)."""
    for c in candidates:
        if candidate_available(c):
            p = os.path.expanduser(os.path.expandvars(c))
            return p if os.path.exists(p) else c
    for c in candidates:
        if c.lower().startswith(("http://", "https://", "ms-")):  # siti e link di Windows (ms-screenclip:)
            return c
    for c in candidates:
        if c.lower().startswith("shell:") or is_link(c):
            return c
    return None


def choice_available(c):
    """Una scelta è disponibile se esiste il percorso da controllare (o il programma)."""
    p = os.path.expanduser(os.path.expandvars(c.get("check") or c["path"]))
    return os.path.exists(p) or is_link(c["path"])


def launch_choice(c):
    path = os.path.expanduser(os.path.expandvars(c["path"]))
    args = [str(a) for a in c.get("args", [])]
    if args and not os.path.exists(path):
        raise FileNotFoundError(_("Non trovo «{path}»", path=path))
    launch(path, args or None)


class ChoicePopup(QFrame):
    """Fumetto con più scelte (pulsanti tondi) per un'app con "choices"."""

    def __init__(self, parent, choices, on_pick):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(8)
        for c in choices:
            text = str(c.get("label", "?"))
            b = QToolButton()
            b.setText(text)
            b.setCursor(Qt.PointingHandCursor)
            ok = choice_available(c)
            b.setToolTip(c.get("tip", text) + ("" if ok else " (" + _("non trovato") + ")"))
            b.setStyleSheet(
                f"QToolButton{{background:{T['surface2']};color:{T['ink'] if ok else T['muted']};border:none;"
                f"border-radius:19px;min-width:38px;min-height:38px;max-height:38px;padding:0 6px;"
                f"font-size:16px;font-weight:600;}}"
                f"QToolButton:hover{{background:{T['accent']};color:{T['accent_ink']};}}")
            b.clicked.connect(lambda _c=False, ch=c: (self.close(), on_pick(ch)))
            lay.addWidget(b)

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = squircle_path(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 26)
        p.fillPath(path, QColor(T["popup"]))
        p.setPen(QPen(QColor(T["line"]), 1))
        p.drawPath(path)


def _which(cmd):
    from shutil import which
    return which(cmd)


class Dock(Panel):
    def __init__(self, store):
        super().__init__("")
        self.store = store
        self.editing = False
        self.outer.setContentsMargins(14, 12, 14, 12)
        # barra visibile solo in modalità configurazione
        self.edit_bar = QWidget()
        eb = QHBoxLayout(self.edit_bar)
        eb.setContentsMargins(0, 0, 0, 0)
        eb.setSpacing(6)
        eb.addWidget(label(_("Tocca una tua app per modificarla"), "status"), 1)
        eb.addWidget(small_button(_("+ Programma"), _("Aggiungi un programma o un file"), self.add_program))
        eb.addWidget(small_button(_("+ Link"), _("Aggiungi un sito o un link"), self.add_link))
        self.lay.insertWidget(0, self.edit_bar)
        self.hint = label(_("Nessuna app. Premi la rotella ⚙ in alto per aggiungerne."), "msg", wrap=True)
        self.lay.addWidget(self.hint)
        self.grid = ResponsiveGrid(76, spacing=4, item_h=86)
        self.lay.addWidget(self.grid)
        self.icons = QFileIconProvider()
        self.set_editing(False)

    def set_editing(self, on):
        self.editing = on
        self.edit_bar.setVisible(on)
        self.stroke = "accent" if on else None
        self.stroke_w = 2.0
        self.render()
        self.update()

    def tile_clicked(self, idx, target, btn):
        if self.editing:
            self.menu(idx, btn, QPoint(btn.width() // 2, btn.height() // 2))
        else:
            self.run(target)

    def _tile(self, name, tip, icon):
        b = QToolButton()
        b.setObjectName("app")
        b.setCursor(Qt.PointingHandCursor)
        b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        b.setIconSize(QSize(TILE, TILE))
        b.setText(name if len(name) <= 10 else name[:9] + "…")
        b.setToolTip(tip)
        b.setIcon(icon)
        return b

    def _builtin_tiles(self):
        """App predefinite attive e musica preferita."""
        d = self.store.data
        presets = {**PRESET_DEFAULTS, **d.get("presets", {})}
        out = []
        # (dove sta l'interruttore nelle impostazioni, definizione)
        defs = [(("preset", k), PRESETS[k]) for k in PRESETS if presets.get(k)]
        if d.get("music") in MUSIC:
            defs.append((("music",), MUSIC[d["music"]]))
        if d.get("ai") in AI_APPS:
            defs.append((("ai",), AI_APPS[d["ai"]]))
        for kind, p in defs:
            if "choices" in p:  # app con più scelte: apre il fumetto
                b = self._tile(p["name"], p.get("tip") or _("Scegli cosa aprire"),
                               squircle_tile(TILE, p["color"], letter=p["glyph"], ink=p.get("ink", "#FFFFFF")))
                action = lambda btn=b, ch=p["choices"]: self.show_choices(btn, ch)
            else:
                target = resolve_target(p["candidates"])
                if not target:
                    b = self._tile(p["name"], _("{name}: non trovato su questo computer", name=p["name"]),
                                   squircle_tile(TILE, T["surface2"], letter=p["glyph"], ink=T["muted"]))
                    action = lambda n=p["name"]: QMessageBox.information(
                        self, APP_NAME, _("Non trovo {name} su questo computer.", name=n))
                else:
                    b = self._tile(p["name"], _("Apri {name}", name=p["name"]),
                                   squircle_tile(TILE, p["color"], letter=p["glyph"], draw=p.get("draw")))
                    action = lambda t=target: self.run(t)
            # in configurazione (o con il tasto destro) si può togliere dalla dock
            b.clicked.connect(lambda _c=False, btn=b, k=kind, a=action:
                              self.builtin_menu(k, btn, QPoint(btn.width() // 2, btn.height() // 2))
                              if self.editing else a())
            b.setContextMenuPolicy(Qt.CustomContextMenu)
            b.customContextMenuRequested.connect(lambda pos, btn=b, k=kind: self.builtin_menu(k, btn, pos))
            out.append(b)
        return out

    def builtin_menu(self, kind, btn, pos):
        """Menu di un'app predefinita: la toglie spegnendola come nelle impostazioni."""
        m = QMenu(self)
        rm = m.addAction(_("Rimuovi"))
        if m.exec(btn.mapToGlobal(pos)) != rm:
            return
        main = self.window()
        if kind[0] == "preset":
            main.set_preset(kind[1], False)
        elif kind[0] == "music":
            main.set_music("")
        else:
            main.set_ai("")
        main.settings.sync()

    def show_choices(self, btn, choices):
        pop = ChoicePopup(self.window(), choices, self.pick_choice)
        pop.adjustSize()
        g = btn.mapToGlobal(QPoint(btn.width() // 2, 0))
        scr = btn.screen().availableGeometry()
        x = max(scr.left() + 8, min(g.x() - pop.width() // 2, scr.right() - pop.width() - 8))
        pop.move(x, g.y() - pop.height() - 6)
        pop.show()

    def pick_choice(self, c):
        try:
            launch_choice(c)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, APP_NAME, _("Non riesco ad aprirlo.") + f"\n{e}")

    def render(self):
        apps = self.store.data["apps"]
        tiles = self._builtin_tiles()
        for i, a in enumerate(apps):
            name = a["name"]
            path = os.path.expanduser(a["target"])
            if not is_link(a["target"]) and os.path.exists(path):
                icon = squircle_tile(TILE, T["surface2"], icon=self.icons.icon(QFileInfo(path)))
            elif brand := brand_for(a["target"]):  # sito noto: il colore del suo marchio
                icon = squircle_tile(TILE, brand[0], letter=name[:1].upper(), ink=brand[1], draw=brand[2])
            elif fav := self.favicon(a["target"]):  # altri siti: la loro icona su fondo bianco
                icon = squircle_tile(TILE, "#FFFFFF", icon=fav)
            else:
                icon = squircle_tile(TILE, ICON_BG[sum(map(ord, name)) % len(ICON_BG)], letter=name[:1].upper())
            b = self._tile(name, _("Apri {name}", name=name) + f"\n{a['target']}", icon)
            b.clicked.connect(lambda _c=False, idx=i, t=a["target"], btn=b: self.tile_clicked(idx, t, btn))
            b.setContextMenuPolicy(Qt.CustomContextMenu)
            b.customContextMenuRequested.connect(lambda pos, idx=i, btn=b: self.menu(idx, btn, pos))
            tiles.append(b)
        self.hint.setVisible(not tiles and not self.editing)
        self.grid.setVisible(bool(tiles))
        self.grid.align_right = self.store.data.get("side") != "left"
        self.grid.set_items(tiles)

    def favicon(self, url):
        """Icona del sito dalla cache; se manca la scarica in background e poi ridisegna le app."""
        host = site_host(url)
        if not host:
            return None
        path = self.store.dir / "favicons" / (host + ".png")
        if path.exists():
            ic = QIcon(str(path))
            return None if ic.isNull() else ic
        if host not in _favicon_tried:
            _favicon_tried.add(host)
            run_bg(fetch_favicon, (url, path),
                   lambda _p: (_windows[-1].dock if _windows else self).render(),  # la finestra attuale
                   lambda m, h=host: log_error("App", f"icona di {h}: {m}"))
        return None

    def run(self, target):
        try:
            launch(target)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, APP_NAME, _("Non riesco ad aprirlo.") + f"\n{e}")

    def menu(self, idx, btn, pos):
        m = QMenu(self)
        left = m.addAction(_("Sposta prima"))
        right = m.addAction(_("Sposta dopo"))
        rename = m.addAction(_("Rinomina…"))
        m.addSeparator()
        rm = m.addAction(_("Rimuovi"))
        act = m.exec(btn.mapToGlobal(pos))
        apps = self.store.data["apps"]
        if act == rm:
            apps.pop(idx)
        elif act == left and idx > 0:
            apps[idx - 1], apps[idx] = apps[idx], apps[idx - 1]
        elif act == right and idx < len(apps) - 1:
            apps[idx + 1], apps[idx] = apps[idx], apps[idx + 1]
        elif act == rename:
            name, ok = QInputDialog.getText(self, _("Rinomina"), _("Nome:"), text=apps[idx]["name"])
            if ok and name.strip():
                apps[idx]["name"] = name.strip()
        else:
            return
        self.store.save()
        self.render()

    def add_program(self):
        start = {"Windows": os.path.expandvars(r"%ProgramData%\Microsoft\Windows\Start Menu\Programs"),
                 "Darwin": "/Applications"}.get(SYSTEM, "/usr/share/applications")
        if SYSTEM == "Darwin":
            path = QFileDialog.getExistingDirectory(self, _("Scegli un'app"), start) or \
                   QFileDialog.getOpenFileName(self, _("Scegli un file"), start)[0]
        else:
            path = QFileDialog.getOpenFileName(self, _("Scegli il programma (anche collegamenti .lnk)"), start)[0]
        if not path:
            return
        name = Path(path).stem
        name, ok = QInputDialog.getText(self, _("Nome"), _("Come lo chiamo?"), text=name)
        if not ok:
            return
        self.store.data["apps"].append({"name": name.strip() or Path(path).stem, "target": path})
        self.store.save()
        self.render()

    def add_link(self):
        url, ok = QInputDialog.getText(self, _("Sito o link"),
                                       _("Indirizzo (es. https://mail.google.com, spotify:, discord://, steam://open/main):"))
        if not ok or not url.strip():
            return
        url = url.strip()
        if "://" not in url and ":" not in url.split("/")[0]:
            url = "https://" + url
        if url.lower().startswith(("javascript:", "data:", "file:")):
            return
        guess = url.split("://")[-1].split("/")[0].replace("www.", "").split(".")[0].capitalize() or "Link"
        name, ok = QInputDialog.getText(self, _("Nome"), _("Come lo chiamo?"), text=guess)
        if not ok:
            return
        self.store.data["apps"].append({"name": name.strip() or guess, "target": url})
        self.store.save()
        self.render()


# ---------------------------------------------------------------- grafico
class Chart(QWidget):
    markChanged = Signal(str)  # data del segnalibro ("" = nessuno)

    def __init__(self, theme):
        super().__init__()
        self.t = theme
        self.pts = []
        self.hover = None
        self.mark = ""  # segnalibro: una data, che resta anche cambiando titolo o periodo
        self.setMinimumHeight(170)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_points(self, pts, key=""):
        self.pts = pts
        self.key = key  # periodo scelto: decide le righe guida
        self.hover = None
        self.update()

    def guides(self):
        """Righe guida verticali (indice del punto, etichetta) a seconda del periodo:
        5 anni -> ogni anno, 1 anno -> ogni trimestre (Q1..Q4), questo mese -> ogni settimana,
        3 giorni -> ogni giorno."""
        pts, key = self.pts, getattr(self, "key", "")
        if key in ("y5", "y10"):  # su 10 anni l'anno breve (’17), se no le etichette si accavallano
            year = (lambda d: "’" + d[2:4]) if key == "y10" else (lambda d: d[:4])
            return [(i, year(pts[i][0])) for i in range(1, len(pts)) if pts[i][0][:4] != pts[i - 1][0][:4]]
        if key == "y1":
            q = lambda d: (d[:4], (int(d[5:7]) - 1) // 3 + 1)  # noqa: E731
            return [(i, f"Q{q(pts[i][0])[1]}") for i in range(1, len(pts)) if q(pts[i][0]) != q(pts[i - 1][0])]
        if key == "mtd":  # una riga all'inizio di ogni settimana, con la data del suo primo giorno
            wk = lambda d: dt.date.fromisoformat(d).isocalendar()[:2]  # noqa: E731
            return [(i, it_short(pts[i][0])) for i in range(1, len(pts)) if wk(pts[i][0]) != wk(pts[i - 1][0])]
        if key == "d3":  # il primo punto è la chiusura di partenza; poi i 3 giorni
            return [(i, IT.toString(QDate.fromString(pts[i][0], "yyyy-MM-dd"), "ddd d").replace(".", ""))
                    for i in range(1, len(pts))]
        return []

    def set_mark(self, date):
        self.mark = date or ""
        self.update()

    def _mark_index(self):
        """Punto del grafico più vicino alla data del segnalibro (None se è fuori dal periodo)."""
        if not self.mark or len(self.pts) < 2 or not (self.pts[0][0] <= self.mark <= self.pts[-1][0]):
            return None
        i = bisect.bisect_left([d for d, _v in self.pts], self.mark)
        if i > 0 and (i == len(self.pts) or self._days(self.pts[i - 1][0], self.mark) <= self._days(self.mark, self.pts[i][0])):
            i -= 1
        return i

    @staticmethod
    def _days(a, b):
        return QDate.fromString(a, "yyyy-MM-dd").daysTo(QDate.fromString(b, "yyyy-MM-dd"))

    def _index_at(self, px):
        r, _lo, _hi, _x, _y = self._geom()
        n = len(self.pts)
        return max(0, min(n - 1, round((px - r.left()) / (r.width() / (n - 1)))))

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton or len(self.pts) < 2:
            return
        _r, _lo, _hi, x, _y = self._geom()
        mi = self._mark_index()
        if mi is not None and abs(x(mi) - e.position().x()) <= 10:
            self.mark = ""  # riclic sul segnalibro: lo tolgo
        else:
            self.mark = self.pts[self._index_at(e.position().x())][0]
        self.update()
        self.markChanged.emit(self.mark)

    def _geom(self):
        r = self.rect().adjusted(4, 12, -64, -24)
        vals = [p[1] for p in self.pts]
        lo, hi = min(vals), max(vals)
        span = (hi - lo) or 1
        n = len(self.pts)

        def x(i):
            return r.left() + (0 if n == 1 else i * r.width() / (n - 1))

        def y(v):
            return r.top() + (hi - v) * r.height() / span
        return r, lo, hi, x, y

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        muted = QColor(self.t["muted"])
        if len(self.pts) < 2:
            p.setPen(muted)
            p.drawText(self.rect(), Qt.AlignCenter, _("Dati non disponibili"))
            return
        r, lo, hi, x, y = self._geom()
        up = self.pts[-1][1] >= self.pts[0][1]
        col = QColor(self.t["up"] if up else self.t["down"])
        # base
        pen = QPen(muted, 1, Qt.DashLine)
        p.setPen(pen)
        by = y(self.pts[0][1])
        p.drawLine(QPointF(r.left(), by), QPointF(r.right(), by))
        d0, d1 = (QDate.fromString(self.pts[i][0], "yyyy-MM-dd") for i in (0, -1))
        long_span = d0.daysTo(d1) > 300
        # righe guida leggere (anni, trimestri o giorni), con l'etichetta in alto nel grafico
        guides = self.guides()
        p.setPen(QPen(QColor(self.t["line"]), 1))
        for i, _t in guides:
            p.drawLine(QPointF(x(i), r.top()), QPointF(x(i), r.bottom()))
        path = QPainterPath(QPointF(x(0), y(self.pts[0][1])))
        for i, (_d, v) in enumerate(self.pts[1:], 1):
            path.lineTo(QPointF(x(i), y(v)))
        area = QPainterPath(path)
        area.lineTo(QPointF(x(len(self.pts) - 1), r.bottom()))
        area.lineTo(QPointF(x(0), r.bottom()))
        area.closeSubpath()
        g = QLinearGradient(0, r.top(), 0, r.bottom())
        c1 = QColor(col); c1.setAlpha(60)
        c2 = QColor(col); c2.setAlpha(0)
        g.setColorAt(0, c1); g.setColorAt(1, c2)
        p.fillPath(area, QBrush(g))
        p.setPen(QPen(col, 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(path)
        if len(self.pts) <= 6:
            p.setBrush(col)
            for i, (_d, v) in enumerate(self.pts):
                p.drawEllipse(QPointF(x(i), y(v)), 3.5, 3.5)
        f = p.font(); f.setPointSizeF(max(8.0, f.pointSizeF() - 1.5)); p.setFont(f)
        p.setPen(muted)
        p.drawText(QPointF(r.right() + 8, y(hi) + 4), it_num(hi))
        p.drawText(QPointF(r.right() + 8, y(lo) + 4), it_num(lo))
        fm = p.fontMetrics()
        # estremi sotto il grafico
        lab = (lambda d: IT.toString(d, "MMM yyyy")) if long_span else (lambda d: IT.toString(d, "d MMM"))
        p.drawText(QPointF(r.left(), self.height() - 6), lab(d0))
        lastlab = lab(d1)
        p.drawText(QPointF(r.right() - fm.horizontalAdvance(lastlab), self.height() - 6), lastlab)
        # etichette in alto, subito a destra della loro linea, su una pillola per restare leggibili sopra la curva
        pill = QColor(self.t["popup"])
        pill.setAlpha(220)
        for i, t in guides:
            w, h = fm.horizontalAdvance(t) + 8, fm.height() + 2
            if getattr(self, "key", "") == "d3":  # giorni: centrati sul loro punto
                left = min(max(x(i) - w / 2, r.left()), r.right() - w)
            else:
                left = min(x(i) + 3, r.right() - w)
            box = QRectF(left, r.top() - 6, w, h)
            p.setPen(Qt.NoPen)
            p.setBrush(pill)
            p.drawRoundedRect(box, h / 2, h / 2)
            p.setPen(muted)
            p.drawText(box, Qt.AlignCenter, t)
        # segnalibro: linea tratteggiata, punto e pillola con data e variazione da allora a oggi
        mi = self._mark_index()
        if mi is not None:
            accent = QColor(self.t["accent"])
            mx, my = x(mi), y(self.pts[mi][1])
            p.setPen(QPen(accent, 1.5, Qt.DashLine))
            p.drawLine(QPointF(mx, r.top()), QPointF(mx, r.bottom()))
            p.setPen(QPen(QColor(self.t["surface"] if not self.t.get("glass") else "#FFFFFF"), 2))
            p.setBrush(accent)
            p.drawEllipse(QPointF(mx, my), 5, 5)
            ch = (self.pts[-1][1] / self.pts[mi][1] - 1) * 100 if self.pts[mi][1] else 0
            day = QDate.fromString(self.pts[mi][0], "yyyy-MM-dd")
            text = f"{IT.toString(day, 'd MMM yyyy')} · {'+' if ch >= 0 else '−'}{it_num(abs(ch), 1)}%"
            w, h = fm.horizontalAdvance(text) + 12, fm.height() + 4
            left = mx + 6 if mx + 6 + w <= r.right() else mx - 6 - w
            left = max(r.left(), left)
            box = QRectF(left, r.bottom() - h - 2, w, h)
            p.setPen(Qt.NoPen)
            p.setBrush(accent)
            p.drawRoundedRect(box, h / 2, h / 2)
            p.setPen(QColor(self.t["accent_ink"]))
            p.drawText(box, Qt.AlignCenter, text)
        if self.hover is not None:
            i = self.hover
            p.setPen(QPen(muted, 1))
            p.drawLine(QPointF(x(i), r.top()), QPointF(x(i), r.bottom()))
            p.setBrush(col)
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(x(i), y(self.pts[i][1])), 4, 4)

    def mouseMoveEvent(self, e):
        if len(self.pts) < 2:
            return
        i = self._index_at(e.position().x())
        if i != self.hover:
            self.hover = i
            self.update()
            d, v = self.pts[i]
            if self.pts[0][0][:4] != self.pts[-1][0][:4]:  # il grafico attraversa più anni: mostro anche l'anno
                d = IT.toString(QDate.fromString(d, "yyyy-MM-dd"), "d MMM yyyy")
            else:
                d = it_short(d)
            mi = self._mark_index()
            hint = "\n" + _("Clic: togli il segnalibro") if mi is not None and abs(i - mi) <= 1 else ""
            QToolTip.showText(e.globalPosition().toPoint(), f"{d}  {it_num(v)}{hint}", self)

    def leaveEvent(self, _ev):
        self.hover = None
        self.update()


class RangeCard(Squircle):
    clicked = Signal(str)

    def __init__(self, key, title):
        super().__init__(radius=20, fill="surface2")
        self.key = key
        self.setCursor(Qt.PointingHandCursor)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 8, 10, 10)
        lay.setSpacing(1)
        t = label(title, "status")
        lay.addWidget(t)
        self.val = label("–", "h3")
        lay.addWidget(self.val)

    def set_selected(self, on):
        self.stroke = "accent" if on else None
        self.stroke_w = 2.0
        self.update()

    def mousePressEvent(self, _ev):
        self.clicked.emit(self.key)


class MarketPanel(Panel):
    def __init__(self, store, theme):
        super().__init__(_("Mercati"))
        self.store, self.t = store, theme
        self.pts = []
        self.key = "mtd"
        # i dati si scaricano una volta al giorno e restano sul disco: all'avvio si vedono subito, anche offline
        self.cache_path = store.dir / "market_cache.json"
        self.cache = load_market_cache(self.cache_path)
        self.results = dict(self.cache)   # titolo -> dati scaricati (o errore)
        self.current = None
        # schede in stile browser, una per titolo scelto
        self.tabs = TabBar()
        self.tabs.setObjectName("tabs")
        self.tabs.setDocumentMode(True)
        self.tabs.setExpanding(False)
        self.tabs.setDrawBase(False)
        # nomi sempre interi: se le schede non ci stanno compaiono le frecce per scorrerle
        self.tabs.setElideMode(Qt.ElideNone)
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setCursor(Qt.PointingHandCursor)
        self.tabs.currentChanged.connect(self.show_tab)
        # agli estremi Qt disattiva la freccia: in quel caso la tolgo del tutto
        self._arrows = {b: Qt.LeftArrow if b.objectName() == "ScrollLeftButton" else Qt.RightArrow
                        for b in self.tabs.findChildren(QToolButton)}
        for b in self._arrows:
            b.installEventFilter(self)
        self._sync_arrows()
        self.lay.addWidget(self.tabs)
        self.msg = label(_("Scarico i dati…"), "msg", wrap=True)
        self.lay.addWidget(self.msg)
        row = QHBoxLayout()
        self.price = label("", "price")
        self.when = label("", "muted")
        row.addWidget(self.price)
        row.addWidget(self.when, 0, Qt.AlignBottom)
        row.addStretch(1)
        self.lay.addLayout(row)
        cards = FlowLayout(8)  # vanno a capo se la colonna è stretta (due colonne), invece di uscire dallo schermo
        self.cards = {}
        for k, title in (("d3", _("3 giorni")), ("mtd", _("Questo mese")), ("y1", _("1 anno")),
                         ("y5", _("5 anni")), ("y10", _("10 anni"))):
            c = RangeCard(k, title)
            c.clicked.connect(self.select)
            cards.addWidget(c)
            self.cards[k] = c
        self.lay.addLayout(cards)
        self.chart = Chart(theme)
        self.chart.setMinimumHeight(160)
        self.chart.set_mark(store.data.get("market_mark", ""))
        self.chart.markChanged.connect(self.save_mark)
        self.lay.addWidget(self.chart, 1)
        self.head.addWidget(small_button("↻", _("Aggiorna"), lambda: self.refresh(force=True)))
        self.select("mtd")
        self.set_markets()

    def save_mark(self, date):
        self.store.data["market_mark"] = date
        self.store.save()

    def _sync_arrows(self):
        for b, arrow in self._arrows.items():
            want = arrow if b.isEnabled() else Qt.NoArrow
            if b.arrowType() != want:
                b.setArrowType(want)

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.EnabledChange and obj in self._arrows:
            QTimer.singleShot(0, self._sync_arrows)  # dopo che Qt ha finito di aggiornare le frecce
        return super().eventFilter(obj, ev)

    def markets(self):
        keys = [k for k in self.store.data.get("markets", DEFAULT_MARKETS) if k in MARKETS]
        return keys

    def set_markets(self):
        """Ricrea le schede dai titoli scelti nelle impostazioni."""
        keys = self.markets()
        keep = self.current if self.current in keys else (keys[0] if keys else None)
        self.tabs.blockSignals(True)
        while self.tabs.count():
            self.tabs.removeTab(0)
        symbols = self.store.data.get("market_labels") == "symbol"
        for k in keys:
            name = _(MARKETS[k][0])
            text = market_ticker(k) if symbols else name
            i = self.tabs.addTab(text.replace("&", "&&"))  # "&" sarebbe una scorciatoia
            self.tabs.setTabData(i, k)
            self.tabs.setTabToolTip(i, name if symbols else market_ticker(k))
        self.tabs.setVisible(len(keys) > 1)
        self.tabs.blockSignals(False)
        self.current = keep
        if keep:
            self.tabs.setCurrentIndex(keys.index(keep))
        self.show_tab()

    def show_tab(self, *_a):
        i = self.tabs.currentIndex()
        if i >= 0:
            self.current = self.tabs.tabData(i)
        keys = self.markets()
        if not keys:
            self.pts = []
            self.price.setText("")
            self.when.setText("")
            self.msg.setStyleSheet("")
            self.msg.setText(_("Nessun titolo scelto. Premi la rotella ⚙ e scegline uno in «Mercati»."))
            self.msg.show()
            self.select(self.key)
            return
        res = self.results.get(self.current)
        if res is None:
            self.pts = []
            self.price.setText("")
            self.when.setText("")
            self.msg.setStyleSheet("")
            self.msg.setText(_("Scarico i dati…"))
            self.msg.show()
            for c in self.cards.values():
                c.val.setText("–")
            self.select(self.key)
        elif "error" in res:
            self.pts = []
            self.price.setText("")
            self.when.setText("")
            for c in self.cards.values():
                c.val.setText("–")
            self.select(self.key)
            self.msg.hide()  # il grafico dice già "Dati non disponibili"; l'errore è già nel registro
            self.set_error(self._err_text(self.current), log=False)
        else:
            self.on_data(res)

    def _err_text(self, key):
        name = _(MARKETS[key][0]) if key in MARKETS else ""
        return _("Non riesco a scaricare {name}. Controlla la connessione; riprovo tra 15 minuti.", name=name)

    def refresh(self, force=False):
        """Scarica i titoli che non ho già di oggi; force (il pulsante ↻) li riscarica tutti."""
        keys = self.markets()
        if keys:
            run_bg(fetch_markets, (keys, dict(self.cache), force), self.on_results, self.on_err)

    def on_results(self, results):
        self.results.update(results)
        fresh = {k: v for k, v in results.items() if v.get("points")}
        if any(self.cache.get(k) is not v for k, v in fresh.items()):  # qualcosa di nuovo: lo salvo sul disco
            self.cache.update(fresh)
            keep = set(MARKETS) | set(self.markets())
            self.cache = {k: v for k, v in self.cache.items() if k in keep}
            save_market_cache(self.cache_path, self.cache)
        for k, v in results.items():  # annoto ogni titolo non scaricato, anche se non è la scheda aperta
            if "error" in v:
                log_error(self.title.text(), f"{MARKETS[k][0] if k in MARKETS else k}: {v['error']}")
        self.show_tab()

    def on_data(self, res):
        self.pts = res["points"]
        self.msg.hide()
        self.set_error()
        last = self.pts[-1]
        self.price.setText(it_num(last[1]))
        unit = MARKETS.get(self.current, (None,) * 4)[3]
        unit = _(unit) if unit else res.get("currency", "")
        self.when.setText((unit + " · " if unit else "") + it_short(last[0]))
        for k, c in self.cards.items():
            rp = range_points(self.pts, k)
            if len(rp) >= 2:
                ch = (rp[-1][1] / rp[0][1] - 1) * 100
                c.val.setText(("+" if ch >= 0 else "−") + it_num(abs(ch)) + "%")
                c.val.setStyleSheet(f"color:{self.t['up'] if ch >= 0 else self.t['down']}")
            else:
                c.val.setText("–")
        day = res.get("day") or ""
        when = res["fetched"] if day == dt.date.today().isoformat() or not day else f"{day[8:]}/{day[5:7]} {res['fetched']}"
        self.price.setToolTip(_("Fonte: {src}, aggiornato alle {time}", src=res["source"], time=when))
        self.select(self.key)

    def on_err(self, m):
        self.set_error(self._err_text(self.current), m)
        if self.pts:
            self.msg.hide()

    def select(self, key):
        self.key = key
        for k, c in self.cards.items():
            c.set_selected(k == key)
        self.chart.set_points(range_points(self.pts, key), key)


# ---------------------------------------------------------------- meteo (scheda)
class DayCard(Squircle):
    def __init__(self):
        super().__init__(radius=18, fill="surface2")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 8, 6, 8)
        lay.setSpacing(0)
        self.day = label("", "status")
        self.icon = label("")
        self.icon.setStyleSheet("font-size:22px;")
        self.temp = label("")
        self.temp.setStyleSheet("font-size:12px; font-weight:600;")
        for w in (self.day, self.icon, self.temp):
            w.setAlignment(Qt.AlignCenter)
            lay.addWidget(w)


class WeatherPanel(Panel):
    def __init__(self, store):
        super().__init__(_("Meteo"))
        self.store = store
        self.msg = label("", "msg", wrap=True)
        self.lay.addWidget(self.msg)
        self.now = QWidget()
        row = QHBoxLayout(self.now)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        self.icon = label("")
        self.icon.setStyleSheet("font-size:40px;")
        row.addWidget(self.icon)
        self.temp = label("", "price")
        row.addWidget(self.temp)
        info = QVBoxLayout()
        info.setSpacing(0)
        self.cond = label("", "h3")
        self.extra = label("", "status")
        info.addStretch(1)
        info.addWidget(self.cond)
        info.addWidget(self.extra)
        info.addStretch(1)
        row.addLayout(info, 1)
        self.lay.addWidget(self.now)
        days = QHBoxLayout()
        days.setSpacing(6)
        self.days = [DayCard() for _i in range(6)]
        for c in self.days:
            days.addWidget(c, 1)
        self.lay.addLayout(days)
        self.head.addWidget(small_button("↻", _("Aggiorna"), self.refresh))
        self.render(None)

    def location(self):
        loc = self.store.data.get("weather_loc")
        return loc if isinstance(loc, dict) and "lat" in loc else None

    def refresh(self):
        loc = self.location()
        self.set_status(loc["name"] if loc else "")
        if loc:
            run_bg(fetch_weather, (loc["lat"], loc["lon"]), self.render, self.on_err)
        else:
            self.render(None)

    def on_err(self, m):
        self.set_error(_("Non riesco a scaricare il meteo. Riprovo tra 30 minuti."), m)
        if self.now.isVisible():  # restano i dati dell'ultimo aggiornamento riuscito
            self.msg.hide()
        else:
            self.msg.setStyleSheet("")
            self.msg.setText(_("Meteo non disponibile al momento."))
            self.msg.show()

    def render(self, j):
        has = bool(j)
        if has:
            self.set_error()
        self.now.setVisible(has)
        for c in self.days:
            c.setVisible(has)
        if not has:
            if not self.location():
                self.msg.setStyleSheet("")
                self.msg.setText(_("Imposta la tua località: premi la rotella ⚙ in alto, sezione «Meteo»."))
                self.msg.show()
            return
        self.msg.hide()
        cur, daily = j.get("current", {}), j.get("daily", {})
        icon, text = wmo(cur.get("weather_code"), bool(cur.get("is_day", 1)))
        self.icon.setText(icon)
        self.temp.setText(f"{round(cur.get('temperature_2m', 0))}°")
        self.cond.setText(_(text) if text else "")
        self.extra.setText(_("Percepita {t}° · vento {w} km/h · umidità {h}%",
                             t=round(cur.get("apparent_temperature", 0)), w=round(cur.get("wind_speed_10m", 0)),
                             h=round(cur.get("relative_humidity_2m", 0))))
        self.temp.setToolTip(_("Fonte: {src}, aggiornato alle {time}", src="Open-Meteo", time=j["fetched"]))
        dates = daily.get("time", [])
        for i, c in enumerate(self.days):
            if i >= len(dates):
                c.hide()
                continue
            d = QDate.fromString(dates[i], "yyyy-MM-dd")
            c.day.setText(_("Oggi") if i == 0 else IT.toString(d, "ddd").capitalize().rstrip("."))
            ic, tx = wmo(daily["weather_code"][i])
            c.icon.setText(ic)
            c.temp.setText(f"{round(daily['temperature_2m_max'][i])}° / {round(daily['temperature_2m_min'][i])}°")
            rain = (daily.get("precipitation_probability_max") or [None] * 6)[i]
            c.setToolTip(_(tx) + (f" · {_('pioggia')} {rain}%" if rain is not None else ""))


# ---------------------------------------------------------------- calendario
TASK_DOT = "#FF9500"


class MonthCalendar(QCalendarWidget):
    """Calendario compatto disegnato a mano: i giorni fuori dal mese sono sbiaditi,
    oggi è un cerchio pieno, i giorni con impegni hanno un pallino sotto il numero."""

    def __init__(self):
        super().__init__()
        self.marks = {}  # "yyyy-MM-dd" -> {"ev", "task"}
        self.setLocale(IT)
        self.setFirstDayOfWeek(Qt.Monday)
        self.setGridVisible(False)
        self.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
        self.setHorizontalHeaderFormat(QCalendarWidget.SingleLetterDayNames)
        hf = QTextCharFormat()
        hf.setForeground(QColor(T["muted"]))
        f = QFont(); f.setPixelSize(11); f.setWeight(QFont.DemiBold)
        hf.setFont(f)
        hf.setBackground(QColor(0, 0, 0, 0) if T["glass"] else QColor(T["surface"]))
        self.setHeaderTextFormat(hf)
        for d in (Qt.Monday, Qt.Tuesday, Qt.Wednesday, Qt.Thursday, Qt.Friday, Qt.Saturday, Qt.Sunday):
            self.setWeekdayTextFormat(d, hf)
        for name, kind in (("qt_calendar_prevmonth", "left"), ("qt_calendar_nextmonth", "right")):
            b = self.findChild(QToolButton, name)
            if b:
                b.setText("")
                b.setIcon(vec_icon(kind, T["accent"], size=18))
                b.setIconSize(QSize(18, 18))
                b.setToolButtonStyle(Qt.ToolButtonIconOnly)
                b.setStyleSheet("padding:0 4px;")
        self.setMinimumHeight(215)
        if T["glass"]:
            # i widget interni riempiono lo sfondo con la palette: li rendo trasparenti
            clear = QColor(0, 0, 0, 0)
            for w in [self] + self.findChildren(QWidget):
                pal = w.palette()
                for role in (QPalette.Window, QPalette.Base, QPalette.AlternateBase, QPalette.Button):
                    pal.setColor(role, clear)
                w.setPalette(pal)
                w.setAutoFillBackground(False)
        # la rotella non deve cambiare mese: la giro alla colonna che scorre
        for w in [self] + self.findChildren(QWidget):
            w.installEventFilter(self)

    def eventFilter(self, obj, ev):
        if ev.type() == ev.Type.Wheel:
            p = self.parentWidget()
            while p is not None and not isinstance(p, QScrollArea):
                p = p.parentWidget()
            if p is not None:
                QApplication.sendEvent(p.verticalScrollBar(), ev)
            return True
        return False

    def set_marks(self, marks):
        self.marks = marks
        self.updateCells()

    def paintCell(self, p, rect, date):
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(rect)
        if not T["glass"]:
            p.fillRect(r, QColor(T["surface"]))
        in_month = date.month() == self.monthShown() and date.year() == self.yearShown()
        today = date == QDate.currentDate()
        sel = date == self.selectedDate()
        d = min(r.width() - 4, r.height() - 8, 26.0)
        circ = QRectF(r.center().x() - d / 2, r.top() + 1, d, d)
        ink = QColor(T["ink"])
        if today:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(T["accent"]))
            p.drawEllipse(circ)
            ink = QColor(T["accent_ink"])
        elif sel:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(T["chip"]))
            p.drawEllipse(circ)
            ink = QColor(T["chip_ink"])
        if not in_month and not today:
            ink = QColor(T["muted"])
            ink.setAlpha(110)
        f = QFont()
        f.setPixelSize(12)
        f.setWeight(QFont.Bold if (today or sel) else QFont.Normal)
        p.setFont(f)
        p.setPen(ink)
        p.drawText(circ, Qt.AlignCenter, str(date.day()))
        kinds = self.marks.get(date.toString("yyyy-MM-dd"), ())
        cols = [c for k, c in (("ev", T["accent"]), ("task", TASK_DOT)) if k in kinds]
        if cols:
            y = min(circ.bottom() + 3.5, r.bottom() - 2.5)
            x0 = r.center().x() - (len(cols) - 1) * 3.5
            for i, c in enumerate(cols):
                qc = QColor(c)
                if not in_month:
                    qc.setAlpha(110)
                p.setPen(Qt.NoPen)
                p.setBrush(qc)
                p.drawEllipse(QPointF(x0 + i * 7, y), 2.3, 2.3)
        p.restore()


class CalendarPanel(Panel):
    loaded = Signal(dict)  # giorno "yyyy-MM-dd" -> eventi, a ogni sincronizzazione

    def __init__(self, store, theme, tasks_getter):
        super().__init__(_("Calendario"), compact=True)
        self.store, self.t, self.tasks_getter = store, theme, tasks_getter
        self.days = {}
        self.refresh_id = 0
        self.head.addWidget(small_button("↻", _("Aggiorna"), self.refresh))
        self.head.addWidget(small_button("+", _("Nuovo evento in Google Calendar"), self.new_event))
        self.msg = label("", "msg", wrap=True)
        self.msg.setTextFormat(Qt.RichText)
        self.lay.addWidget(self.msg)
        self.cal = MonthCalendar()
        self.cal.selectionChanged.connect(self.render_agenda)
        self.cal.currentPageChanged.connect(lambda *_: self.cal.updateCells())
        self.lay.addWidget(self.cal)
        self.ag_title = label("", "h3")
        self.lay.addWidget(self.ag_title)
        self.agenda = AutoList()
        self.agenda.itemClicked.connect(self.open_event)
        self.agenda.setMouseTracking(True)
        self.agenda.itemEntered.connect(
            lambda it: self.agenda.viewport().setCursor(
                Qt.PointingHandCursor if it.data(Qt.UserRole) else Qt.ArrowCursor))
        self.lay.addWidget(self.agenda)
        self.lay.addStretch(1)
        self.update_msg()
        self.render_agenda()

    def update_msg(self):
        if not self.store.data["ical_urls"]:
            self.msg.setText(_("Per vedere i tuoi eventi premi la rotella <b>⚙</b> in alto e poi <b>Collega Google Calendar</b>."))
            self.msg.show()
        else:
            self.msg.hide()

    def configure(self):
        text, ok = QInputDialog.getMultiLineText(
            self, _("Collega Google Calendar"), _("ISTRUZIONI_ICAL"),
            "\n".join(self.store.data["ical_urls"]))
        if not ok:
            return
        self.store.data["ical_urls"] = [u.strip() for u in text.splitlines() if u.strip()]
        self.store.save()
        self.update_msg()
        self.refresh()

    def refresh(self):
        urls = self.store.data["ical_urls"]
        self.refresh_id += 1
        refresh_id = self.refresh_id
        if not urls:
            self.days = {}
            self.paint_days()
            self.render_agenda()
            self.loaded.emit(self.days)
            return
        run_bg(fetch_calendar, (urls,),
               lambda res: self.on_data(res) if refresh_id == self.refresh_id else None,
               lambda err: self.on_err(err) if refresh_id == self.refresh_id else None)

    def on_data(self, res):
        self.days = res["days"]
        if not res["errors"]:
            events = [event for entries in self.days.values() for event in entries]
            self.store.deleted_events[:] = [
                deletion for deletion in self.store.deleted_events
                if any(matches_deletion(event, *deletion) for event in events)
            ]
        self.hide_deleted_events()
        note = " (" + _("{n} calendari non raggiungibili", n=len(res["errors"])) + ")" if res["errors"] else ""
        self.title.setToolTip(_("Sincronizzato alle {time}", time=res["fetched"]) + note)
        self.msg.hide()
        if res["errors"]:  # alcuni calendari sì, altri no
            self.set_error(_("{n} calendari non raggiungibili", n=len(res["errors"])), " | ".join(res["errors"]))
        else:
            self.set_error()
        self.paint_days()
        self.render_agenda()
        self.loaded.emit(self.days)

    def hide_deleted_events(self):
        days = {}
        for day, entries in self.days.items():
            remaining = [event for event in entries if not any(
                matches_deletion(event, *deletion) for deletion in self.store.deleted_events)]
            if remaining:
                days[day] = remaining
        self.days = days

    def event_deleted(self, event, following):
        self.store.deleted_events.append((event, following))
        self.hide_deleted_events()
        self.paint_days()
        self.render_agenda()
        self.loaded.emit(self.days)
        self.refresh()

    def on_err(self, m):
        self.set_error(_("Non riesco a leggere il calendario. Controlla la connessione e l’indirizzo iCal."), m)
        self.update_msg()

    def paint_days(self):
        marks = {d: {"ev"} for d in self.days}
        for t in self.tasks_getter():
            if t.get("due") and not t.get("done"):
                marks.setdefault(t["due"], set()).add("task")
        self.cal.set_marks(marks)

    def render_agenda(self):
        qd = self.cal.selectedDate()
        d = qd.toString("yyyy-MM-dd")
        self.ag_title.setText(IT.toString(qd, "dddd d MMMM").capitalize())
        self.agenda.clear()
        evs = self.days.get(d, [])
        tasks = [t for t in self.tasks_getter() if t.get("due") == d and not t.get("done")]
        for e in evs:
            it = QListWidgetItem(f"{e['title']}\n{_(e['time'])}")
            tip = [e["cal"]] if e.get("cal") else []
            if e.get("link"):
                it.setData(Qt.UserRole, e["link"])
                tip.append(_("Clic: apri in {app}", app=SERVICE_NAMES.get(e.get("via"), "")))
            if tip:
                it.setToolTip("\n".join(tip))
            self.agenda.addItem(it)
        for t in tasks:
            self.agenda.addItem(QListWidgetItem(f"{t['text']}\n{_('task')}"))
        if not evs and not tasks:
            it = QListWidgetItem(_("Niente in programma."))
            it.setFlags(Qt.NoItemFlags)
            it.setForeground(QColor(self.t["muted"]))
            self.agenda.addItem(it)
        fit_list(self.agenda)

    def open_event(self, it):
        if it.data(Qt.UserRole):
            open_url(it.data(Qt.UserRole))
        self.agenda.clearSelection()

    def new_event(self):
        open_url(gcal_template(day=self.cal.selectedDate().toString("yyyy-MM-dd")))


# ---------------------------------------------------------------- task
def matches_deletion(event, deleted, following):
    if (event["calendar_id"], event["uid"]) != (deleted["calendar_id"], deleted["uid"]):
        return False
    original, cutoff = event["original"], deleted["original"]
    return original == cutoff or (following and type(original) is type(cutoff) and original > cutoff)


def week_groups(days, today=None):
    """Eventi da lunedì a domenica; quelli con lo stesso nome (ricorrenti) finiscono in un solo gruppo."""
    today = today or dt.date.today()
    d = today - dt.timedelta(days=today.weekday())
    end = d + dt.timedelta(days=6)
    groups = {}
    while d <= end:
        for e in days.get(d.isoformat(), []):
            key = " ".join(e["title"].split()).casefold()
            g = groups.setdefault(key, {"title": e["title"], "items": [], "events": {}})
            g["items"].append((d, e["time"]))
            g["events"].setdefault(e["occurrence"], (d, e))
        d += dt.timedelta(days=1)
    return list(groups.values())  # in ordine di prima comparsa


def week_when(items):
    """Quando cade un gruppo: "mar" / "mar/gio" / "mar/gio/ven", "4 volte", "tutti i giorni", poi l'orario."""
    dates = sorted({d for d, _t in items})
    abbr = lambda d: IT.toString(QDate(d.year, d.month, d.day), "ddd").rstrip(".")  # noqa: E731
    n = len(dates)
    if n >= 7:
        when = _("tutti i giorni")
    elif n >= 4:
        when = _("{n} volte", n=n)
    else:
        when = "/".join(abbr(d) for d in dates)
    times = {t for _d, t in items}
    if len(times) == 1:
        return f"{when} · {_(items[0][1])}"
    if n <= 3:  # pochi giorni con orari diversi: ogni giorno col suo orario
        return ", ".join(f"{abbr(d)} {_(t)}" for d, t in sorted(items))
    return f"{when} · " + _("orari diversi")


class TasksPanel(Panel):
    changed = Signal()
    event_deleted = Signal(dict, bool)

    def __init__(self, store, theme):
        super().__init__(_("Task"), compact=True)
        self.store, self.t = store, theme
        # due schede: i task e gli eventi della settimana
        self.tabs = TabBar()
        self.tabs.setObjectName("tabs")
        self.tabs.setDocumentMode(True)
        self.tabs.setExpanding(False)
        self.tabs.setDrawBase(False)
        self.tabs.setCursor(Qt.PointingHandCursor)
        self.tabs.addTab(_("Task"))
        self.tabs.addTab(_("Questa settimana"))
        self.lay.addWidget(self.tabs)
        self.task_page = QWidget()
        tp = QVBoxLayout(self.task_page)
        tp.setContentsMargins(0, 0, 0, 0)
        tp.setSpacing(self.lay.spacing())
        top = QHBoxLayout()
        top.setSpacing(6)
        self.text = QLineEdit()
        self.text.setPlaceholderText(_("Cosa devi fare?"))
        self.text.returnPressed.connect(self.add)
        top.addWidget(self.text, 1)
        top.addWidget(small_button("+", _("Aggiungi il task"), self.add, "primary"))
        tp.addLayout(top)
        form = QHBoxLayout()
        form.setSpacing(6)
        self.has_due = QCheckBox(_("entro"))
        self.due = QDateEdit(QDate.currentDate())
        self.due.setCalendarPopup(True)
        self.due.setDisplayFormat("dd/MM/yy")
        self.due.setEnabled(False)
        self.has_due.toggled.connect(self.due.setEnabled)
        form.addWidget(self.has_due)
        form.addWidget(self.due, 1)
        tp.addLayout(form)
        self.list = AutoList()
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self.menu)
        self.list.itemChanged.connect(self.toggled)
        QShortcut(QKeySequence.Delete, self.list, activated=self.delete_selected)
        tp.addWidget(self.list)
        self.lay.addWidget(self.task_page)
        self.week = AutoList()
        self.week.setContextMenuPolicy(Qt.CustomContextMenu)
        self.week.customContextMenuRequested.connect(self.week_menu)
        self.deleting_event = False
        self.lay.addWidget(self.week)
        self.lay.addStretch(1)
        self.clear_btn = small_button(_("Pulisci"), _("Togli i task completati"), self.clear_done)
        self.head.addWidget(self.clear_btn)
        self.days = None  # arriva dal calendario
        self.render()
        self.render_week()
        self.tabs.currentChanged.connect(self.show_tab)
        self.tabs.setCurrentIndex(1 if store.data.get("tasks_tab") == "week" else 0)
        self.show_tab(self.tabs.currentIndex())

    def show_tab(self, i):
        week = i == 1
        self.task_page.setVisible(not week)
        self.clear_btn.setVisible(not week)
        self.week.setVisible(week)
        if self.store.data.get("tasks_tab", "tasks") != ("week" if week else "tasks"):
            self.store.data["tasks_tab"] = "week" if week else "tasks"
            self.store.save()

    def set_days(self, days):
        self.days = days
        self.render_week()

    def _week_note(self, text):
        it = QListWidgetItem(text)
        it.setFlags(Qt.NoItemFlags)
        it.setForeground(QColor(self.t["muted"]))
        self.week.addItem(it)

    def render_week(self):
        """Eventi da lunedì a domenica; gli eventi ricorrenti (stesso nome) stanno su una riga sola."""
        self.week.clear()
        today = dt.date.today()
        if not self.store.data["ical_urls"]:
            self._week_note(_("Collega un calendario dalle impostazioni ⚙."))
        elif self.days is None:
            self._week_note("…")
        else:
            for g in week_groups(self.days, today):
                items = g["items"]
                it = QListWidgetItem(f"{g['title']}\n{week_when(items)}")
                it.setFlags(Qt.ItemIsEnabled)
                it.setData(Qt.UserRole, list(g["events"].values()))
                if max(d for d, _t in items) < today:  # già passato
                    it.setForeground(QColor(self.t["muted"]))
                it.setToolTip(g["title"] + "\n" + "\n".join(
                    f"{IT.toString(QDate(d.year, d.month, d.day), 'dddd d MMM')} · {_(t)}" for d, t in items))
                self.week.addItem(it)
            if not self.week.count():
                self._week_note(_("Niente in programma."))
        fit_list(self.week)

    def week_menu(self, pos):
        item = self.week.itemAt(pos)
        events = item.data(Qt.UserRole) if item else None
        if not events:
            return
        menu = QMenu(self)
        actions = {}
        for text, callback in ((_("Modifica"), self.edit_event), (_("Elimina"), self.delete_event)):
            enabled = callback != self.delete_event or not self.deleting_event
            if len(events) == 1:
                action = menu.addAction(text)
                action.setEnabled(enabled)
                actions[action] = (callback, events[0][1])
            else:
                submenu = menu.addMenu(text)
                submenu.setEnabled(enabled)
                for day, event in events:
                    date = IT.toString(QDate(day.year, day.month, day.day), "ddd d MMM")
                    name = f"{date} · {_(event['time'])}"
                    if event["cal"]:
                        name += f" · {event['cal']}"
                    actions[submenu.addAction(name.replace("&", "&&"))] = (callback, event)
        selection = actions.get(menu.exec(self.week.viewport().mapToGlobal(pos)))
        if selection:
            callback, event = selection
            callback(event)

    def edit_event(self, event):
        if event["link"]:
            open_url(event["link"])
        else:
            QMessageBox.information(self, _("Modifica"), _("Nessuna pagina web disponibile per questo evento."))

    def delete_event(self, event):
        google = self.store.google_calendar
        direct = bool(event["calendar_id"] and event["uid"] and google.client_file.is_file())
        if not direct and not event["link"]:
            QMessageBox.information(self, _("Elimina"), _("Il calendario di questo evento è in sola lettura."))
            return
        dialog = QMessageBox(self)
        dialog.setWindowTitle(_("Elimina"))
        dialog.setTextFormat(Qt.PlainText)
        dialog.setText(event["title"])
        prompt = (_("Vuoi eliminare anche le occorrenze successive?") if event["recurring"]
                  else _("Eliminare questo evento?"))
        if not direct:
            prompt += "\n" + _("Completa l’eliminazione nel calendario web con la stessa scelta.")
        dialog.setInformativeText(prompt)
        cancel = dialog.addButton(_("Annulla"), QMessageBox.RejectRole)
        single = dialog.addButton(_("Solo questo evento") if event["recurring"] else _("Elimina"),
                                  QMessageBox.DestructiveRole)
        following = (dialog.addButton(_("Questo e i successivi"), QMessageBox.DestructiveRole)
                     if event["recurring"] else None)
        dialog.setDefaultButton(cancel)
        dialog.setEscapeButton(cancel)
        dialog.exec()
        choice = dialog.clickedButton()
        if choice is None or choice == cancel:
            return
        if not direct:
            open_url(event["link"])
            return
        delete_following = choice == following
        self.deleting_event = True

        def finish(deleted):
            self.deleting_event = False
            if deleted:
                self.event_deleted.emit(event, delete_following)
            else:
                self.delete_event_in_browser(event, delete_following)

        run_bg(google.delete, (event, delete_following), finish, lambda _: finish(False))

    def delete_event_in_browser(self, event, following):
        message = _("L’eliminazione diretta non è disponibile per questo evento.")
        if not event["link"]:
            QMessageBox.information(self, _("Elimina"), message)
            return
        scope = _("Questo e i successivi") if following else _("Solo questo evento")
        if event["recurring"]:
            message += "\n" + _("Nel calendario web scegli «{scope}».", scope=scope)
        dialog = QMessageBox(self)
        dialog.setWindowTitle(_("Elimina"))
        dialog.setText(message)
        browser = dialog.addButton(_("Apri il calendario web"), QMessageBox.AcceptRole)
        cancel = dialog.addButton(_("Annulla"), QMessageBox.RejectRole)
        dialog.setDefaultButton(cancel)
        dialog.setEscapeButton(cancel)
        dialog.exec()
        if dialog.clickedButton() == browser:
            open_url(event["link"])

    def tasks(self):
        return self.store.data["tasks"]

    def add(self):
        txt = self.text.text().strip()
        if not txt:
            return
        due = self.due.date().toString("yyyy-MM-dd") if self.has_due.isChecked() else ""
        self.tasks().append({"id": uuid.uuid4().hex[:10], "text": txt, "due": due, "done": False})
        self.text.clear()
        self.has_due.setChecked(False)
        self.commit()

    def commit(self):
        self.store.save()
        self.render()
        self.changed.emit()

    def render(self):
        self.list.blockSignals(True)
        self.list.clear()
        today = dt.date.today().isoformat()
        open_ = sorted([t for t in self.tasks() if not t["done"]], key=lambda t: t["due"] or "9999")
        done = [t for t in self.tasks() if t["done"]]
        for t in open_ + done:
            due = ""
            if t["due"]:
                due = "\n" + (_("oggi") if t["due"] == today else _("entro il {date}", date=it_short(t["due"])))
            it = QListWidgetItem(t["text"] + due)
            it.setToolTip(t["text"])
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if t["done"] else Qt.Unchecked)
            it.setData(Qt.UserRole, t["id"])
            f = it.font()
            if t["done"]:
                f.setStrikeOut(True)
                it.setForeground(QColor(self.t["muted"]))
            elif t["due"] and t["due"] < today:
                it.setForeground(QColor(self.t["down"]))
            it.setFont(f)
            self.list.addItem(it)
        if not self.tasks():
            it = QListWidgetItem(_("Nessun task. Scrivine uno qui sopra e premi Invio."))
            it.setFlags(Qt.NoItemFlags)
            self.list.addItem(it)
        n = len(open_)
        self.set_status(_("{n} da fare", n=n) if n else "")
        fit_list(self.list)
        self.list.blockSignals(False)

    def _find(self, item):
        tid = item.data(Qt.UserRole) if item else None
        return next((t for t in self.tasks() if t["id"] == tid), None)

    def toggled(self, item):
        t = self._find(item)
        if t:
            t["done"] = item.checkState() == Qt.Checked
            QTimer.singleShot(0, self.commit)

    def delete_selected(self):
        t = self._find(self.list.currentItem())
        if t:
            self.tasks().remove(t)
            self.commit()

    def clear_done(self):
        self.store.data["tasks"] = [t for t in self.tasks() if not t["done"]]
        self.commit()

    def menu(self, pos):
        item = self.list.itemAt(pos)
        t = self._find(item)
        if not t:
            return
        m = QMenu(self)
        ren = m.addAction(_("Modifica testo…"))
        gc = m.addAction(_("Aggiungi a Google Calendar"))
        m.addSeparator()
        rm = m.addAction(_("Elimina"))
        act = m.exec(self.list.mapToGlobal(pos))
        if act == rm:
            self.tasks().remove(t)
            self.commit()
        elif act == ren:
            txt, ok = QInputDialog.getText(self, _("Modifica task"), _("Testo:"), text=t["text"])
            if ok and txt.strip():
                t["text"] = txt.strip()
                self.commit()
        elif act == gc:
            open_url(gcal_template(t["text"], t["due"] or None))


# ---------------------------------------------------------------- pasti (piano settimanale e spesa)
SLOT_NAMES = {"colazione": "Colazione", "pranzo": "Pranzo", "spuntino": "Spuntino", "cena": "Cena",
              "secondo_spuntino": "Secondo spuntino"}
AISLE_NAMES = {"verdura": "Verdura", "frutta": "Frutta", "carne_pesce": "Carne e pesce", "frigo": "Frigo",
               "dispensa": "Dispensa", "surgelati": "Surgelati", "altro": "Altro"}


def day_name(i, short=True):
    """Nome del giorno, 0 = lunedì."""
    return IT.dayName(i + 1, QLocale.ShortFormat if short else QLocale.LongFormat)


def parse_num(text):
    try:
        return max(0.0, float(str(text).replace(",", ".").strip() or 0))
    except ValueError:
        return 0.0


def num_text(v):
    return f"{v:g}".replace(".", ",") if v else ""


class FlowLayout(QLayout):
    """Dispone i widget in riga e va a capo quando non c'è più spazio (come le parole di un testo)."""

    def __init__(self, spacing=6):
        super().__init__()
        self._items = []
        self._sp = spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientations(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self._place(QRect(0, 0, w, 0), move=False)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._place(rect, move=True)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        s = QSize()
        for it in self._items:
            s = s.expandedTo(it.minimumSize())
        return s

    def _place(self, rect, move):
        x, y, line_h = rect.x(), rect.y(), 0
        for it in self._items:
            hint = it.sizeHint()
            if x + hint.width() > rect.right() + 1 and line_h > 0:  # a capo
                x, y = rect.x(), y + line_h + self._sp
                line_h = 0
            if move:
                it.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + self._sp
            line_h = max(line_h, hint.height())
        return y + line_h - rect.y()


class MealCard(QFrame):
    """Un pasto del piano: icona, momento, piatto e gli ingredienti come pastiglie con la loro icona."""

    def __init__(self, meal, people, on_edit, on_menu, upcoming=False, edited=False):
        super().__init__()
        self.setObjectName("mealcard")
        self.setProperty("next", upcoming)
        self.mid, self.on_edit, self.on_menu = meal["id"], on_edit, on_menu
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 12)
        lay.setSpacing(8)
        head = QHBoxLayout()
        head.setSpacing(10)
        icon = label(meals.dish_icon(meal), "mealicon")
        icon.setAlignment(Qt.AlignCenter)
        icon.setFixedSize(38, 38)
        head.addWidget(icon, 0, Qt.AlignTop)
        titles = QVBoxLayout()
        titles.setSpacing(0)
        text = f"{meals.SLOT_ICONS[meal['slot']]}  {_(SLOT_NAMES[meal['slot']]).upper()}"
        if upcoming:
            text += " · " + _("PROSSIMO")
        if edited:
            text += " · ✎ " + _("MODIFICATO")
        kcal = meal.get("kcal", {})
        if kcal:
            text += " · " + "/".join(f"{kcal.get(p['id'], 0):.0f}" if p["id"] in kcal else "–" for p in people) + " kcal"
        slot = label(text, "status")
        slot.setStyleSheet("font-weight:600; letter-spacing:0.5px;")
        titles.addWidget(slot)
        dish = label(meal["dish"] or "—", "dish", wrap=True)
        titles.addWidget(dish)
        head.addLayout(titles, 1)
        lay.addLayout(head)
        if meal["free"]:
            dish.setText(meal["dish"] or _("Pasto libero"))
            if not meal["dish"] or meal["dish"] == _("Pasto libero"):
                dish.setText(_("Pasto libero"))
            lay.addWidget(label(_("Non entra nella spesa") if meal["dish"] and meal["dish"] != _("Pasto libero")
                                else _("Pasto libero (non entra nella spesa)"), "status", wrap=True))
        elif meal["ingredients"]:
            flow = FlowLayout(5)
            for ing in meal["ingredients"]:
                portions = "/".join(num_text(ing["qty"].get(p["id"], 0)) or "0" for p in people)
                chip = QLabel(f"{meals.food_icon(ing['name'], ing['aisle'])} {html.escape(ing['name'])} "
                              f"<span style='color:{T['muted']}'>{portions} {ing['unit']}</span>")
                chip.setTextFormat(Qt.RichText)
                chip.setObjectName("chipprep" if ing.get("batch") else "chip")
                if ing.get("batch"):
                    chip.setToolTip(_("Viene dalle preparazioni del weekend: non va in spesa"))
                flow.addWidget(chip)
            lay.addLayout(flow)

    def mouseDoubleClickEvent(self, e):
        self.on_edit(self.mid)

    def contextMenuEvent(self, e):
        self.on_menu(self.mid, e.globalPos())


class MealDialog(QDialog):
    """Modifica di un pasto (piatto, giorni, ingredienti con le porzioni di ognuno) oppure, con
    batch=True, delle preparazioni del weekend (solo ingredienti con una quantità totale)."""

    def __init__(self, parent, people, meal=None, batch=None, avoid=(), day_mode=False, fixed_slot=False):
        super().__init__(parent)
        self.day_mode = day_mode  # un pasto di una data: niente giorni da scegliere
        self.people, self.batch_mode, self.avoid = people, batch is not None, list(avoid)
        self.setWindowTitle(_("Preparazioni del weekend") if self.batch_mode else _("Pasto"))
        self.setMinimumWidth(560)
        lay = QVBoxLayout(self)
        lay.setSpacing(8)
        meal = meal or {"days": [0], "slot": "pranzo", "dish": "", "free": False, "ingredients": []}
        self.meal = meal
        if self.batch_mode:
            lay.addWidget(label(_("Quello che cucini in anticipo (legumi, ragù…): va in spesa una volta sola. "
                                  "Nei pasti segna «prep.» sugli ingredienti che ne vengono."), "status", wrap=True))
        else:
            self.dish = QLineEdit(meal["dish"])
            self.dish.setPlaceholderText(_("Piatto (es. Riso con verdure al forno)"))
            lay.addWidget(self.dish)
            row = QHBoxLayout()
            row.setSpacing(4)
            self.slot_btns = {}
            for k, name in SLOT_NAMES.items():
                b = small_button(_(name), _(name), None, "seg")
                b.setCheckable(True)
                b.setAutoExclusive(True)
                b.setChecked(k == meal["slot"])
                b.setEnabled(not fixed_slot or k == meal["slot"])
                self.slot_btns[k] = b
                row.addWidget(b)
            row.addStretch(1)
            lay.addLayout(row)
            row = QHBoxLayout()
            row.setSpacing(4)
            self.day_cbs = []
            for i in range(0 if day_mode else 7):
                cb = QCheckBox(day_name(i))
                cb.setChecked(i in meal["days"])
                self.day_cbs.append(cb)
                row.addWidget(cb)
            row.addStretch(1)
            lay.addLayout(row)
            self.free = QCheckBox(_("Pasto libero (non entra nella spesa)"))
            self.free.setChecked(meal["free"])
            lay.addWidget(self.free)
        cols = [_("Ingrediente")] + ([_("Quantità")] if self.batch_mode else [p["name"] for p in people])
        cols += [_("Unità"), _("Reparto")] + ([] if self.batch_mode else [_("prep.")])
        self.table = QTableWidget(0, len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for c in range(1, len(cols)):
            self.table.horizontalHeader().setSectionResizeMode(c, QHeaderView.ResizeToContents)
        self.table.setMinimumHeight(220)
        if not self.batch_mode:
            self.table.horizontalHeaderItem(len(cols) - 1).setToolTip(
                _("Viene dalle preparazioni del weekend: non va in spesa"))
        for ing in (batch if self.batch_mode else meal["ingredients"]):
            self.add_row(ing)
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        row.setSpacing(6)
        row.addWidget(small_button(_("+ Ingrediente"), _("Aggiungi una riga"), lambda: self.add_row()))
        row.addWidget(small_button(_("Rimuovi riga"), _("Togli l'ingrediente selezionato"), self.remove_row, "quiet"))
        row.addStretch(1)
        lay.addLayout(row)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText(_("Salva"))
        bb.button(QDialogButtonBox.Ok).setObjectName("primary")
        bb.button(QDialogButtonBox.Cancel).setText(_("Annulla"))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def add_row(self, ing=None):
        ing = ing or {"name": "", "qty": 0 if self.batch_mode else {}, "unit": "g", "aisle": "dispensa"}
        r = self.table.rowCount()
        self.table.insertRow(r)
        self.table.setItem(r, 0, QTableWidgetItem(ing["name"]))
        c = 1
        if self.batch_mode:
            self.table.setItem(r, c, QTableWidgetItem(num_text(ing["qty"])))
            c += 1
        else:
            for p in self.people:
                self.table.setItem(r, c, QTableWidgetItem(num_text(ing["qty"].get(p["id"], 0))))
                c += 1
        unit = QComboBox()
        unit.addItems(meals.UNITS)
        unit.setCurrentText(ing["unit"])
        self.table.setCellWidget(r, c, unit)
        aisle = QComboBox()
        for k in meals.AISLES:
            aisle.addItem(_(AISLE_NAMES[k]), k)
        aisle.setCurrentIndex(meals.AISLES.index(ing["aisle"]))
        self.table.setCellWidget(r, c + 1, aisle)
        if not self.batch_mode:
            it = QTableWidgetItem()
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if ing.get("batch") else Qt.Unchecked)
            self.table.setItem(r, c + 2, it)
        if ing is not None and not ing["name"]:
            self.table.setCurrentCell(r, 0)
            self.table.editItem(self.table.item(r, 0))

    def remove_row(self):
        r = self.table.currentRow()
        if r >= 0:
            self.table.removeRow(r)

    def ingredients(self):
        out = []
        for r in range(self.table.rowCount()):
            name = (self.table.item(r, 0).text() if self.table.item(r, 0) else "").strip()
            if not name:
                continue
            c = 1
            if self.batch_mode:
                qty = parse_num(self.table.item(r, 1).text() if self.table.item(r, 1) else "")
                c = 2
            else:
                qty = {}
                for p in self.people:
                    v = parse_num(self.table.item(r, c).text() if self.table.item(r, c) else "")
                    if v:
                        qty[p["id"]] = v
                    c += 1
            ing = {"name": name, "qty": qty, "unit": self.table.cellWidget(r, c).currentText(),
                   "aisle": self.table.cellWidget(r, c + 1).currentData()}
            if not self.batch_mode and self.table.item(r, c + 2).checkState() == Qt.Checked:
                ing["batch"] = True
            out.append(ing)
        return out

    def result_meal(self):
        days = [i for i, cb in enumerate(self.day_cbs) if cb.isChecked()]
        slot = next((k for k, b in self.slot_btns.items() if b.isChecked()), "pranzo")
        ingredients = self.ingredients()
        base = dict(self.meal)
        if (base.get("ingredients"), base.get("free")) != (ingredients, self.free.isChecked()):
            base.pop("kcal", None)  # porzioni cambiate: le calorie di prima non valgono più
        if self.day_mode:
            return {"slot": slot, "dish": self.dish.text().strip(), "free": self.free.isChecked(),
                    "ingredients": ingredients, **({"kcal": base["kcal"]} if base.get("kcal") else {})}
        return {**base, "id": self.meal.get("id") or uuid.uuid4().hex[:10], "days": days, "slot": slot,
                "dish": self.dish.text().strip(), "free": self.free.isChecked(), "ingredients": self.ingredients()}

    def accept(self):
        if not self.batch_mode and not self.day_mode and not any(cb.isChecked() for cb in self.day_cbs):
            QMessageBox.information(self, APP_NAME, _("Scegli almeno un giorno."))
            return
        meal = {"ingredients": self.ingredients()} if self.batch_mode else self.result_meal()
        hit = meals.violates_avoid(meal, self.avoid)
        if hit:  # la stessa regola che applicano gli agenti (sidd_api.set_meal)
            QMessageBox.warning(self, APP_NAME, _("Nella lista dei cibi da evitare: {foods}. "
                                                  "Cambia il piatto o la lista (impostazioni → Pasti).",
                                                  foods=", ".join(hit)))
            return
        super().accept()


class MealsPanel(Panel):
    """Calendario dei pasti per data (una settimana alla volta) e lista della spesa di un intervallo di date.
    È solo una vista: i pasti stanno in data.json, nel calendario che nasce dal piano (il modello)."""
    to_note = Signal(str)

    def __init__(self, store, theme):
        super().__init__(_("Pasti"))
        self.store, self.t = store, theme
        store.data["meals"] = meals.normalize(store.data.get("meals"))
        self.sync()
        today = meals.food_day(self.m)
        self.date = max(today, meals.start_day(self.m) or today)  # il giorno che si guarda
        self.custom = None  # intervallo della spesa scelto a mano (da, a); None = la settimana che si vede
        self._clock = (today, None)  # giorno e prossimo pasto disegnati
        self.tabs = TabBar()
        self.tabs.setObjectName("tabs")
        self.tabs.setDocumentMode(True)
        self.tabs.setExpanding(False)
        self.tabs.setDrawBase(False)
        self.tabs.setCursor(Qt.PointingHandCursor)
        self.tabs.addTab(_("Piano"))
        self.tabs.addTab(_("Spesa"))
        self.lay.addWidget(self.tabs)
        # frecce: settimana prima / dopo, e il ritorno a oggi
        self.nav_row = QWidget()
        nr = QHBoxLayout(self.nav_row)
        nr.setContentsMargins(0, 0, 0, 0)
        nr.setSpacing(4)
        self.prev_btn = small_button("‹", _("Settimana precedente"), lambda: self.go_week(-1), "primary")
        self.next_btn = small_button("›", _("Settimana successiva"), lambda: self.go_week(1), "primary")
        for b in (self.prev_btn, self.next_btn):
            b.setProperty("compact", True)
        self.week_label = label("", "dish")
        self.week_label.setAlignment(Qt.AlignCenter)
        self.today_btn = small_button(_("Oggi"), _("Torna a oggi"), lambda: self.go_date(meals.food_day(self.m)),
                                      "quiet")
        nr.addWidget(self.prev_btn)
        nr.addWidget(self.week_label, 1)
        nr.addWidget(self.next_btn)
        nr.addWidget(self.today_btn)
        self.lay.addWidget(self.nav_row)
        # piano: un giorno alla volta
        self.plan_page = QWidget()
        pp = QVBoxLayout(self.plan_page)
        pp.setContentsMargins(0, 0, 0, 0)
        pp.setSpacing(self.lay.spacing())
        row = QHBoxLayout()
        row.setSpacing(4)
        self.day_btns = []
        for i in range(7):
            b = small_button(day_name(i), "", lambda _c=False, d=i: self.set_day(d), "seg")
            b.setCheckable(True)
            b.setAutoExclusive(True)
            b.setStyleSheet("padding:4px 2px;")
            b.setProperty("day", True)
            b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            self.day_btns.append(b)
            row.addWidget(b, 1)
        pp.addLayout(row)
        self.plan = QWidget()  # un riquadro per pasto
        self.plan_lay = QVBoxLayout(self.plan)
        self.plan_lay.setContentsMargins(0, 2, 0, 0)
        self.plan_lay.setSpacing(8)
        self.plan.setContextMenuPolicy(Qt.CustomContextMenu)  # tasto destro sul vuoto: nuovo pasto
        self.plan.customContextMenuRequested.connect(lambda pos: self.plan_menu(None, self.plan.mapToGlobal(pos)))
        pp.addWidget(self.plan)
        self.lay.addWidget(self.plan_page)
        # spesa: di un intervallo di date, per reparto, con la spunta «già in casa»
        self.shop_page = QWidget()
        sp = QVBoxLayout(self.shop_page)
        sp.setContentsMargins(0, 0, 0, 0)
        sp.setSpacing(self.lay.spacing())
        rr = QHBoxLayout()
        rr.setSpacing(6)
        self.from_edit, self.to_edit = QDateEdit(), QDateEdit()
        for e in (self.from_edit, self.to_edit):
            e.setCalendarPopup(True)
            e.setDisplayFormat("ddd d MMM")
            e.dateChanged.connect(self.range_edited)
        rr.addWidget(label(_("Dal"), "status"))
        rr.addWidget(self.from_edit, 1)
        rr.addWidget(label(_("al"), "status"))
        rr.addWidget(self.to_edit, 1)
        sp.addLayout(rr)
        self.shop = QWidget()
        self.shop_lay = QVBoxLayout(self.shop)
        self.shop_lay.setContentsMargins(4, 0, 0, 0)
        self.shop_lay.setSpacing(3)
        sp.addWidget(self.shop)
        self.lay.addWidget(self.shop_page)
        self.add_btn = small_button("+", _("Aggiungi un pasto a questo giorno"), lambda: self.edit_entry(None), "primary")
        self.copy_btn = small_button(_("Copia"), _("Copia la lista negli appunti"), self.copy_list)
        self.note_btn = small_button(_("In una nota"), _("Scrivi la lista in una nota «Spesa»"), self.list_to_note)
        for b in (self.add_btn, self.copy_btn, self.note_btn):
            self.head.addWidget(b)
        for b in (*self.day_btns, self.prev_btn, self.next_btn, self.today_btn):
            b.installEventFilter(self)  # frecce della tastiera: un giorno avanti o indietro
        self.render()
        self.tabs.currentChanged.connect(self.show_tab)
        self.tabs.setCurrentIndex(1 if store.data.get("meals_tab") == "shop" else 0)
        self.show_tab(self.tabs.currentIndex())

    @property
    def m(self):
        return self.store.data["meals"]

    @property
    def week_monday(self):
        return meals.monday(self.date)

    @property
    def model_week(self):
        """La settimana del modello (1 o 2) a cui appartiene il giorno che si guarda."""
        return meals.active_week(self.m, self.date)

    def sync(self):
        """Genera ed estende il calendario dal modello; salva se è cambiato. True se è cambiato."""
        changed = meals.sync_calendar(self.m)
        if changed:
            self.store.save()
        return changed

    def show_tab(self, i):
        shop = i == 1
        self.plan_page.setVisible(not shop)
        self.shop_page.setVisible(shop)
        if not self.collapsed:
            self.add_btn.setVisible(not shop)
            self.copy_btn.setVisible(shop)
            self.note_btn.setVisible(shop)
        self.update_status()
        tab = "shop" if shop else "plan"
        if self.store.data.get("meals_tab", "plan") != tab:
            self.store.data["meals_tab"] = tab
            self.store.save()

    def set_collapsed(self, on, save=True):
        super().set_collapsed(on, save)
        if hasattr(self, "nav_row"):
            self.nav_row.setVisible(not on)
        if not on:  # i pulsanti dipendono dalla scheda aperta
            self.show_tab(self.tabs.currentIndex())

    def go_date(self, day):
        self.date, self.custom = day, None
        self.render()

    def go_week(self, n):
        """Settimana dopo/prima, sullo stesso giorno; dalla domenica si va al lunedì dopo, dal lunedì alla
        domenica prima (il giorno accanto)."""
        edge = self.date.weekday() == (6 if n > 0 else 0)
        self.go_date(self.date + dt.timedelta(days=n if edge else 7 * n))

    def eventFilter(self, obj, event):
        if event.type() == QEvent.KeyPress and event.key() in (Qt.Key_Left, Qt.Key_Right) \
                and obj in (*self.day_btns, self.prev_btn, self.next_btn, self.today_btn):
            self.go_date(self.date + dt.timedelta(days=1 if event.key() == Qt.Key_Right else -1))
            self.day_btns[self.date.weekday()].setFocus(Qt.TabFocusReason)
            return True
        return super().eventFilter(obj, event)

    def set_day(self, d):
        self.date = self.week_monday + dt.timedelta(days=d)
        self.render_plan()
        self.update_status()

    def set_weeks(self, n):
        """Impostazione: quante settimane ha il piano (1, oppure 2 in rotazione)."""
        self.m["weeks"] = 2 if n == 2 else 1
        self.commit()

    def next_key(self):
        n = meals.next_meal(self.m)
        return (n[0], n[1]["slot"]) if n else None

    def tick(self):
        """Ogni tanto: estende il calendario, segue il cambio di giorno, ridisegna se il prossimo pasto cambia."""
        changed = self.sync()
        today = meals.food_day(self.m)
        if today != self._clock[0] and self.date == self._clock[0]:
            self.date = today  # si stava guardando oggi: si segue il giorno
            changed = True
        if changed or (today, self.next_key()) != self._clock:
            self.render()

    def commit(self):
        self.store.data["meals"] = meals.normalize(self.m)
        self.sync()
        self.store.save()
        self.render()

    def render(self):
        self.nav_row.setVisible(not self.collapsed)
        a, b = self.week_monday, self.week_monday + dt.timedelta(days=6)
        text = f"{a.day}–{IT.toString(QDate(b.year, b.month, b.day), 'd MMM')}"
        if self.m["weeks"] == 2:
            text += " · " + _("Settimana {n}", n=meals.active_week(self.m, a))
        self.week_label.setText(text)
        self.render_plan()
        self.render_shop()
        self.update_status()

    def range_dates(self):
        """Da/a della spesa: quello scelto a mano, altrimenti la settimana che si vede."""
        if self.custom:
            return self.custom
        mon = self.week_monday
        return max(mon, meals.start_day(self.m) or mon), mon + dt.timedelta(days=6)

    def range_edited(self):
        if getattr(self, "_filling", False):
            return
        a, b = self.from_edit.date().toPython(), self.to_edit.date().toPython()
        self.custom = (a, max(a, b))
        self.render_shop()
        self.update_status()

    def update_status(self):
        parts = []
        if self.tabs.currentIndex() == 1:
            n = sum(1 for it in self.items if not it["home"])
            if n:
                parts.append(_("{n} da comprare", n=n))
        else:
            d = self.date
            name = _("Oggi") if d == meals.food_day(self.m) else day_name(d.weekday(), short=False).capitalize()
            parts.append(f"{name} {IT.toString(QDate(d.year, d.month, d.day), 'd MMM')}")
            total = meals.day_calories(meals.day_meals(self.m, d))
            if total:  # solo le calorie segnate
                parts.append("/".join(f"{total[p['id']]:.0f}" for p in self.m["people"] if p["id"] in total) + " kcal")
        self.set_status(" · ".join(parts))

    def meal_tip(self, meal):
        """Porzioni per persona e preparazioni usate."""
        ings = meal["ingredients"]
        names = " / ".join(p["name"] for p in self.m["people"])
        tip = [meal["dish"], _("Porzioni: {names}", names=names) if len(self.m["people"]) > 1 and ings else ""]
        for p in self.m["people"]:
            parts = [f"{i['name']} {num_text(i['qty'].get(p['id'], 0)) or 0} {i['unit']}"
                     for i in ings if i["qty"].get(p["id"])]
            if parts:
                tip.append(f"{p['name']}: " + ", ".join(parts))
        if any(i.get("batch") for i in ings):
            tip.append(_("Dalle preparazioni del weekend: {items}",
                         items=", ".join(i["name"] for i in ings if i.get("batch"))))
        if meal.get("manual"):
            tip.append(_("Cambiato a mano per questo giorno"))
        tip.append(_("Doppio clic per modificare"))
        return "\n".join(t for t in tip if t)

    def day_entries(self):
        return self.m["calendar"].get(self.date.isoformat(), [])

    def render_plan(self):
        today = meals.food_day(self.m)
        upcoming = meals.next_meal(self.m)
        self._clock = (today, self.next_key())
        for i, b in enumerate(self.day_btns):
            d = self.week_monday + dt.timedelta(days=i)
            b.setChecked(d == self.date)
            b.setText(f"{day_name(i)}\n{d.day}")
            b.setToolTip(IT.toString(QDate(d.year, d.month, d.day), "dddd d MMMM").capitalize())
            b.setProperty("today", d == today)
            b.style().unpolish(b)
            b.style().polish(b)
        while self.plan_lay.count():
            w = self.plan_lay.takeAt(0).widget()
            if w is not None:
                w.hide()  # sparisce subito, non quando Qt la cancella
                w.deleteLater()
        entries = self.day_entries()
        for e in entries:
            if e.get("removed"):
                if self.date >= today:  # nei giorni passati un pasto vuoto non occupa spazio
                    self.plan_lay.addWidget(self.removed_row(e))
                continue
            card = MealCard({**e, "id": e["slot"]}, self.m["people"], self.edit_entry, self.plan_menu,
                            upcoming=bool(upcoming) and upcoming[0] == self.date and upcoming[1]["slot"] == e["slot"],
                            edited=e["manual"])
            card.setToolTip(self.meal_tip(e))
            self.plan_lay.addWidget(card)
        total_row = self.total_row()
        if total_row is not None:
            self.plan_lay.addWidget(total_row)
        start = meals.parse_start(self.m.get("start_date"))
        if start and self.date.isoformat() <= start["date"]:
            first = QDate.fromString(start["date"], "yyyy-MM-dd")
            if self.date.isoformat() < start["date"]:
                text = _("La dieta comincia {day}: {meal}.", day=IT.toString(first, "dddd d MMMM"),
                         meal=_(SLOT_NAMES[start["slot"]]).lower())
                self.plan_lay.addWidget(label(text, "msg", wrap=True))
            elif meals.SLOTS.index(start["slot"]) > 0:
                self.plan_lay.addWidget(label(_("La dieta comincia da: {meal}.", meal=_(SLOT_NAMES[start["slot"]]).lower()),
                                              "msg", wrap=True))
        elif not entries:
            msg = _("Niente in programma per questo giorno.") if self.m["plan"] else \
                _("Nessun piano. Premi + per aggiungere un pasto.")
            self.plan_lay.addWidget(label(msg, "msg", wrap=True))

    def total_row(self):
        """Le calorie segnate della giornata (per persona), o None se non ce ne sono."""
        entries = meals.day_meals(self.m, self.date)
        total = meals.day_calories(entries)
        if not total:
            return None
        people = [p for p in self.m["people"] if p["id"] in total]
        values = " / ".join(f"{total[p['id']]:.0f}" if len(self.m["people"]) == 1 else
                            f"{p['name']} {total[p['id']]:.0f}" for p in people)
        text = _("Totale giornata: {total} kcal", total=values)
        missing = sum(1 for e in entries if not e.get("kcal"))
        if missing:
            text += " · " + _("parziale: {n} senza calorie", n=missing)
        box = QFrame()
        box.setObjectName("mealcard")
        bl = QHBoxLayout(box)
        bl.setContentsMargins(12, 9, 12, 9)
        line = label(text, "dish", wrap=True)
        line.setAlignment(Qt.AlignCenter)
        bl.addWidget(line)
        return box

    def removed_row(self, e):
        """Un pasto tolto a mano da questo giorno: si può riportare al modello."""
        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(4, 0, 0, 0)
        rl.addWidget(label(f"{meals.SLOT_ICONS[e['slot']]}  {_(SLOT_NAMES[e['slot']])} · {_('tolto per questo giorno')}",
                           "status"), 1)
        rl.addWidget(small_button(_("Ripristina"), _("Riporta questo pasto a quello del piano"),
                                  lambda _c=False, s=e["slot"]: self.revert_entry(s), "quiet"))
        return row

    def render_shop(self):
        """Una casella per voce, sotto il nome del reparto; spuntata = già in casa."""
        a, b = self.range_dates()
        self._filling = True
        self.from_edit.setDate(QDate(a.year, a.month, a.day))
        self.to_edit.setDate(QDate(b.year, b.month, b.day))
        self._filling = False
        self.items = meals.shopping_range(self.m, a, b)
        while self.shop_lay.count():
            w = self.shop_lay.takeAt(0).widget()
            if w is not None:
                w.hide()
                w.deleteLater()
        if not self.items:
            self.shop_lay.addWidget(label(_("La spesa si calcola dal piano: aggiungi qualche pasto."), "msg", wrap=True))
        aisle = None
        for x in self.items:
            if x["aisle"] != aisle:
                aisle = x["aisle"]
                h = label(f"{meals.AISLE_ICONS[aisle]}  {_(AISLE_NAMES[aisle]).upper()}", "status")
                h.setStyleSheet("font-weight:600; letter-spacing:0.5px; padding-top:8px;")
                self.shop_lay.addWidget(h)
            cb = QCheckBox(f"{meals.food_icon(x['name'], x['aisle'])}  {meals.item_text(x, _('conf. da'))}")
            cb.setChecked(x["home"])
            cb.setToolTip(_("Spunta quello che hai già in casa: esce dalla lista"))
            if x["home"]:
                cb.setStyleSheet(f"color:{self.t['muted']}; text-decoration:line-through;")
            cb.toggled.connect(lambda on, k=x["key"]: self.home_toggled(k, on))
            self.shop_lay.addWidget(cb)

    def home_toggled(self, k, on):
        home = set(self.m["home"])
        home.add(k) if on else home.discard(k)
        self.m["home"] = sorted(home)
        QTimer.singleShot(0, self.commit)

    def shopping_text(self):
        return meals.shopping_text(self.items, {k: _(v) for k, v in AISLE_NAMES.items()}, _("conf. da"))

    def copy_list(self):
        text = self.shopping_text()
        if text:
            QGuiApplication.clipboard().setText(text)
            self.set_status(_("Copiata negli appunti"))
            QTimer.singleShot(2500, self.update_status)

    def list_to_note(self):
        text = self.shopping_text()
        if text:
            self.to_note.emit(text)

    # ---- modifiche a un giorno (calendario) e al modello (piano)
    def _entry(self, slot):
        return next((e for e in self.day_entries() if e["slot"] == slot and not e.get("removed")), None)

    def put_entry(self, entry):
        """Mette (o toglie, con "removed") il pasto di questo giorno: vale solo per la data."""
        key = self.date.isoformat()
        rest = [e for e in self.m["calendar"].get(key, []) if e["slot"] != entry["slot"]]
        new = {**entry, "src": "", "manual": True}
        self.m["calendar"][key] = sorted(rest + [new], key=lambda e: meals.SLOTS.index(e["slot"]))
        self.commit()

    def revert_entry(self, slot):
        if meals.revert_day_meal(self.m, self.date, slot):
            self.commit()

    def edit_entry(self, slot):
        """Doppio clic: cambia quel pasto solo per questo giorno (slot None: un pasto nuovo, solo per questo giorno)."""
        e = self._entry(slot) if slot else None
        base = e or {"slot": "pranzo", "dish": "", "free": False, "ingredients": []}
        dlg = MealDialog(self, self.m["people"], base, avoid=self.m.get("avoid", []), day_mode=True, fixed_slot=bool(e))
        if dlg.exec() == QDialog.Accepted:
            r = dlg.result_meal()
            self.put_entry({"slot": r["slot"], "dish": r["dish"], "free": r["free"], "ingredients": r["ingredients"],
                            **({"kcal": r["kcal"], "kcal_own": True} if r.get("kcal") else {})})

    def _model_meal(self, slot):
        e = self._entry(slot)
        return next((x for x in self.m["plan"] if e and x["id"] == e["src"]), None)

    def edit_meal(self, mid):
        """Cambia un pasto del modello: vale per tutti i giorni da oggi in poi che non hai cambiato a mano."""
        meal = next((x for x in self.m["plan"] if x["id"] == mid), None) if mid else None
        new = None if meal else {"week": self.model_week, "days": [self.date.weekday()], "slot": "pranzo", "dish": "",
                                 "free": False, "ingredients": []}
        dlg = MealDialog(self, self.m["people"], meal or new, avoid=self.m.get("avoid", []))
        if dlg.exec() != QDialog.Accepted:
            return
        res = dlg.result_meal()
        if meal:
            self.m["plan"][self.m["plan"].index(meal)] = res
        else:
            self.m["plan"].append(res)
        self.commit()

    def edit_batch(self):
        """Le preparazioni del weekend sono di una settimana del modello: si cambiano quelle della settimana che si vede."""
        week = self.model_week
        dlg = MealDialog(self, self.m["people"], batch=meals.week_batch(self.m, week), avoid=self.m.get("avoid", []))
        if dlg.exec() == QDialog.Accepted:
            self.m["batch"] = [i for i in self.m["batch"] if i["week"] != week] + \
                              [{**i, "week": week} for i in dlg.ingredients()]
            self.commit()

    def plan_menu(self, slot, gpos):
        e = self._entry(slot) if slot else None
        model = self._model_meal(slot) if e else None
        m = QMenu(self)
        edit = m.addAction(_("Modifica solo questo giorno…")) if e else None
        edit_model = m.addAction(_("Modifica nel modello…")) if model else None
        add = m.addAction(_("Nuovo pasto in questo giorno…"))
        add_model = m.addAction(_("Nuovo pasto nel modello…"))
        back = m.addAction(_("Riporta al modello")) if e and e["manual"] else None
        del_model = m.addAction(_("Elimina dal modello")) if model else None
        rm = None
        if e:
            m.addSeparator()
            rm = m.addAction(_("Togli da questo giorno"))
        act = m.exec(gpos)
        if act is None:
            return
        if act == edit:
            self.edit_entry(slot)
        elif act == edit_model:
            self.edit_meal(model["id"])
        elif act == add:
            self.edit_entry(None)
        elif act == add_model:
            self.edit_meal(None)
        elif back is not None and act == back:
            self.revert_entry(slot)
        elif act == rm:
            self.put_entry({"slot": slot, "dish": "", "free": False, "ingredients": [], "removed": True})
        elif del_model is not None and act == del_model:
            if QMessageBox.question(self, APP_NAME, _("Eliminare «{dish}»?", dish=model["dish"] or "—")) == QMessageBox.Yes:
                self.m["plan"].remove(model)
                self.commit()

    def set_people(self, names):
        """Nuove persone (in ordine): chi resta nella stessa posizione tiene le sue porzioni."""
        old = self.m["people"]
        people = []
        for i, n in enumerate(names):
            pid = old[i]["id"] if i < len(old) else uuid.uuid4().hex[:6]
            people.append({"id": pid, "name": n})
        self.m["people"] = people or meals.empty()["people"]
        self.commit()


# ---------------------------------------------------------------- carosello (foto e video)
def shell_thumbnail(path, size=640):
    """Miniatura di Windows del file (la stessa di Esplora risorse: per i video un fotogramma) come QImage;
    None se Windows non ne ha una. Si può chiamare da un thread in background."""
    if SYSTEM != "Windows":
        return None
    import ctypes
    from ctypes import wintypes
    ctypes.windll.ole32.CoInitializeEx(None, 0x2)  # apartment-threaded; ripeterlo nello stesso thread non nuoce

    class GUID(ctypes.Structure):
        _fields_ = [("data", ctypes.c_ubyte * 16)]

    class SIZE(ctypes.Structure):
        _fields_ = [("cx", ctypes.c_long), ("cy", ctypes.c_long)]

    iid = GUID()
    iid.data[:] = uuid.UUID("bcc18b79-ba16-442f-80c4-8a59c30c463b").bytes_le  # IShellItemImageFactory
    factory = ctypes.c_void_p()
    create = ctypes.windll.shell32.SHCreateItemFromParsingName
    create.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p)]
    create.restype = ctypes.c_long
    if create(os.path.abspath(path), None, ctypes.byref(iid), ctypes.byref(factory)) != 0 or not factory:
        return None
    vtbl = ctypes.cast(factory, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])
    get_image = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, SIZE, ctypes.c_int,
                                   ctypes.POINTER(wintypes.HBITMAP))(vtbl[3])
    hbm = wintypes.HBITMAP()
    try:
        # 0x8 = SIIGBF_THUMBNAILONLY: niente icona generica se la miniatura non c'è
        hr = get_image(factory, SIZE(size, size), 0x8, ctypes.byref(hbm))
    finally:
        release(factory)
    if hr != 0 or not hbm:
        return None
    try:
        img = QImage.fromHBITMAP(hbm.value)
    finally:
        ctypes.windll.gdi32.DeleteObject(hbm)
    if img.isNull():
        return None
    # alcune miniature arrivano con l'alfa a zero: le tratto come opache
    if img.hasAlphaChannel() and img.pixelColor(img.width() // 2, img.height() // 2).alpha() == 0:
        img = img.convertToFormat(QImage.Format_RGB32)
    return img


WIKI_UA = {"User-Agent": f"{APP_NAME}/{APP_VERSION} (https://github.com/{PROJECT_REPO})"}
_poster_lock = threading.Lock()


def _wiki_pages(lang, params):
    r = requests.get(f"https://{lang}.wikipedia.org/w/api.php",
                     params={"action": "query", "format": "json", "formatversion": 2, **params},
                     headers=WIKI_UA, timeout=20)
    r.raise_for_status()
    pages = r.json().get("query", {}).get("pages", [])
    return sorted(pages, key=lambda p: p.get("index", 0))


def find_poster_url(name, year):
    """Indirizzo della locandina ufficiale su Wikipedia (l'immagine principale della pagina inglese del film).
    Prova il titolo intero e le sue parti; per i titoli solo italiani passa dalla pagina italiana a quella
    inglese. Conta solo una pagina descritta come film di quell'anno."""
    search = {"generator": "search", "gsrlimit": 5, "prop": "description|pageimages", "piprop": "original"}
    for q in media.poster_queries(name, year):
        for p in _wiki_pages("en", {**search, "gsrsearch": q}):
            if media.is_film_page(p.get("description"), year) and p.get("original"):
                return p["original"]["source"]
    # titolo italiano: pagina italiana → collegamento alla pagina inglese
    for q in media.poster_queries(name, year)[:1]:
        for p in _wiki_pages("it", {"generator": "search", "gsrlimit": 3, "gsrsearch": q, "prop": "langlinks",
                                    "lllang": "en"}):
            for ll in p.get("langlinks", []):
                for e in _wiki_pages("en", {"titles": ll["title"], "prop": "description|pageimages",
                                            "piprop": "original", "redirects": 1}):
                    if media.is_film_page(e.get("description"), year) and e.get("original"):
                        return e["original"]["source"]
    return None


def poster_for(cache_dir, name, year):
    """Locandina del film dalla cache (cartella dati/posters) o, la prima volta, da Wikipedia: ridotta a 900 px
    di altezza e salvata in JPEG. Restituisce il percorso, o "" se non c'è. Ricorda anche i film non trovati."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    index_path = cache_dir / "index.json"
    key = f"{name} ({year})" if year else name
    with _poster_lock:
        try:
            index = json.loads(index_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            index = {}
    if key in index:
        f = index[key]
        return str(cache_dir / f) if f and (cache_dir / f).exists() else ""
    url = find_poster_url(name, year)
    fname = ""
    if url:
        r = requests.get(url, headers=WIKI_UA, timeout=30)
        r.raise_for_status()
        img = QImage.fromData(r.content)
        if not img.isNull():
            if img.height() > 900:
                img = img.scaledToHeight(900, Qt.SmoothTransformation)
            fname = hashlib.sha1(key.encode("utf-8")).hexdigest()[:16] + ".jpg"
            img.convertToFormat(QImage.Format_RGB32).save(str(cache_dir / fname), "JPG", 88)
    with _poster_lock:
        try:
            index = json.loads(index_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            index = {}
        index[key] = fname
        index_path.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    return str(cache_dir / fname) if fname else ""


def read_image(path, max_side=1600):
    """Foto ruotata secondo i dati EXIF e ridotta per lo schermo (in background)."""
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    s = reader.size()
    if s.isValid() and max(s.width(), s.height()) > max_side:
        reader.setScaledSize(s.scaled(max_side, max_side, Qt.KeepAspectRatio))
    img = reader.read()
    return None if img.isNull() else img


NOTE_STYLES = {  # aspetto delle note del carosello: sfondo, testo, bordo
    "glass": ("rgba(140,140,150,0.16)", None, "rgba(140,140,150,0.35)"),  # si vede su ogni tema
    "dark": ("#2C2C2E", "#F5F5F7", "#3A3A3C"),
    "light": ("#FFFFFF", "#1C1C1E", "#E3E3E8"),
    "paper": (NOTE_COLORS["giallo"], NOTE_INK, "rgba(0,0,0,0.08)"),
}


class MediaView(QWidget):
    """Tre schede affiancate: il file attuale al centro (immagine intera su una versione sfumata di sé stessa,
    titolo in basso), il precedente a sinistra e il successivo a destra, più piccoli e scuriti.
    Clic al centro = apri il file; clic su un lato = vai a quello."""
    clicked = Signal(int)  # -1 precedente, 0 attuale, 1 successivo

    def __init__(self):
        super().__init__()
        self.slots = [None, None, None]  # {"rel", "caption", "video", "img"} o None
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_slots(self, slots):
        self.slots = slots
        self.update()

    def set_image(self, rel, img):
        for s in self.slots:
            if s and s["rel"] == rel:
                s["img"] = img
        self.update()

    def rects(self):
        """Riquadri di precedente, attuale e successivo."""
        r = QRectF(self.rect())
        if not (self.slots[0] or self.slots[2]):
            return [None, r, None]
        gap = 10
        cw = r.width() * 0.56
        sw = (r.width() - cw) / 2 - gap
        sh = r.height() * 0.82
        top = (r.height() - sh) / 2
        center = QRectF(sw + gap, 0, cw, r.height())
        return [QRectF(0, top, sw, sh) if self.slots[0] else None, center,
                QRectF(center.right() + gap, top, sw, sh) if self.slots[2] else None]

    @staticmethod
    def fit(img, r, cover):
        iw, ih = img.width(), img.height()
        k = (max if cover else min)(r.width() / iw, r.height() / ih)
        return QRectF(r.x() + (r.width() - iw * k) / 2, r.y() + (r.height() - ih * k) / 2, iw * k, ih * k)

    def placeholder(self, p, r, s, big):
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, QColor("#2A2A35"))
        g.setColorAt(1, QColor("#121216"))
        p.fillRect(r, g)
        f = QFont(self.font())
        f.setPixelSize(54 if big else 30)
        p.setFont(f)
        p.setPen(QColor(255, 255, 255, 90))
        p.drawText(r.adjusted(0, 0, 0, -r.height() * 0.2), Qt.AlignCenter, "▶" if s["video"] else "◻")
        f.setPixelSize(20 if big else 12)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#E5E5EA"))
        p.drawText(r.adjusted(12, r.height() * 0.45, -12, -12), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap,
                   s["caption"])

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        for i in (0, 2, 1):  # i lati prima, il centro sopra
            r, s = self.rects()[i], self.slots[i]
            if r is None or s is None:
                continue
            p.save()
            p.setClipPath(squircle_path(r, 22 if i == 1 else 16))
            p.fillRect(r, QColor("#111113"))
            img = s.get("img")
            if i != 1:  # lato: immagine a tutto riquadro, scurita
                if img is not None:
                    p.drawImage(self.fit(img, r, True), img)
                else:
                    self.placeholder(p, r, s, False)
                p.fillRect(r, QColor(0, 0, 0, 120))
                p.restore()
                continue
            if img is not None:
                p.setOpacity(0.35)  # sfondo: la stessa immagine a tutto riquadro, scurita
                p.drawImage(self.fit(img, r, True), img)
                p.setOpacity(1.0)
                p.drawImage(self.fit(img, r, False), img)
                band = QRectF(r.x(), r.bottom() - 58, r.width(), 58)
                g = QLinearGradient(band.topLeft(), band.bottomLeft())
                g.setColorAt(0, QColor(0, 0, 0, 0))
                g.setColorAt(1, QColor(0, 0, 0, 190))
                p.fillRect(band, g)
                f = QFont(self.font())
                f.setBold(True)
                p.setFont(f)
                p.setPen(QColor("#FFFFFF"))
                text = ("▶  " if s["video"] else "") + s["caption"]
                p.drawText(band.adjusted(16, 0, -16, -12), Qt.AlignLeft | Qt.AlignBottom,
                           p.fontMetrics().elidedText(text, Qt.ElideRight, int(band.width() - 32)))
            else:
                self.placeholder(p, r, s, True)
            p.restore()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            for i, r in enumerate(self.rects()):
                if r is not None and self.slots[i] and r.contains(e.position()):
                    self.clicked.emit(i - 1)
                    return

    def wheelEvent(self, e):
        e.ignore()


def carousel_data(store):
    """data["carousel"] in forma: impostazioni comuni (intervallo, aspetto delle note, Wikipedia) e l'elenco dei
    pannelli, ognuno con la sua cartella, le sue note e il file mostrato. C'è sempre almeno un pannello."""
    c = store.data.get("carousel")
    c = c if isinstance(c, dict) else {}
    for k, v in (("interval", 10), ("note_style", "paper"), ("wiki", False)):
        c.setdefault(k, v)
    panels = [p for p in c.get("panels", []) if isinstance(p, dict) and p.get("id")]
    if "folder" in c or "notes" in c:  # vecchio formato, un solo carosello
        panels.insert(0, {"id": "main", "folder": c.pop("folder", ""), "notes": c.pop("notes", {}),
                          "current": c.pop("current", "")})
    if not panels:
        panels = [{"id": "main"}]
    for p in panels:
        p.setdefault("name", "")
        p.setdefault("folder", "")
        p.setdefault("current", "")
        if not isinstance(p.get("notes"), dict):
            p["notes"] = {}
    c["panels"] = panels
    store.data["carousel"] = c
    return c


def carousel_title(p):
    folder = os.path.basename(os.path.normpath(p["folder"])) if p.get("folder") else ""
    return p.get("name") or (folder[:1].upper() + folder[1:]) or _("Carosello")


class CarouselPanel(Panel):
    """Foto e video di una cartella, uno alla volta; ogni file può avere una sua nota, visibile di lato
    con la dashboard allargata o staccata. Se ne possono avere più di uno, ognuno sulla sua cartella."""

    def __init__(self, store, pid):
        mine = next((p for p in store.data["carousel"]["panels"] if p["id"] == pid), {})
        super().__init__(carousel_title(mine))
        self.store, self.pid = store, pid
        self.items, self.idx, self.expanded = [], 0, False
        self.cache, self.loading = {}, set()  # immagini già pronte e in caricamento, per percorso
        self.prev_btn = small_button("", _("Precedente"), lambda: self.step(-1), "quiet")
        self.play_btn = small_button("", _("Pausa"), self.toggle_play, "quiet")
        self.next_btn = small_button("", _("Successiva"), lambda: self.step(1), "quiet")
        self.rand_btn = small_button("🎲", _("Un file a caso della cartella"), self.random_item, "quiet")
        for kind, b in (("left", self.prev_btn), ("pause", self.play_btn), ("right", self.next_btn)):
            b.setIcon(vec_icon(kind, T["ink"], size=16))
            b.setIconSize(QSize(16, 16))
        for b in (self.rand_btn, self.prev_btn, self.play_btn, self.next_btn):
            b.setFixedSize(32, 28)
            b.setProperty("compact", True)  # senza margini interni: vedi lo stylesheet
            self.head.addWidget(b, 0, Qt.AlignTop)
        self.empty = label("", "msg", wrap=True)
        self.lay.addWidget(self.empty)
        self.row = QWidget()
        row = QHBoxLayout(self.row)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        self.view = MediaView()
        self.view.clicked.connect(self.clicked)
        row.addWidget(self.view, 3)
        self.note_frame = QFrame()
        self.note_frame.setObjectName("photonote")
        nl = QVBoxLayout(self.note_frame)
        nl.setContentsMargins(16, 12, 14, 12)
        nl.setSpacing(6)
        self.note_title = QLabel()
        self.note_title.setWordWrap(True)
        nl.addWidget(self.note_title)
        self.note = QPlainTextEdit()
        self.note.setFrameShape(QFrame.NoFrame)
        self.note.setPlaceholderText(_("Una nota per questo file…"))
        self.note.textChanged.connect(self.note_changed)
        nl.addWidget(self.note, 1)
        row.addWidget(self.note_frame, 2)
        self.lay.addWidget(self.row)
        self.timer = QTimer(self)
        self.timer.timeout.connect(lambda: self.step(1))
        self.playing = True
        self.apply_note_style()
        self.set_expanded(False)
        self.load()

    @property
    def c(self):  # impostazioni comuni a tutti i caroselli
        return self.store.data["carousel"]

    @property
    def p(self):  # questo carosello: cartella, note, file mostrato
        for p in self.store.data["carousel"]["panels"]:
            if p["id"] == self.pid:
                return p
        return {"id": self.pid, "name": "", "folder": "", "notes": {}, "current": ""}

    def folder(self):
        f = self.p.get("folder") or ""
        return f if f and os.path.isdir(f) else ""

    def load(self):
        """Rilegge la cartella (in background)."""
        self.items = []
        self.cache.clear()
        if not self.folder():
            self.empty.setText(_("Scegli una cartella di foto o video: ⚙ → Carosello."))
            self.show_state()
            return
        self.empty.setText(_("Cerco foto e video…"))
        self.show_state()
        run_bg(media.scan, (self.folder(),), self.loaded,
               lambda m: (self.set_error(_("Non riesco a leggere la cartella"), m), self.show_state()))

    def loaded(self, items):
        self.items = items
        rels = [i["rel"] for i in items]
        self.idx = rels.index(self.p["current"]) if self.p.get("current") in rels else 0
        if not items:
            self.empty.setText(_("Nessuna foto o video in questa cartella."))
        self.show_state()
        self.show_item()

    def show_state(self):
        has = bool(self.items)
        self.empty.setVisible(not has)
        self.row.setVisible(has)
        for b in (self.rand_btn, self.prev_btn, self.play_btn, self.next_btn):
            b.setVisible(has and not self.collapsed)
        self.restart_timer()

    def set_collapsed(self, on, save=True):
        super().set_collapsed(on, save)
        if not on:
            self.show_state()

    def set_expanded(self, on):
        """Allargata o staccata: la nota compare di fianco e l'immagine si fa più grande."""
        self.expanded = on
        self.note_frame.setVisible(on)
        self.view.setFixedHeight(440 if on else 300)

    def apply_note_style(self):
        bg, ink, border = NOTE_STYLES.get(self.c.get("note_style"), NOTE_STYLES["paper"])
        ink = ink or T["ink"]
        self.note_frame.setStyleSheet(
            f"QFrame#photonote {{ background:{bg}; border:1px solid {border}; border-radius:18px; }}"
            f"QPlainTextEdit {{ background:transparent; color:{ink}; border:none; font-size:14px; }}"
            f"QLabel {{ background:transparent; color:{ink}; font-weight:600; font-size:13px; }}")

    def current(self):
        return self.items[self.idx] if self.items else None

    def show_item(self):
        it = self.current()
        if not it:
            return
        rel = it["rel"]
        if self.p.get("current") != rel:
            self.p["current"] = rel
            self.store.save()
        cap = media.title(rel)
        n = len(self.items)
        slots = []
        for d in (-1, 0, 1):
            if (d == -1 and n < 3) or (d == 1 and n < 2):
                slots.append(None)  # con due file il precedente e il successivo coincidono: solo a destra
                continue
            o = self.items[(self.idx + d) % n]
            slots.append({"rel": o["rel"], "caption": media.title(o["rel"]), "video": o["kind"] == "video",
                          "img": self.cache.get(o["rel"])})
        self.view.set_slots(slots)
        self.set_status(f"{self.idx + 1} / {n}")
        self.note_title.setText(cap)
        self.note.blockSignals(True)
        self.note.setPlainText(self.p["notes"].get(rel, ""))
        self.note.blockSignals(False)
        for d in (0, 1, -1, 2):  # attuale, vicini e quello dopo ancora, così il passaggio è immediato
            o = self.items[(self.idx + d) % n]
            if o["rel"] in self.cache or o["rel"] in self.loading:
                continue
            self.loading.add(o["rel"])
            run_bg(self.image_for, (o,), lambda img, r=o["rel"]: self.got_image(r, img),
                   lambda m, r=o["rel"]: (self.loading.discard(r), log_error(_("Carosello"), f"{r}: {m}")))
        self.restart_timer()

    def image_for(self, it, only_cache=False):
        """Immagine da mostrare (in background): la foto; per i video la locandina ufficiale da Wikipedia (se
        attiva), altrimenti la copertina nella cartella, altrimenti la miniatura di Windows."""
        path = os.path.join(self.folder(), it["rel"])
        if it["kind"] == "image":
            return read_image(path)
        if self.c.get("wiki"):
            name, year = media.title_parts(it["rel"])
            try:
                p = poster_for(self.store.dir / "posters", name, year)
            except requests.RequestException:
                p = ""  # senza rete: si va avanti con quello che c'è
            if only_cache:
                return None
            if p:
                return read_image(p)
        if it.get("poster"):
            img = read_image(it["poster"])
            if img is not None:
                return img
        return shell_thumbnail(path)

    CACHE_SIZE = 16

    def got_image(self, rel, img):
        self.loading.discard(rel)
        self.cache[rel] = img  # anche None: già provato, niente immagine
        while len(self.cache) > self.CACHE_SIZE:
            self.cache.pop(next(iter(self.cache)))
        self.view.set_image(rel, img)

    def reset_images(self):
        """Locandine cambiate (Wikipedia accesa o spenta, ricerca da rifare): si ricaricano."""
        self.cache.clear()
        self.show_item()

    def clicked(self, d):
        if d:
            self.step(d)
        else:
            self.open_current()

    def step(self, d):
        if self.items:
            self.idx = (self.idx + d) % len(self.items)
            self.show_item()

    def random_item(self):
        if len(self.items) > 1:
            self.idx = random.choice([i for i in range(len(self.items)) if i != self.idx])
            self.show_item()

    def toggle_play(self):
        self.playing = not self.playing
        self.play_btn.setIcon(vec_icon("pause" if self.playing else "play", T["ink"], size=16))
        self.play_btn.setToolTip(_("Pausa") if self.playing else _("Riproduci"))
        self.restart_timer()

    def showEvent(self, e):
        super().showEvent(e)
        self.restart_timer()

    def hideEvent(self, e):
        super().hideEvent(e)
        self.timer.stop()  # pannello nascosto o finestra ridotta: niente giri a vuoto

    def restart_timer(self):
        sec = int(self.c.get("interval") or 0)
        self.timer.stop()
        self.play_btn.setEnabled(sec > 0)
        if self.playing and sec > 0 and len(self.items) > 1 and self.isVisible() and not self.collapsed:
            self.timer.start(sec * 1000)

    def note_changed(self):
        it = self.current()
        if not it:
            return
        text = self.note.toPlainText()
        if text.strip():
            self.p["notes"][it["rel"]] = text
        else:
            self.p["notes"].pop(it["rel"], None)
        self.store.save()
        self.restart_timer()  # mentre scrivi non cambia foto

    def open_current(self):
        it = self.current()
        if it:
            open_url(QUrl.fromLocalFile(os.path.join(self.folder(), it["rel"])).toString())


# ---------------------------------------------------------------- note
class Note(Squircle):
    def __init__(self, data, on_change, on_delete):
        super().__init__(radius=24)
        self.data = data
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 12, 10)
        self.edit = QPlainTextEdit(data.get("text", ""))
        self.edit.setPlaceholderText(_("Scrivi qui…"))
        self.edit.setFrameShape(QFrame.NoFrame)
        self.edit.textChanged.connect(lambda: (data.__setitem__("text", self.edit.toPlainText()), on_change()))
        lay.addWidget(self.edit, 1)
        bar = QHBoxLayout()
        bar.setSpacing(6)
        for name, col in NOTE_COLORS.items():
            b = QToolButton()
            b.setFixedSize(16, 16)
            b.setToolTip(_(name))
            b.setStyleSheet(f"QToolButton{{background:{col};border:1.5px solid rgba(0,0,0,.3);border-radius:8px;}}")
            b.clicked.connect(lambda _c=False, n=name: (data.__setitem__("color", n), self.paint(), on_change()))
            bar.addWidget(b)
        bar.addStretch(1)
        d = QToolButton()
        d.setText(_("Elimina"))
        d.setStyleSheet(f"QToolButton{{background:transparent;border:none;color:rgba(0,0,0,.55);padding:2px 4px;}}"
                        f"QToolButton:hover{{color:{NOTE_INK};}}")
        d.clicked.connect(lambda: on_delete(self.data))
        bar.addWidget(d)
        lay.addLayout(bar)
        self.paint()

    def paint(self):
        self.fill = NOTE_COLORS.get(self.data.get("color"), NOTE_COLORS["giallo"])
        self.setStyleSheet(f"QPlainTextEdit{{background:transparent;color:{NOTE_INK};border:none;font-size:14px;}}")
        self.update()


class NotesPanel(Panel):
    def __init__(self, store):
        super().__init__(_("Note"))
        self.store = store
        self.head.addWidget(small_button(_("+ Nota"), _("Nuova nota"), self.add, "primary"))
        self.empty = label(_("La bacheca è vuota. Premi «+ Nota» per attaccarne una."), "msg", wrap=True)
        self.lay.addWidget(self.empty)
        self.grid = ResponsiveGrid(170, spacing=12, item_h=170)
        self.lay.addWidget(self.grid)
        self.lay.addStretch(1)  # se la card si allunga (due colonne), le note restano in alto
        self.render()

    def render(self):
        notes = self.store.data["notes"]
        self.empty.setVisible(not notes)
        self.grid.setVisible(bool(notes))
        self.grid.set_items([Note(n, self.store.save, self.delete) for n in notes])

    def add(self):
        # colore casuale, diverso da quello dell'ultima nota creata
        notes = self.store.data["notes"]
        last = notes[0].get("color") if notes else None
        colors = [c for c in NOTE_COLORS if c != last] or list(NOTE_COLORS)
        n = {"id": uuid.uuid4().hex[:10], "text": "", "color": random.choice(colors)}
        self.store.data["notes"].insert(0, n)
        self.store.save()
        self.render()
        if self.grid.items:
            self.grid.items[0].edit.setFocus()

    def delete(self, data):
        if data.get("text", "").strip():
            if QMessageBox.question(self, APP_NAME, _("Eliminare questa nota?")) != QMessageBox.Yes:
                return
        self.store.data["notes"] = [n for n in self.store.data["notes"] if n is not data]
        self.store.save()
        self.render()


# ---------------------------------------------------------------- avvio automatico
def launch_command():
    if getattr(sys, "frozen", False):
        exe = sys.executable
        if SYSTEM == "Darwin" and ".app/Contents/MacOS" in exe:
            return ["open", exe.split(".app/")[0] + ".app"]
        return [exe]
    return [sys.executable, os.path.abspath(__file__)]


def autostart_path():
    home = Path.home()
    if SYSTEM == "Windows":
        return Path(os.environ.get("APPDATA", home)) / r"Microsoft\Windows\Start Menu\Programs\Startup\SiDD.lnk"
    if SYSTEM == "Darwin":
        return home / "Library/LaunchAgents/local.sidd.app.plist"
    return home / ".config/autostart/sidd.desktop"


def set_autostart(on):
    p = autostart_path()
    p.with_name(OLD_APP_NAME + p.suffix).unlink(missing_ok=True)  # collegamento col vecchio nome
    if not on:
        p.unlink(missing_ok=True)
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    cmd = launch_command()
    if SYSTEM == "Windows":
        exe = cmd[0].replace("python.exe", "pythonw.exe")
        args = " ".join(f'"{c}"' for c in cmd[1:])
        q = lambda s: s.replace("'", "''")  # noqa: E731
        ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%s');"
              "$s.TargetPath='%s';$s.Arguments='%s';$s.WorkingDirectory='%s';$s.Save()"
              % (q(str(p)), q(exe), q(args), q(os.path.dirname(cmd[-1]))))
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                       check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    elif SYSTEM == "Darwin":
        items = "".join(f"<string>{c}</string>" for c in cmd)
        p.write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
            '<plist version="1.0"><dict><key>Label</key><string>local.sidd.app</string>'
            f'<key>ProgramArguments</key><array>{items}</array><key>RunAtLoad</key><true/></dict></plist>\n',
            encoding="utf-8")
    else:
        exec_line = " ".join(f'"{c}"' for c in cmd)
        p.write_text(f"[Desktop Entry]\nType=Application\nName=SiDD\nExec={exec_line}\n"
                     "X-GNOME-Autostart-enabled=true\n", encoding="utf-8")


# ---------------------------------------------------------------- impostazioni (modalità configurazione)
PANELS = [("notes", "Note"), ("carousel", "Carosello"), ("calendar", "Calendario"), ("tasks", "Task"), ("meals", "Pasti"), ("weather", "Meteo"),
          ("market", "Mercati"), ("apps", "App")]


class SettingsPanel(Panel):
    """Impostazioni a schede: «Generale» e poi una scheda per pannello, nell'ordine della dashboard."""
    last_tab = 0  # resta aperta la stessa scheda quando la finestra si ricostruisce (tema, lingua…)

    def __init__(self, main):
        super().__init__(_("Impostazioni"))
        self.main = main
        store = main.store
        self.head.addWidget(small_button(_("Fine"), _("Esci dalla modalità configurazione"),
                                         lambda: main.set_config_mode(False), "primary"))
        self.tabs = TabBar()
        self.tabs.setObjectName("tabs")
        self.tabs.setDocumentMode(True)
        self.tabs.setExpanding(False)
        self.tabs.setDrawBase(False)
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setElideMode(Qt.ElideNone)
        self.tabs.setCursor(Qt.PointingHandCursor)
        self.tabs.setStyleSheet("QTabBar#tabs::tab { padding:6px 8px; min-width:0; }")
        self.root = self.lay
        self.root.addWidget(self.tabs)
        self.pages, self.page_keys, self.panel_cbs = [], [], {}
        self.general = self.page(_("Generale"))
        self.bottom = QCheckBox(_("Resta sul desktop, sotto le altre finestre"))
        self.bottom.setChecked(bool(store.data.get("on_bottom")))
        self.bottom.toggled.connect(main.set_on_bottom)
        self.lay.addWidget(self.bottom)
        self.auto = QCheckBox(_("Apri all’avvio del computer"))
        self.auto.setChecked(autostart_path().exists())
        self.auto.toggled.connect(main.toggle_autostart)
        self.lay.addWidget(self.auto)
        self.side_btns = self.segmented(_("Lato dello schermo"), [("left", _("Sinistra")), ("right", _("Destra"))],
                                        main.set_side)
        screens = QGuiApplication.screens()
        primary = QGuiApplication.primaryScreen()
        opts = [("", _("Principale"))]
        if len(screens) > 1 or store.data.get("screen"):
            opts += [(screen_key(s), _("Schermo {n}", n=i + 1) + f" · {s.size().width()}×{s.size().height()}"
                      + (" ★" if s is primary else "")) for i, s in enumerate(screens)]
            opts.append(("mouse", _("Dove c'è il mouse")))
        self.screen_btns = self.segmented(_("Schermo"), opts, main.set_screen, stacked=True)
        names = {screen_key(s): s.name() for s in screens}
        for k, b in self.screen_btns.items():
            if k == "mouse":
                b.setToolTip(_("Con la scorciatoia la dashboard compare sullo schermo dove hai il mouse"))
            elif k in names:
                b.setToolTip(names[k] + (" — " + _("schermo principale") if primary is not None and names[k] == primary.name() else ""))
        self.theme_btns = self.segmented(_("Aspetto"), [("dark", _("Scuro")), ("light", _("Chiaro")), ("glass", _("Vetro"))], main.set_theme)
        self.lang_btns = self.segmented(_("Lingua"), LANGUAGES, main.set_language, stacked=True)

        self.section(_("Scorciatoia da tastiera"))
        row = QHBoxLayout()
        row.setSpacing(6)
        row.addWidget(label(_("Mostra / nascondi la dashboard"), wrap=True), 1)
        self.keyedit = QKeySequenceEdit(QKeySequence(store.data.get("hotkey") or ""))
        self.keyedit.setMaximumSequenceLength(1)
        self.keyedit.setFixedWidth(130)
        self.keyedit.editingFinished.connect(
            lambda: main.set_hotkey(self.keyedit.keySequence().toString(QKeySequence.PortableText)))
        row.addWidget(self.keyedit)
        row.addWidget(small_button(_("Nessuna"), _("Disattiva la scorciatoia"),
                                   lambda: (self.keyedit.clear(), main.set_hotkey("")), "quiet"))
        self.lay.addLayout(row)

        # da qui in poi una scheda per pannello, nello stesso ordine della dashboard
        self.page(_("Note"), "notes")
        self.lay.addWidget(label(_("Le note si scrivono direttamente sulla bacheca: «+ Nota» per aggiungerne una, "
                                   "i pallini per cambiare colore."), "status", wrap=True))

        self.page(_("Carosello"), "carousel")
        self.section(_("Caroselli"))
        panels = store.data["carousel"]["panels"]
        for p in panels:
            row = QHBoxLayout()
            row.setSpacing(6)
            lb = label(f"<b>{html.escape(carousel_title(p))}</b><br>"
                       # spazio invisibile dopo ogni \ : i percorsi lunghi vanno a capo invece di allargare la barra
                       f"{html.escape(p.get('folder') or _('Nessuna cartella')).replace(chr(92), chr(92) + chr(8203))}",
                       wrap=True)
            lb.setTextFormat(Qt.RichText)
            row.addWidget(lb, 1)
            row.addWidget(small_button(_("Cartella…"), _("La cartella di foto o video da mostrare"),
                                       lambda _c=False, i=p["id"]: self.choose_folder(i)))
            row.addWidget(small_button(_("Rinomina"), _("Il titolo del pannello"),
                                       lambda _c=False, i=p["id"]: self.rename_carousel(i)))
            if len(panels) > 1:
                x = small_button("✕", _("Togli questo carosello (le sue note vanno perse)"),
                                 lambda _c=False, i=p["id"]: self.remove_carousel(i), "quiet")
                x.setStyleSheet("padding:1px 7px; min-height:14px;")
                row.addWidget(x)
            self.lay.addLayout(row)
        self.lay.addWidget(small_button(_("+ Carosello"), _("Un altro pannello, su un'altra cartella"),
                                        self.add_carousel), 0, Qt.AlignLeft)
        self.section(_("Tutti i caroselli"))
        self.interval_btns = self.segmented(
            _("Cambia ogni"), [(0, _("Mai")), (5, "5 s"), (10, "10 s"), (30, "30 s"), (60, "1 min")],
            lambda k: self.set_carousel("interval", k), stacked=True)
        self.nstyle_btns = self.segmented(
            _("Aspetto delle note"), [("glass", _("Vetro")), ("dark", _("Scuro")), ("light", _("Chiaro")),
                                      ("paper", _("Carta"))],
            lambda k: self.set_carousel("note_style", k), stacked=True)
        self.lay.addWidget(label(_("Le note stanno di fianco a ogni foto e si vedono con la dashboard allargata "
                                   "(↔) o staccata (⛶)."), "status", wrap=True))
        self.section(_("Film"))
        self.wiki_cb = QCheckBox(_("Locandine ufficiali da Wikipedia per i video"))
        self.wiki_cb.toggled.connect(lambda on: self.set_carousel("wiki", on))
        self.lay.addWidget(self.wiki_cb)
        row = QHBoxLayout()
        row.setSpacing(6)
        row.addWidget(small_button(_("Cerca di nuovo le locandine"),
                                   _("Dimentica le locandine salvate e quelle non trovate"), self.reset_posters))
        row.addStretch(1)
        self.lay.addLayout(row)
        self.lay.addWidget(label(_("Il titolo del film, preso dal nome del file, viene cercato su Wikipedia."),
                                 "status", wrap=True))

        self.page(_("Calendario"), "calendar")
        row = QHBoxLayout()
        row.setSpacing(6)
        row.addWidget(small_button(_("Collega Google Calendar"), _("Imposta i calendari Google"),
                                   lambda: main.calp.configure()))
        row.addStretch(1)
        self.lay.addLayout(row)

        self.page(_("Task"), "tasks")
        self.lay.addWidget(label(_("La scheda «Questa settimana» mostra gli eventi del calendario da lunedì a "
                                   "domenica."), "status", wrap=True))

        self.page(_("Pasti"), "meals")
        self.section(_("Persone"))
        row = QHBoxLayout()
        row.setSpacing(6)
        self.people_label = label("", wrap=True)
        row.addWidget(self.people_label, 1)
        row.addWidget(small_button(_("Cambia…"), _("Chi mangia: ognuno ha le sue porzioni"), self.edit_people))
        self.lay.addLayout(row)
        self.section(_("Cibi da evitare"))
        row = QHBoxLayout()
        row.setSpacing(6)
        self.avoid_label = label("", wrap=True)
        row.addWidget(self.avoid_label, 1)
        row.addWidget(small_button(_("Cambia…"), _("Allergie e cibi che non vuoi nel piano: i pasti che li "
                                                   "contengono vengono rifiutati, anche dagli agenti"),
                                   self.edit_avoid))
        self.lay.addLayout(row)
        self.section(_("Piano"))
        self.weeks_btns = self.segmented(_("Settimane del piano"), [(1, "1"), (2, "2")],
                                         lambda k: main.meals.set_weeks(k))
        self.lay.addWidget(label(_("Con 2 settimane i due piani si alternano, una settimana ciascuno: la settimana "
                                   "in corso si calcola dalla data. La spesa, le preparazioni del weekend e "
                                   "«Svuota piano» valgono per la settimana che stai guardando."),
                                 "status", wrap=True))
        row = QHBoxLayout()
        row.setSpacing(6)
        row.addWidget(small_button(_("Preparazioni del weekend…"),
                                   _("Legumi, ragù e altro che cucini in anticipo: vanno in spesa una volta sola"),
                                   lambda: main.meals.edit_batch()))
        row.addWidget(small_button(_("Svuota piano"), _("Toglie tutti i pasti"), self.clear_meals, "quiet"))
        row.addStretch(1)
        self.lay.addLayout(row)
        self.lay.addWidget(label(_("Doppio clic su un pasto per cambiarlo, tasto destro per le altre azioni. "
                                   "La spesa si ricalcola da sola."), "status", wrap=True))

        self.page(_("Meteo"), "weather")
        row = QHBoxLayout()
        row.setSpacing(6)
        loc = store.data.get("weather_loc")
        self.loc_label = label(loc.get("label", loc.get("name", "")) if isinstance(loc, dict) else _("Nessuna località"),
                               wrap=True)
        row.addWidget(self.loc_label, 1)
        row.addWidget(small_button(_("Cambia località…"), _("Cerca la tua città"), main.choose_location))
        self.lay.addLayout(row)

        self.page(_("Mercati"), "market")
        self.section(_("Titoli"))
        chosen = set(store.data.get("markets", DEFAULT_MARKETS))
        grid = QGridLayout()
        grid.setSpacing(4)
        for i, (key, m) in enumerate(MARKETS.items()):
            cb = QCheckBox(_(m[0]).replace("&", "&&"))
            cb.setChecked(key in chosen)
            cb.toggled.connect(lambda on, k=key: main.set_market(k, on))
            if key.startswith("c:"):  # titolo personalizzato: si può togliere
                cell = QWidget()
                h = QHBoxLayout(cell)
                h.setContentsMargins(0, 0, 0, 0)
                h.setSpacing(4)
                cb.setToolTip(m[1])
                h.addWidget(cb)
                x = small_button("✕", _("Rimuovi {name}", name=m[0]), lambda _c=False, k=key: main.remove_market(k), "quiet")
                x.setStyleSheet("padding:1px 7px; min-height:14px;")
                h.addWidget(x)
                h.addStretch(1)
                grid.addWidget(cell, i // 2, i % 2)
            else:
                grid.addWidget(cb, i // 2, i % 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self.lay.addLayout(grid)
        self.lay.addWidget(small_button(_("+ Titolo"), _("Aggiungi un titolo, un ETF, una valuta o una crypto"),
                                        main.add_market), 0, Qt.AlignLeft)
        self.mlabel_btns = self.segmented(_("Nomi nelle schede"), [("name", _("Nome")), ("symbol", _("Sigla"))],
                                          main.set_market_labels)

        self.page(_("App"), "apps")
        self.lay.addWidget(label(_("Con le impostazioni aperte le app sono in modalità configurazione: aggiungi "
                                   "programmi e link, tocca un'app per spostarla, rinominarla o toglierla."),
                                 "status", wrap=True))
        self.section(_("App predefinite"))
        presets ={**PRESET_DEFAULTS, **store.data.get("presets", {})}
        grid = QGridLayout()
        grid.setSpacing(4)
        items = [(k, PRESETS[k]["name"]) for k in PRESETS]
        self.preset_cbs = {}
        for i, (key, name) in enumerate(items):
            cb = QCheckBox(name)
            self.preset_cbs[key] = cb
            cb.setChecked(bool(presets.get(key)))
            cb.toggled.connect(lambda on, k=key: main.set_preset(k, on))
            grid.addWidget(cb, i // 2, i % 2)
        self.lay.addLayout(grid)
        self.music_btns = self.segmented(_("Musica preferita"), [("", _("Nessuna"))] + [(k, v["name"]) for k, v in MUSIC.items()],
                                         main.set_music, stacked=True)
        self.ai_btns = self.segmented(_("Assistente IA preferito"),
                                      [("", _("Nessuno"))] + [(k, v["name"]) for k, v in AI_APPS.items()],
                                      main.set_ai, stacked=True)

        self.lay = self.general  # il resto sta in «Generale»
        self.section(_("Altro"))
        row = QHBoxLayout()
        row.setSpacing(6)
        row.addWidget(small_button(_("Cartella dati"), _("Apri la cartella dei dati"),
                                   lambda: open_url(QUrl.fromLocalFile(str(store.dir)).toString())))
        row.addStretch(1)
        self.lay.addLayout(row)
        row = QHBoxLayout()
        row.setSpacing(6)
        row.addWidget(small_button(_("Cerca aggiornamenti"), _("Controlla se c’è una nuova versione su GitHub"),
                                   lambda: main.check_updates(manual=True)))
        row.addWidget(small_button(_("Ripristina impostazioni"),
                                   _("Torna alle impostazioni predefinite (note, task e app restano)"),
                                   main.restore_defaults, "quiet"))
        row.addStretch(1)
        self.lay.addLayout(row)
        row = QHBoxLayout()
        row.setSpacing(6)
        row.addWidget(small_button(_("Segnala un bug"), _("Scrivi cosa non funziona"), main.report_bug))
        row.addWidget(small_button(_("Esporta log errori"), _("Salva in un file gli errori registrati"),
                                   main.export_log))
        row.addStretch(1)
        self.lay.addLayout(row)
        quit_ = small_button(_("Chiudi la dashboard"), _("Chiude il programma"), main.close, "quiet")
        quit_.setStyleSheet(f"color:{T['down']};")
        self.lay.addWidget(quit_, 0, Qt.AlignLeft)
        ver = label(f"{APP_NAME} {APP_VERSION}", "status")
        self.lay.addWidget(ver)
        for p in self.pages:
            p.layout().addStretch(1)
        self.tabs.currentChanged.connect(self.show_page)
        self.tabs.setCurrentIndex(min(SettingsPanel.last_tab, len(self.pages) - 1))
        self.show_page(self.tabs.currentIndex())
        self.sync()

    def page(self, title, key=None):
        """Nuova scheda; con key, in cima c'è l'interruttore che mostra o nasconde quel pannello."""
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(self.root.spacing())
        self.root.addWidget(w)
        self.pages.append(w)
        self.page_keys.append(key)
        self.tabs.addTab(title.replace("&", "&&"))
        self.lay = lay
        if key:
            cb = QCheckBox(_("Mostra il pannello «{name}»", name=title))
            cb.toggled.connect(lambda on, k=key: self.main.set_panel_visible(k, on))
            self.panel_cbs[key] = cb
            lay.addWidget(cb)
        return lay

    def show_page(self, i):
        SettingsPanel.last_tab = i
        for j, p in enumerate(self.pages):
            p.setVisible(j == i)
        if hasattr(self.main, "dock"):
            self.main.sync_dock()  # le app compaiono in fondo solo nella scheda «App»

    def current_key(self):
        i = self.tabs.currentIndex()
        return self.page_keys[i] if 0 <= i < len(self.page_keys) else None

    def carousel_panel(self, pid):
        return next(p for p in self.main.store.data["carousel"]["panels"] if p["id"] == pid)

    def choose_folder(self, pid):
        p = self.carousel_panel(pid)
        f = QFileDialog.getExistingDirectory(self, _("Cartella del carosello"), p.get("folder") or str(Path.home()))
        if f:
            p["folder"], p["current"] = os.path.normpath(f), ""
            self.main.store.save()
            rebuild_window(self.main)  # titoli e pannelli nuovi

    def rename_carousel(self, pid):
        p = self.carousel_panel(pid)
        name, ok = QInputDialog.getText(self, _("Carosello"), _("Titolo del pannello (vuoto = nome della cartella):"),
                                        text=p.get("name", ""))
        if ok:
            p["name"] = name.strip()
            self.main.store.save()
            rebuild_window(self.main)

    def add_carousel(self):
        f = QFileDialog.getExistingDirectory(self, _("Cartella del nuovo carosello"), str(Path.home()))
        if f:
            self.main.store.data["carousel"]["panels"].append(
                {"id": uuid.uuid4().hex[:8], "name": "", "folder": os.path.normpath(f), "notes": {}, "current": ""})
            self.main.store.save()
            rebuild_window(self.main)

    def remove_carousel(self, pid):
        p = self.carousel_panel(pid)
        n = len(p.get("notes", {}))
        msg = _("Togliere il carosello «{name}»?", name=carousel_title(p))
        if n:
            msg += "\n" + _("Le sue {n} note vanno perse.", n=n)
        if QMessageBox.question(self, APP_NAME, msg) == QMessageBox.Yes:
            c = self.main.store.data["carousel"]
            c["panels"] = [q for q in c["panels"] if q["id"] != pid]
            self.main.store.save()
            rebuild_window(self.main)

    def set_carousel(self, key, value):
        self.main.store.data["carousel"][key] = value
        self.main.store.save()
        for car in self.main.carousels:
            if key == "note_style":
                car.apply_note_style()
            elif key == "interval":
                car.restart_timer()
            elif key == "wiki":
                car.reset_images()

    def reset_posters(self):
        shutil.rmtree(self.main.store.dir / "posters", ignore_errors=True)
        for car in self.main.carousels:
            car.reset_images()

    def edit_people(self):
        m = self.main.store.data["meals"]
        names, ok = QInputDialog.getText(self, _("Persone"), _("Chi mangia (separati da virgola):"),
                                         text=", ".join(p["name"] for p in m["people"]))
        if ok:
            self.main.meals.set_people([n.strip() for n in names.split(",") if n.strip()])
            self.sync()

    def edit_avoid(self):
        m = self.main.store.data["meals"]
        text, ok = QInputDialog.getText(self, _("Cibi da evitare"), _("Separati da virgola:"),
                                        text=", ".join(m.get("avoid", [])))
        if ok:
            m["avoid"] = sorted({meals.key(x) for x in text.split(",") if x.strip()})
            self.main.meals.commit()
            self.sync()
            clash = [x["dish"] or "?" for x in m["plan"] if meals.violates_avoid(x, m["avoid"])]
            if clash:  # i pasti già nel piano non si toccano da soli: si avvisa
                QMessageBox.information(self, APP_NAME, _("Pasti già nel piano che li contengono: {meals}.",
                                                          meals=", ".join(clash)))

    def clear_meals(self):
        mp = self.main.meals
        text = (_("Togliere tutti i pasti della settimana {n}?", n=mp.model_week) if mp.m["weeks"] == 2
                else _("Togliere tutti i pasti dal piano?"))
        if QMessageBox.question(self, APP_NAME, text) == QMessageBox.Yes:
            mp.m["plan"] = [x for x in mp.m["plan"] if x["week"] != mp.model_week]
            mp.commit()

    def section(self, text):
        lb = label(text.upper(), "status")
        lb.setStyleSheet("font-weight:600; letter-spacing:0.5px; padding-top:8px;")
        self.lay.addWidget(lb)

    def segmented(self, title, options, on_pick, stacked=False):
        """Gruppo di pulsanti a capsula, uno solo acceso."""
        # su più righe (sotto il titolo) le capsule vanno a capo: non allargano mai la barra
        row = FlowLayout(6) if stacked else QHBoxLayout()
        row.setSpacing(6)
        btns = {}
        for key, text in options:
            b = small_button(text, text, lambda _c=False, k=key: (on_pick(k), self.sync()), "seg")
            b.setCheckable(True)
            btns[key] = b
            row.addWidget(b)
        if stacked:
            self.section(title)
            box = QWidget()
            box.setLayout(row)
            row.setContentsMargins(0, 0, 0, 0)
            self.lay.addWidget(box)
        else:
            outer = QHBoxLayout()
            outer.addWidget(label(title), 1)
            outer.addLayout(row)
            self.lay.addLayout(outer)
        return btns

    def sync(self):
        d = self.main.store.data
        for group, value in ((self.side_btns, "left" if d.get("side") == "left" else "right"),
                             (self.theme_btns, d.get("theme") if d.get("theme") in ("light", "glass") else "dark"),
                             (self.music_btns, d.get("music") if d.get("music") in MUSIC else ""),
                             (self.ai_btns, d.get("ai") if d.get("ai") in AI_APPS else ""),
                             (self.lang_btns, language()),
                             (self.weeks_btns, 2 if d.get("meals", {}).get("weeks") == 2 else 1),
                             (self.mlabel_btns, "symbol" if d.get("market_labels") == "symbol" else "name"),
                             (self.interval_btns, d["carousel"].get("interval", 10)),
                             (self.nstyle_btns, d["carousel"].get("note_style", "paper")),
                             (self.screen_btns, d.get("screen") if d.get("screen") in self.screen_btns else "")):
            for k, b in group.items():
                b.setChecked(k == value)
        presets = {**PRESET_DEFAULTS, **d.get("presets", {})}
        hidden = set(d.get("hidden", []))
        for cb, on in ([(cb, bool(presets.get(k))) for k, cb in self.preset_cbs.items()] +
                       [(cb, k not in hidden) for k, cb in self.panel_cbs.items()]):
            if cb.isChecked() != on:
                cb.blockSignals(True)
                cb.setChecked(on)
                cb.blockSignals(False)
        people = d.get("meals", {}).get("people") or meals.empty()["people"]
        self.people_label.setText(", ".join(p["name"] for p in people))
        self.avoid_label.setText(", ".join(d.get("meals", {}).get("avoid", [])) or _("Nessuno"))
        if self.wiki_cb.isChecked() != bool(d["carousel"].get("wiki")):
            self.wiki_cb.blockSignals(True)
            self.wiki_cb.setChecked(bool(d["carousel"].get("wiki")))
            self.wiki_cb.blockSignals(False)


# ---------------------------------------------------------------- finestra
def theme_for(store):
    return {"light": LIGHT, "glass": GLASS}.get(store.data.get("theme"), DARK)


def no_window_border(hwnd):
    """Windows 11 disegna un bordino grigio (e angoli arrotondati) attorno alle finestre: qui niente, il bordo
    lo fa SiDD."""
    if SYSTEM != "Windows":
        return
    import ctypes
    try:
        dwm = ctypes.windll.dwmapi
        none = ctypes.c_uint(0xFFFFFFFE)  # DWMWA_COLOR_NONE
        dwm.DwmSetWindowAttribute(ctypes.c_void_p(int(hwnd)), 34, ctypes.byref(none), 4)  # DWMWA_BORDER_COLOR
        square = ctypes.c_int(1)  # DWMWCP_DONOTROUND
        dwm.DwmSetWindowAttribute(ctypes.c_void_p(int(hwnd)), 33, ctypes.byref(square), 4)  # angoli
    except (OSError, AttributeError):
        pass  # Windows 10: non c'è, e non c'è nemmeno il bordino


def enable_blur(hwnd):
    """Sfondo sfocato 'acrilico' di Windows dietro la finestra (vetro smerigliato)."""
    if SYSTEM != "Windows":
        return False
    import ctypes
    from ctypes import wintypes

    class ACCENT(ctypes.Structure):
        _fields_ = [("AccentState", ctypes.c_int), ("AccentFlags", ctypes.c_int),
                    ("GradientColor", ctypes.c_uint), ("AnimationId", ctypes.c_int)]

    class WCAD(ctypes.Structure):
        _fields_ = [("Attribute", ctypes.c_int), ("Data", ctypes.c_void_p), ("SizeOfData", ctypes.c_size_t)]

    try:
        user32 = ctypes.windll.user32
        fn = user32.SetWindowCompositionAttribute
        fn.argtypes = [wintypes.HWND, ctypes.POINTER(WCAD)]
        fn.restype = wintypes.BOOL
        # 4 = acrilico, 3 = sfocatura semplice (Windows 10 vecchi); colore in AABBGGRR
        for state, tint in ((4, 0x66141210), (3, 0x00000000)):
            accent = ACCENT(state, 0, tint, 0)
            data = WCAD(19, ctypes.cast(ctypes.pointer(accent), ctypes.c_void_p), ctypes.sizeof(accent))
            if fn(int(hwnd), ctypes.byref(data)):
                # barra laterale: bordi dritti anche su Windows 11
                pref = ctypes.c_int(1)  # DWMWCP_DONOTROUND
                try:
                    ctypes.windll.dwmapi.DwmSetWindowAttribute(int(hwnd), 33, ctypes.byref(pref), ctypes.sizeof(pref))
                except OSError:
                    pass
                return True
    except (OSError, AttributeError):
        pass
    return False


_windows = []



def rebuild_window(old):
    global T
    T = theme_for(old.store)
    apply_language(old.store)
    sync_custom_markets(old.store)
    new = Main(old.store, config=old.gear.isChecked())
    _windows.append(new)
    new.show_in_mode()
    old.hide()
    if old in _windows:
        _windows.remove(old)
    old.deleteLater()


class Main(QMainWindow):
    def __init__(self, store, config=False):
        super().__init__()
        self.store = store
        self.t = T
        self.setWindowTitle(APP_NAME)
        self.setStyleSheet(stylesheet(self.t))
        # barra laterale senza cornice agganciata al bordo, oppure finestra normale («staccata»)
        self.setWindowFlags(self.window_flags())
        if self.t["glass"]:  # vetro: finestra trasparente, sfocata da Windows (vedi showEvent)
            self.setAttribute(Qt.WA_TranslucentBackground)
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(16, 14, 8, 0)
        outer.setSpacing(10)

        # intestazione (fissa)
        head = QHBoxLayout()
        head.setContentsMargins(4, 0, 8, 0)
        # compare quando su GitHub c'è una versione più nuova
        self.release = None
        self.update_btn = small_button("", _("Scarica e installa la nuova versione"), self.do_update, "primary")
        self.update_btn.hide()
        head.addWidget(self.update_btn, 0, Qt.AlignVCenter)
        head.addStretch(1)
        btns = QVBoxLayout()
        btns.setSpacing(6)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.gear = gear = QToolButton()
        gear.setObjectName("round")
        gear.setText("⚙")
        gear.setToolTip(_("Modalità configurazione: aggiungi app e cambia le impostazioni"))
        gear.setCursor(Qt.PointingHandCursor)
        gear.setCheckable(True)
        gear.toggled.connect(self.set_config_mode)
        mini = QToolButton()
        mini.setObjectName("round")
        mini.setIcon(round_icon("minus"))
        mini.setToolTip(_("Riduci a icona"))
        mini.setCursor(Qt.PointingHandCursor)
        mini.clicked.connect(self.showMinimized)
        close = QToolButton()
        close.setObjectName("round")
        close.setIcon(round_icon("close"))
        close.setToolTip(_("Chiudi SiDD"))
        close.setCursor(Qt.PointingHandCursor)
        close.clicked.connect(self.quit_app)
        # più larga / finestra normale
        self.wide_btn = QToolButton()
        self.wide_btn.setObjectName("round")
        self.wide_btn.setIcon(round_icon("wide"))
        self.wide_btn.setCursor(Qt.PointingHandCursor)
        self.wide_btn.setCheckable(True)
        self.wide_btn.setChecked(bool(store.data.get("wide")))
        self.wide_btn.toggled.connect(self.set_wide)
        self.detach_btn = QToolButton()
        self.detach_btn.setObjectName("round")
        self.detach_btn.setIcon(round_icon("expand"))
        self.detach_btn.setCursor(Qt.PointingHandCursor)
        self.detach_btn.setCheckable(True)
        self.detach_btn.setChecked(bool(store.data.get("detached")))
        self.detach_btn.toggled.connect(self.set_detached)
        self.mini_btn, self.close_btn = mini, close
        row.addWidget(self.wide_btn)
        row.addWidget(self.detach_btn)
        row.addWidget(mini)
        row.addWidget(gear)
        row.addWidget(close)
        self.sync_window_buttons()
        btns.addLayout(row)
        head.addLayout(btns)
        outer.addLayout(head)

        # colonna che scorre
        self.scroll = scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)
        content = QWidget()
        main_col = QVBoxLayout(content)
        main_col.setContentsMargins(0, 2, 8, 16)
        main_col.setSpacing(12)
        self.span_w = QWidget()  # a due colonne: i caroselli a tutta larghezza, sopra le colonne
        self.span = QVBoxLayout(self.span_w)
        self.span.setContentsMargins(0, 0, 0, 0)
        self.span.setSpacing(12)
        main_col.addWidget(self.span_w)
        self.cols = cols = QHBoxLayout()  # una colonna; due quando la finestra è larga
        cols.setContentsMargins(0, 0, 0, 0)
        cols.setSpacing(12)
        # le colonne prendono l'altezza della più lunga (non quella della finestra): così la corta, allungando
        # le sue card, finisce esattamente dove finisce l'altra
        main_col.addLayout(cols)
        main_col.addStretch(1)
        self._balance_timer = QTimer(self, singleShot=True, interval=0)
        self._balance_timer.timeout.connect(lambda: self.balance_expanded_columns(bool(self.two_cols)))
        content.installEventFilter(self)  # card che cambiano altezza: si ribilancia
        self.col_a, self.col_b = QVBoxLayout(), QVBoxLayout()
        for c in (self.col_a, self.col_b):
            c.setContentsMargins(0, 0, 0, 0)
            c.setSpacing(12)
            cols.addLayout(c, 1)
        self.two_cols = None
        scroll.setWidget(content)
        # le impostazioni si aprono sopra la colonna (overlay), non come scheda in fondo
        body = QWidget()
        self.stack = QStackedLayout(body)
        self.stack.setStackingMode(QStackedLayout.StackAll)
        self.stack.addWidget(scroll)
        outer.addWidget(body, 1)

        # app: fisse in fondo alla finestra, sempre visibili mentre il resto scorre
        self.dock = Dock(store)
        self.foot = foot = QVBoxLayout()
        foot.setContentsMargins(0, 0, 8, 14)
        foot.addWidget(self.dock)
        outer.addLayout(foot)
        self.tasksp = TasksPanel(store, self.t)
        self.calp = CalendarPanel(store, self.t, lambda: store.data["tasks"])
        self.market = MarketPanel(store, self.t)
        self.notes = NotesPanel(store)
        self.weather = WeatherPanel(store)
        self.meals = MealsPanel(store, self.t)
        self.meals.to_note.connect(self.shopping_note)
        self.carousels = [CarouselPanel(store, p["id"]) for p in carousel_data(store)["panels"]]
        for car in self.carousels:
            car.set_expanded(bool(store.data.get("wide") or store.data.get("detached")))
        self.tasksp.changed.connect(lambda: (self.calp.paint_days(), self.calp.render_agenda()))
        self.calp.loaded.connect(self.tasksp.set_days)
        self.tasksp.event_deleted.connect(self.calp.event_deleted)
        self.settings = SettingsPanel(self)
        self.overlay = QScrollArea()
        self.overlay.setWidgetResizable(True)
        self.overlay.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.overlay.setFrameShape(QFrame.NoFrame)
        ob = QWidget()
        ob.setObjectName("overlay")
        self.overlay_lay = ol = QVBoxLayout(ob)
        ol.setContentsMargins(0, 2, 8, 16)
        ol.setSpacing(12)
        ol.addWidget(self.settings)
        ol.addStretch(1)
        self.overlay.setWidget(ob)
        self.stack.addWidget(self.overlay)
        self.stack.setCurrentWidget(scroll)
        self.overlay.hide()
        self.pair_w = QWidget()
        self.pair = pair = QHBoxLayout(self.pair_w)  # calendario | task
        pair.setContentsMargins(0, 0, 0, 0)
        pair.setSpacing(12)
        pair.addWidget(self.calp, 1)
        pair.addWidget(self.tasksp, 1)
        for key, w in ([("notes", self.notes)] +
                       [("carousel" if c.pid == "main" else f"carousel-{c.pid}", c) for c in self.carousels] +
                       [("calendar", self.calp), ("tasks", self.tasksp), ("meals", self.meals),
                        ("weather", self.weather), ("market", self.market)]):
            w.enable_collapse(store, key)
            w.collapsedChanged.connect(self.align_pair)
        self.align_pair()
        self.arrange_columns(False)
        self._press = self._drag = None  # trascinamento dei pannelli dal loro titolo
        self._drag_timer = QTimer(self, interval=30)
        self._drag_timer.timeout.connect(lambda: self.drag_move(QCursor.pos()))
        for w in (self.notes, *self.carousels, self.calp, self.tasksp, self.meals, self.weather, self.market):
            w.installEventFilter(self)

        self.tick()
        t1 = QTimer(self, interval=15_000); t1.timeout.connect(self.tick); t1.start()
        t2 = QTimer(self, interval=5 * 60_000); t2.timeout.connect(self.calp.refresh); t2.start()
        t3 = QTimer(self, interval=15 * 60_000); t3.timeout.connect(self.market.refresh); t3.start()
        t4 = QTimer(self, interval=12 * 3600_000); t4.timeout.connect(self.check_updates); t4.start()
        t5 = QTimer(self, interval=30 * 60_000); t5.timeout.connect(self.weather.refresh); t5.start()
        QTimer.singleShot(400, self.weather.refresh)
        QTimer.singleShot(4000, self.check_updates)
        QTimer.singleShot(200, self.calp.refresh)
        QTimer.singleShot(300, self.market.refresh)

        self.apply_visibility()
        self.dock_to_screen()
        app = QGuiApplication.instance()
        app.screenAdded.connect(self._redock_later)
        app.screenAdded.connect(self.watch_screen)
        app.screenRemoved.connect(self._redock_later)
        app.primaryScreenChanged.connect(self._redock_later)
        for scr in QGuiApplication.screens():  # barra delle applicazioni spostata o ridimensionata, su ogni schermo
            self.watch_screen(scr)
        if config:
            QTimer.singleShot(0, lambda: self.set_config_mode(True))

    # ---- aggancio al bordo
    def _redock_later(self, *_a):
        QTimer.singleShot(400, self.dock_to_screen)

    def align_pair(self, *_a):
        """Calendario e task alti uguali; se uno è ridotto, entrambi stanno in alto senza allungarsi."""
        any_collapsed = self.calp.collapsed or self.tasksp.collapsed
        flag = Qt.AlignTop if any_collapsed else Qt.AlignmentFlag(0)
        self.pair.setAlignment(self.calp, flag)
        self.pair.setAlignment(self.tasksp, flag)
        self.balance_expanded_columns(bool(self.two_cols))

    # ---- impostazioni
    def apply_visibility(self):
        hidden = set(self.store.data.get("hidden", []))
        for key, w in ([("notes", self.notes)] + [("carousel", c) for c in self.carousels] +
                       [("calendar", self.calp), ("tasks", self.tasksp), ("meals", self.meals),
                        ("weather", self.weather), ("market", self.market), ("apps", self.dock)]):
            w.setVisible(key not in hidden)
        if hasattr(self, "settings"):
            self.settings.sync()
            self.sync_dock()

    def shopping_note(self, text):
        """Scrive la spesa nella nota «Spesa» (la crea se non c'è) e la porta in cima."""
        title = _("Spesa")
        notes = self.store.data["notes"]
        note = next((n for n in notes if n.get("text", "").split("\n", 1)[0].strip().casefold() == title.casefold()),
                    None)
        if note is None:
            last = notes[0].get("color") if notes else None
            note = {"id": uuid.uuid4().hex[:10], "color": random.choice([c for c in NOTE_COLORS if c != last])}
        else:
            notes.remove(note)
        note["text"] = f"{title}\n{text}"
        notes.insert(0, note)
        self.store.save()
        self.notes.render()
        self.meals.set_status(_("Scritta nella nota «{title}»", title=title))
        QTimer.singleShot(2500, self.meals.update_status)

    def set_panel_visible(self, key, on):
        hidden = set(self.store.data.get("hidden", []))
        hidden.discard(key) if on else hidden.add(key)
        self.store.data["hidden"] = [k for k, _ in PANELS if k in hidden]
        self.store.save()
        self.apply_visibility()

    def set_preset(self, key, on):
        self.store.data.setdefault("presets", {})[key] = on
        self.store.save()
        self.dock.render()

    def set_market(self, key, on):
        keys = [k for k in self.store.data.get("markets", DEFAULT_MARKETS) if k in MARKETS and k != key]
        if on:
            keys.append(key)
        self.store.data["markets"] = [k for k in MARKETS if k in keys]  # ordine fisso
        self.store.save()
        self.market.set_markets()
        if on and key not in self.market.results:
            self.market.refresh()

    # ---- meteo
    def choose_location(self):
        name, ok = QInputDialog.getText(self, _("Meteo"), _("Città o località:"))
        if not ok or not name.strip():
            return

        def found(results):
            if not results:
                QMessageBox.information(self, APP_NAME, _("Non trovo «{name}».", name=name.strip()))
                return
            pick = results[0]
            if len(results) > 1:
                labels = [r["label"] for r in results]
                choice, ok2 = QInputDialog.getItem(self, _("Meteo"), _("Quale intendi?"), labels, 0, False)
                if not ok2:
                    return
                pick = results[labels.index(choice)]
            self.store.data["weather_loc"] = pick
            self.store.save()
            self.settings.loc_label.setText(pick["label"])
            self.weather.refresh()

        def fail(m):
            QMessageBox.warning(self, APP_NAME, _("Non riesco a cercare la località.") + f"\n{m[:200]}")
        run_bg(geocode, (name.strip(),), found, fail)

    # ---- mercati personalizzati
    def add_market(self):
        sym, ok = QInputDialog.getText(self, _("Nuovo titolo"), _(
            "Simbolo come su Yahoo Finance (es. AAPL, ENI.MI, EURUSD=X, ETH-USD, ^STOXX50E):"))
        sym = sym.strip().upper()
        if not ok or not sym:
            return
        if "c:" + sym in MARKETS:
            return
        name, ok = QInputDialog.getText(self, _("Nuovo titolo"), _("Nome da mostrare:"), text=sym)
        if not ok:
            return

        def done(_res):
            self.store.data.setdefault("custom_markets", []).append({"symbol": sym, "name": name.strip() or sym})
            self.store.data.setdefault("markets", list(DEFAULT_MARKETS)).append("c:" + sym)
            sync_custom_markets(self.store)
            self.store.save_now()
            QTimer.singleShot(0, lambda: rebuild_window(self))

        def fail(m):
            QMessageBox.warning(self, APP_NAME, _("Non trovo il simbolo «{sym}» su Yahoo Finance.", sym=sym)
                                + f"\n{m[:200]}")
        run_bg(_yahoo, (sym,), done, fail)

    def remove_market(self, key):
        sym = key[2:]
        d = self.store.data
        d["custom_markets"] = [c for c in d.get("custom_markets", []) if c.get("symbol") != sym]
        d["markets"] = [k for k in d.get("markets", []) if k != key]
        sync_custom_markets(self.store)
        self.store.save_now()
        QTimer.singleShot(0, lambda: rebuild_window(self))

    # ---- scorciatoia
    def set_hotkey(self, text):
        old = self.store.data.get("hotkey", "")
        if text == old:
            return
        if set_global_hotkey(text):
            self.store.data["hotkey"] = text
            self.store.save()
        else:
            set_global_hotkey(old)
            self.settings.keyedit.setKeySequence(QKeySequence(old, QKeySequence.PortableText))
            QMessageBox.warning(self, APP_NAME, _("Non posso usare questa combinazione: serve almeno Ctrl, Alt o Win "
                                                  "più una lettera, un numero o un tasto F, e non deve essere già "
                                                  "usata da un altro programma."))

    # ---- registro errori
    def export_log(self):
        text = ""
        try:
            text = ERROR_LOG.read_text(encoding="utf-8", errors="replace") if ERROR_LOG else ""
        except OSError:
            pass
        if not text.strip():
            QMessageBox.information(self, APP_NAME, _("Nessun errore registrato."))
            return
        docs = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
        name = f"{APP_NAME}-errori-{dt.date.today():%Y-%m-%d}.txt"
        path, _f = QFileDialog.getSaveFileName(self, _("Esporta log errori"), str(Path(docs) / name),
                                               _("File di testo") + " (*.txt)")
        if not path:
            return
        try:
            Path(path).write_text(system_info() + "\n\n" + text, encoding="utf-8")
        except OSError as e:
            QMessageBox.warning(self, APP_NAME, _("Non riesco a salvare il file.") + f"\n{e}")

    # ---- segnalazione bug
    def report_bug(self):
        dlg = BugDialog(self)
        if dlg.exec() != QDialog.Accepted:
            return
        text = dlg.text.toPlainText().strip()
        if not text:
            return
        info = system_info() if dlg.info.isChecked() else ""
        contact = dlg.contact.text().strip()
        if not BUG_REPORT_URL:
            open_url(github_issue_url(text, info))
            return

        def fail(m):
            if QMessageBox.question(self, APP_NAME, _("Invio non riuscito. Apro la pagina delle segnalazioni su "
                                                      "GitHub?") + f"\n{m[:200]}") == QMessageBox.Yes:
                open_url(github_issue_url(text, info))
        run_bg(send_bug_report, (text, contact, info),
               lambda _ok: QMessageBox.information(self, APP_NAME, _("Grazie! Segnalazione inviata.")), fail)

    # ---- aggiornamenti
    def check_updates(self, manual=False):
        if not update_repo():
            if manual:
                QMessageBox.information(self, APP_NAME, _("Questa è una build personalizzata: gli aggiornamenti "
                                                          "automatici sono disattivati."))
            return

        def done(rel):
            newer = rel and rel.get("version") and version_tuple(rel["version"]) > version_tuple(APP_VERSION)
            if newer:
                self.release = rel
                self.update_btn.setText(_("⬆ Aggiorna a {v}", v=rel["version"]))
                self.update_btn.show()
            elif manual:
                QMessageBox.information(self, APP_NAME, _("Hai già l’ultima versione ({v}).", v=APP_VERSION))

        def fail(m):
            if manual:
                QMessageBox.warning(self, APP_NAME, _("Non riesco a controllare gli aggiornamenti.") + f"\n{m[:200]}")
        run_bg(fetch_latest_release, (), done, fail)

    def do_update(self):
        rel = self.release
        if not rel:
            return
        if not getattr(sys, "frozen", False) or not rel.get("url"):
            open_url(rel["page"])  # dal sorgente (o senza exe allegato): apro la pagina della release
            return
        notes = rel["notes"].strip()
        msg = _("Scaricare e installare {app} {v}? Il programma si riavvia da solo.", app=APP_NAME, v=rel["version"])
        if notes:
            msg += "\n\n" + notes[:600]
        if QMessageBox.question(self, APP_NAME, msg) != QMessageBox.Yes:
            return
        self.update_btn.setEnabled(False)
        self.update_btn.setText(_("Scarico…"))

        def done(path):
            try:
                install_update(path)
            except OSError as e:
                fail(str(e))
                return
            self.close()
            QApplication.quit()

        def fail(m):
            self.update_btn.setEnabled(True)
            self.update_btn.setText(_("⬆ Aggiorna a {v}", v=rel["version"]))
            QMessageBox.warning(self, APP_NAME, _("Aggiornamento non riuscito.") + f"\n{m[:200]}")
        run_bg(download_update, (rel["url"], rel["size"]), done, fail)

    def restore_defaults(self):
        """Riporta le impostazioni a quelle iniziali; note, task, app e calendari restano."""
        if QMessageBox.question(self, APP_NAME, _("Ripristinare le impostazioni predefinite?\n"
                                                  "Note, task, app e calendari non vengono toccati.")) != QMessageBox.Yes:
            return
        for k in Store.SETTINGS:
            self.store.data[k] = json.loads(json.dumps(Store.DEFAULTS[k]))
        self.store.save_now()
        set_global_hotkey(self.store.data["hotkey"])
        try:
            set_autostart(True)
        except (OSError, subprocess.SubprocessError):
            pass
        self.setWindowFlag(Qt.WindowStaysOnBottomHint, False)
        QTimer.singleShot(0, lambda: rebuild_window(self))

    def set_market_labels(self, mode):
        self.store.data["market_labels"] = mode
        self.store.save()
        self.market.set_markets()

    def set_music(self, key):
        self.store.data["music"] = key
        self.store.save()
        self.dock.render()

    def set_ai(self, key):
        self.store.data["ai"] = key
        self.store.save()
        self.dock.render()

    def set_language(self, code):
        if self.store.data.get("lang", "it") == code:
            return
        self.store.data["lang"] = code
        self.store.save_now()
        QTimer.singleShot(0, lambda: rebuild_window(self))

    def set_theme(self, name):
        if self.store.data.get("theme", "dark") == name:
            return
        self.store.data["theme"] = name
        self.store.save_now()
        # i colori sono "cotti" nei widget: ricostruisco la finestra col nuovo tema
        QTimer.singleShot(0, lambda: rebuild_window(self))

    # ---- barra agganciata, più larga o finestra normale
    TWO_COLUMNS_FROM = 1100  # larghezza della finestra da cui i pannelli vanno su due colonne
    TWO_COLUMNS_EXPANDED = 820  # … o da cui ci vanno quando è allargata o staccata

    def arrange_columns(self, two):
        """Una colonna (barra) o due (allargata, staccata o finestra larga)."""
        if two == self.two_cols:
            self.balance_expanded_columns(two)
            return
        self.two_cols = two
        for c in (self.span, self.col_a, self.col_b):
            while c.count():
                c.takeAt(0)
        units, order = self.units(), self.orders()
        if two:  # caroselli larghi sopra, poi due colonne (l'ordine è quello scelto trascinando i pannelli)
            for k in order["span"]:
                self.span.addWidget(units[k])
            first, second = order["a"], order["b"]
        else:
            first, second = order["one"], []
        for k in first:
            self.col_a.addWidget(units[k])
        self.col_a.addStretch(1)
        if two:
            for k in second:
                self.col_b.addWidget(units[k])
            self.col_b.addStretch(1)
        self.cols.setStretch(1, 1 if two else 0)  # una colonna: la seconda, vuota, non prende spazio
        self.span_w.setVisible(two)
        self.balance_expanded_columns(two)

    # ---- ordine dei pannelli, scelto trascinandoli dal titolo
    def units(self):
        """I blocchi che si spostano: ogni pannello, ogni carosello e la coppia calendario | task."""
        u = {"notes": self.notes, "pair": self.pair_w, "meals": self.meals, "weather": self.weather,
             "market": self.market}
        for c in self.carousels:
            u["c:" + c.pid] = c
        return u

    def orders(self):
        """Ordine in una colonna ("one") e a due colonne ("span" sopra, poi "a" e "b"): quello salvato, con
        in coda i blocchi nuovi (un carosello aggiunto) e senza quelli che non ci sono più."""
        units = self.units()
        cars = ["c:" + c.pid for c in self.carousels]
        saved = self.store.data.get("order")
        saved = saved if isinstance(saved, dict) else {}

        def pick(name, allowed, seen):
            got = saved.get(name)
            out = []
            for k in got if isinstance(got, list) else []:
                if k in allowed and k not in seen and k not in out:
                    out.append(k)
            return out

        singles = ["notes", "pair", "meals", "weather", "market"]
        one = pick("one", set(cars + singles), set())
        one += [k for k in ["notes", *cars, "pair", "meals", "weather", "market"] if k not in one]
        span = pick("span", set(cars), set())
        span += [k for k in cars if k not in span]
        a = pick("a", set(singles), set())
        b = pick("b", set(singles), set(a))
        a += [k for k in ["notes", "pair"] if k not in a and k not in b]
        b += [k for k in ["meals", "weather", "market"] if k not in a and k not in b]
        return {"one": [k for k in one if k in units], "span": span, "a": a, "b": b}

    def drag_unit(self, panel):
        """Il blocco a cui appartiene un pannello (calendario e task si spostano insieme)."""
        if panel in (self.calp, self.tasksp):
            return "pair"
        return next((k for k, w in self.units().items() if w is panel), None)

    def drag_event(self, panel, ev):
        t = ev.type()
        if t == QEvent.MouseButtonPress and ev.button() == Qt.LeftButton:
            pos = ev.position().toPoint()
            if pos.y() <= panel.head.geometry().bottom() + 4 and not self.settings_open():
                self._press = (panel, ev.globalPosition().toPoint())
                return True  # lo prendo io, così ricevo anche i movimenti
        elif t == QEvent.MouseMove and self._press and self._press[0] is panel:
            g = ev.globalPosition().toPoint()
            if self._drag is None and (g - self._press[1]).manhattanLength() > 10:
                self.drag_start(self.drag_unit(panel))
            if self._drag is not None:
                self.drag_move(g)
            return True
        elif t == QEvent.MouseButtonRelease and self._press and self._press[0] is panel:
            self._press = None
            if self._drag is not None:
                self.drag_end()
            return True
        return False

    def settings_open(self):
        return self.stack.currentWidget() is self.overlay

    def drag_start(self, key):
        if key is None:
            return
        w = self.units()[key]
        pm = w.grab().scaledToWidth(max(120, int(w.width() * 0.6)), Qt.SmoothTransformation)
        ghost = QLabel(self)
        ghost.setPixmap(pm)
        ghost.setAttribute(Qt.WA_TransparentForMouseEvents)
        eff = QGraphicsOpacityEffect(ghost)
        eff.setOpacity(0.7)
        ghost.setGraphicsEffect(eff)
        ghost.resize(pm.size() / pm.devicePixelRatio())
        ghost.show()
        mark = QFrame(self.scroll.widget())
        mark.setStyleSheet(f"background:{T['accent']}; border-radius:2px;")
        mark.setAttribute(Qt.WA_TransparentForMouseEvents)
        mark.show()
        QApplication.setOverrideCursor(Qt.ClosedHandCursor)
        self._drag = {"key": key, "ghost": ghost, "mark": mark, "target": None}
        self._drag_timer.start()

    def drag_target(self, gpos):
        """Dove cadrebbe il blocco: (lista, blocco davanti a cui va oppure None = in fondo, rettangolo)."""
        key, units, order = self._drag["key"], self.units(), self.orders()
        content = self.scroll.widget()
        p = content.mapFromGlobal(gpos)
        two = bool(self.two_cols)
        if two and key.startswith("c:"):
            name, area = "span", self.span_w.geometry()
        elif two:
            name = "a" if p.x() < content.width() / 2 else "b"
            area = (self.col_a if name == "a" else self.col_b).geometry()
        else:
            name, area = "one", self.col_a.geometry()
        shown = [k for k in order[name] if k != key and units[k].isVisibleTo(self)]
        before = None
        for k in shown:
            w = units[k]
            if p.y() < w.mapTo(content, QPoint(0, 0)).y() + w.height() / 2:
                before = k
                break
        if before is not None:
            y = units[before].mapTo(content, QPoint(0, 0)).y() - 7
        elif shown:
            last = units[shown[-1]]
            y = last.mapTo(content, QPoint(0, 0)).y() + last.height() + 4
        else:
            y = area.top()
        return name, before, QRect(area.left(), y, max(40, area.width()), 4)

    def drag_move(self, gpos):
        d = self._drag
        if d is None:
            return
        d["ghost"].move(self.mapFromGlobal(gpos) - QPoint(d["ghost"].width() // 2, 14))
        name, before, rect = self.drag_target(gpos)
        d["target"] = (name, before)
        d["mark"].setGeometry(rect)
        vp = self.scroll.viewport()
        y = vp.mapFromGlobal(gpos).y()
        bar = self.scroll.verticalScrollBar()
        if y < 40:
            bar.setValue(bar.value() - 16)
        elif y > vp.height() - 40:
            bar.setValue(bar.value() + 16)

    def drag_end(self):
        d, self._drag = self._drag, None
        self._drag_timer.stop()
        QApplication.restoreOverrideCursor()
        d["ghost"].deleteLater()
        d["mark"].deleteLater()
        if not d["target"]:
            return
        name, before = d["target"]
        order = self.orders()
        for g in (("one",) if name == "one" else ("span", "a", "b")):
            if d["key"] in order[g]:
                order[g].remove(d["key"])
        lst = order[name]
        lst.insert(lst.index(before) if before in lst else len(lst), d["key"])
        self.store.data["order"] = order
        self.store.save()
        two = bool(self.two_cols)
        self.two_cols = None  # rimette i blocchi nell'ordine nuovo
        self.arrange_columns(two)

    def balance_expanded_columns(self, two):
        """A due colonne le card della colonna più corta si allungano, dividendosi lo spazio, finché le due
        colonne finiscono alla stessa altezza (sotto i caroselli a tutta larghezza). Le card ridotte restano
        ridotte. Si ricalcola quando una card cambia altezza (dati caricati, card ridotta o espansa)."""
        layouts = (self.col_a, self.col_b)

        def growable(w):
            if w is None or not w.isVisibleTo(self):
                return False
            if w is self.pair_w:  # calendario | task: si allunga se almeno uno dei due è aperto
                return not (self.calp.collapsed and self.tasksp.collapsed)
            return not getattr(w, "collapsed", False)

        def need(layout):  # altezza naturale della colonna, senza lo spazio vuoto finale
            ws = [layout.itemAt(i).widget() for i in range(layout.count())]
            ws = [w for w in ws if w is not None and w.isVisibleTo(self)]
            width = layout.geometry().width()

            def h(w):  # card che vanno a capo (pastiglie, mercati): l'altezza dipende dalla larghezza vera
                return w.heightForWidth(width) if width > 0 and w.hasHeightForWidth() else w.sizeHint().height()
            return sum(h(w) for w in ws) + max(0, len(ws) - 1) * layout.spacing()

        shorter = None
        if two:
            a, b = need(layouts[0]), need(layouts[1])
            if abs(a - b) > 1:
                shorter = layouts[0] if a < b else layouts[1]
        for layout in layouts:
            n = layout.count()
            if not n:
                continue
            grow = layout is shorter and any(growable(layout.itemAt(i).widget()) for i in range(n - 1))
            for i in range(n - 1):
                layout.setStretch(i, 1 if grow and growable(layout.itemAt(i).widget()) else 0)
            layout.setStretch(n - 1, 0 if grow else 1)  # lo spazio vuoto in fondo

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.LayoutRequest and obj is self.scroll.widget():
            self._balance_timer.start()  # una sola volta, dopo che le misure si sono assestate
        elif isinstance(obj, Panel) and getattr(self, "_drag_timer", None) is not None:
            return self.drag_event(obj, ev)
        return False

    def resizeEvent(self, e):
        super().resizeEvent(e)
        w = e.size().width()
        expanded = self.store.data.get("wide") or self.store.data.get("detached")
        # allargata o staccata: due colonne (se lo schermo non è troppo stretto); altrimenti solo se è molto larga
        self.arrange_columns(w >= self.TWO_COLUMNS_FROM or (expanded and w >= self.TWO_COLUMNS_EXPANDED))

    def window_flags(self):
        flags = Qt.Window | Qt.FramelessWindowHint | Qt.WindowMinimizeButtonHint
        if self.store.data.get("on_bottom") and not self.store.data.get("detached"):
            flags |= Qt.WindowStaysOnBottomHint
        return flags

    # bordo della finestra a schermo intero, come una grande scheda
    FRAME = {"glass": "rgba(255,255,255,0.35)", "dark": "#000000", "light": "#D1D1D6"}

    def apply_frame(self):
        if self.store.data.get("detached"):
            theme = self.store.data.get("theme") if self.store.data.get("theme") in self.FRAME else "dark"
            self.centralWidget().setStyleSheet(
                f"QWidget#root {{ border:{2 if theme == 'glass' else 6}px solid {self.FRAME[theme]}; }}")
        else:
            self.centralWidget().setStyleSheet("")

    def show_in_mode(self):
        """Mostra la finestra com'è impostata: agganciata al bordo, o staccata a tutto schermo (senza barra del
        titolo, taskbar esclusa) sullo schermo scelto."""
        self.showNormal()
        self.dock_to_screen()

    def sync_window_buttons(self):
        detached = bool(self.store.data.get("detached"))
        self.wide_btn.setVisible(not detached)  # a tutto schermo non serve
        self.apply_frame()
        self.wide_btn.setToolTip(_("Torna alla larghezza normale") if self.store.data.get("wide")
                                 else _("Allarga la dashboard"))
        self.detach_btn.setToolTip(_("Riaggancia al bordo dello schermo") if detached
                                   else _("A tutto schermo"))

    def set_wide(self, on):
        self.store.data["wide"] = on
        self.store.save()
        self.sync_window_buttons()
        for car in self.carousels:
            car.set_expanded(on)
        self.dock_to_screen()

    def set_detached(self, on):
        self.store.data["detached"] = on
        self.store.save()
        self.sync_window_buttons()
        for car in self.carousels:
            car.set_expanded(bool(on or self.store.data.get("wide")))
        self.setMinimumSize(0, 0)
        self.setMaximumSize(16777215, 16777215)  # toglie la misura fissa della barra
        self.setWindowFlags(self.window_flags())  # nasconde la finestra: va rimostrata
        self.show_in_mode()

    def dock_to_screen(self, follow=False):
        scr = self.target_screen(follow)
        if scr is None:
            return
        g = scr.availableGeometry()  # schermo meno la barra delle applicazioni
        if self.store.data.get("detached"):  # tutto lo schermo
            self.setMinimumSize(0, 0)
            self.setGeometry(g)
            self.setFixedSize(g.size())
            return
        w = round(g.width() * (WIDE_WIDTH if self.store.data.get("wide") else DOCK_WIDTH))
        x = g.left() if self.store.data.get("side") == "left" else g.right() - w + 1
        self.setMinimumSize(0, 0)
        self.setGeometry(x, g.top(), w, g.height())
        self.setFixedSize(w, g.height())

    def target_screen(self, follow=False):
        """Lo schermo su cui sta la dashboard: il principale, uno scelto (se è collegato) o quello col mouse
        (solo quando la richiami, follow=True: altrimenti resta dov'è)."""
        want = self.store.data.get("screen") or ""
        if want == "mouse":
            here = None if follow or not self.isVisible() else QGuiApplication.screenAt(self.geometry().center())
            scr = here or QGuiApplication.screenAt(QCursor.pos())
            if scr is not None:
                return scr
        elif want:
            for scr in QGuiApplication.screens():
                if screen_key(scr) == want:
                    return scr
            # schermo scollegato: intanto il principale, ci torna da sola quando lo ricolleghi
        return QGuiApplication.primaryScreen()

    def watch_screen(self, scr):
        scr.availableGeometryChanged.connect(self._redock_later)

    def set_screen(self, name):
        self.store.data["screen"] = name
        self.store.save()
        self.dock_to_screen(follow=True)

    def set_side(self, side):
        self.store.data["side"] = side
        self.store.save()
        self.settings.sync()
        self.dock.grid.set_align_right(side != "left")
        self.dock_to_screen()

    def set_config_mode(self, on):
        if self.gear.isChecked() != on:
            self.gear.setChecked(on)  # richiama questa funzione tramite toggled
            return
        # le app restano fisse in fondo; con le impostazioni aperte si vedono solo nella scheda «App»
        self.overlay.setVisible(on)
        self.sync_dock()
        if on:
            self.stack.setCurrentWidget(self.overlay)  # sopra la colonna
            self.overlay.verticalScrollBar().setValue(0)
        self.dock.set_editing(on)

    def sync_dock(self):
        show = "apps" not in self.store.data.get("hidden", [])
        if show and self.gear.isChecked() and hasattr(self, "settings"):
            show = self.settings.current_key() == "apps"
        self.dock.setVisible(show)

    def tick(self):
        now = dt.datetime.now()
        self.calp.set_status(IT.toString(QDate.currentDate(), "dddd d MMMM yyyy").capitalize())
        if now.hour == 0 and now.minute == 0:
            self.calp.paint_days()
        self.meals.tick()  # cambia la settimana della rotazione

    def set_on_bottom(self, on):
        self.store.data["on_bottom"] = on
        self.store.save()
        if not self.store.data.get("detached"):  # staccata è una finestra come le altre
            self.setWindowFlag(Qt.WindowStaysOnBottomHint, on)
            self.show()
            self.dock_to_screen()

    def toggle_autostart(self, on):
        try:
            set_autostart(on)
        except (OSError, subprocess.SubprocessError) as e:
            QMessageBox.warning(self, APP_NAME, _("Non riesco a cambiare l’avvio automatico.") + f"\n{e}")

    def showEvent(self, e):
        super().showEvent(e)
        no_window_border(self.winId())
        # la finestra nativa può essere ricreata (es. "sempre sotto"): riapplico la sfocatura
        if self.t["glass"] and not getattr(self, "_blur_retry", False):
            self._apply_blur()

    def _apply_blur(self, tries=0):
        """Vetro: sfocatura di Windows. All'accensione del PC può non essere ancora pronta: sfondo pieno
        provvisorio per restare leggibile e nuovi tentativi, poi si torna al vetro."""
        solid = getattr(self, "_solid", False)
        self._blur_retry = False
        if enable_blur(self.winId()):
            if solid:
                self._solid = False
                self.setStyleSheet(stylesheet(self.t))
            return
        if not solid:
            self._solid = True
            self.setStyleSheet(self.styleSheet() + "#root { background:#E6141416; }")
        if tries < 60:  # per circa 2 minuti
            self._blur_retry = True

            def again():
                try:
                    self._apply_blur(tries + 1)
                except RuntimeError:  # finestra ricostruita nel frattempo (cambio tema/lingua)
                    pass
            QTimer.singleShot(2000, again)

    def closeEvent(self, e):
        self.store.save_now()
        super().closeEvent(e)

    def quit_app(self):
        self.store.save_now()
        QApplication.quit()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("")
    app.setWindowIcon(window_icon())  # barra del titolo e barra delle applicazioni di ogni finestra e popup
    global T, ERROR_LOG
    data_dir = data_folder()
    data_dir.mkdir(parents=True, exist_ok=True)
    instance_lock = QLockFile(str(data_dir / "sidd.lock"))
    if not instance_lock.tryLock(0):
        if instance_lock.error() == QLockFile.LockFailedError:
            QMessageBox.information(None, APP_NAME, _("SiDD è già in esecuzione."))
        else:
            QMessageBox.critical(None, APP_NAME, _("Non riesco a creare il file di blocco in {path}.",
                                                   path=str(data_dir)))
        return
    store = Store()
    ERROR_LOG = store.dir / "errori.log"
    T = theme_for(store)
    apply_language(store)
    sync_custom_markets(store)
    # scorciatoia globale per mostrare/nascondere la barra
    app._hotkeys = HotkeyFilter()
    app.installNativeEventFilter(app._hotkeys)
    set_global_hotkey(store.data.get("hotkey") or "")
    win = Main(store)
    _windows.append(win)
    win.show_in_mode()

    def external(kind):
        w = _windows[-1] if _windows else None
        if w is None:
            return
        if kind == "close":
            if store._timer.isActive():  # solo se c'è qualcosa da salvare: non copro modifiche di fuori
                store.save_now()
            QApplication.quit()
        elif kind == "calendar":
            w.calp.refresh()
        else:  # data.json cambiato da fuori: ricostruisco la finestra con i dati nuovi
            QTimer.singleShot(0, lambda: rebuild_window(w))
    store.on_external = external
    if store.locked:
        QTimer.singleShot(500, lambda: QMessageBox.warning(win, APP_NAME, _(
            "Non riesco a leggere le tue impostazioni (il file è bloccato da un altro programma). "
            "Per non perderle, finché non riavvii SiDD le modifiche non verranno salvate.")))
    try:
        exit_code = app.exec()
    finally:
        instance_lock.unlock()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
