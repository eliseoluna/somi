"""Reflective silver and translucent color for Somi's desktop controls."""

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, QUrl
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QIcon, QLinearGradient, QPainter, QPainterPath,
                           QPen, QPixmap, QRadialGradient)
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtQuickWidgets import QQuickWidget


LAVENDER = "#b18aff"
CYAN = "#36deff"
MAGENTA = "#ff55ad"
LIME = "#99ef4f"
SILVER = "#bac5d8"
QUICK_PANEL_SIZE = 210


def _gradient(gradient, stops):
    for position, color in stops:
        gradient.setColorAt(position, QColor(color))
    return gradient


def _chrome(painter, bounds):
    reflection = _gradient(QLinearGradient(bounds.topLeft(), bounds.bottomLeft()), (
        (0, "#fbfdff"), (.18, "#f5f5ff"), (.37, "#a5b1ce"), (.48, "#eefbff"),
        (.51, "#465270"), (.58, "#202943"), (.70, "#8c9dbf"), (.84, "#f0f7ff"),
        (.94, "#d5c9f9"), (1, "#797f9f"),
    ))
    painter.setPen(QPen(QColor("#667092"), 1.25))
    painter.setBrush(reflection)
    painter.drawEllipse(bounds)


def quick_panel_surface(painter):
    bounds = QRectF(1, 1, QUICK_PANEL_SIZE - 2, QUICK_PANEL_SIZE - 2)
    _chrome(painter, bounds)
    glass = bounds.adjusted(6, 6, -6, -6)
    pearl = _gradient(QLinearGradient(glass.topLeft(), glass.bottomRight()), (
        (0, "#fafcff"), (.40, "#d5e8f7"), (.72, "#e8dffa"), (1, "#bec6e7"),
    ))
    painter.setPen(QPen(QColor("#f8fbff"), 1))
    painter.setBrush(pearl)
    painter.drawEllipse(glass)


def desktop_rim(painter, bounds):
    radius = bounds.width() / 2
    inset = bounds.width() * .02475
    inner = 1 - inset / radius
    rim = QRadialGradient(bounds.center(), radius)
    for position, color in (
        (0, "#7585a1"), (.12, "#8392ac"), (.30, "#b8c6da"), (.46, "#edf4ff"),
        (.58, "#fcfeff"), (.71, "#e2ebf9"), (.85, "#adbcd3"), (1, "#7c8da7"),
    ):
        rim.setColorAt(inner + position * (1 - inner), QColor(color))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(rim)
    painter.drawEllipse(bounds)

    light = _gradient(QConicalGradient(bounds.center(), 127), (
        (0, "#84ffffff"), (.20, "#10ffffff"), (.46, "#48546688"),
        (.62, "#29546688"), (.86, "#24ffffff"), (1, "#84ffffff"),
    ))
    half = inset / 2
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QBrush(light), inset))
    painter.drawEllipse(bounds.adjusted(half, half, -half, -half))

    face = bounds.adjusted(inset, inset, -inset, -inset)
    painter.setPen(QPen(QColor("#a4b2ca"), inset * .06))
    painter.setBrush(_gradient(QLinearGradient(face.topLeft(), face.bottomRight()), (
        (0, "#eaf5ff"), (.48, "#d8e7f7"), (1, "#ded6f6"),
    )))
    painter.drawEllipse(face)


def _orb(painter, accent, *, luminous=False):
    _chrome(painter, QRectF(2, 2, 60, 60))
    _chrome(painter, QRectF(6, 6, 52, 52))
    glass = _gradient(QLinearGradient(11, 9, 52, 58), (
        (0, "#e2f7ff"), (.24, "#8697c8"), (.43, "#555780"),
        (.49, "#191e39"), (.68, "#272e54"), (.87, "#695b9b"), (1, "#ccdafa"),
    ))
    painter.setPen(QPen(QColor("#242a50"), 1.2))
    painter.setBrush(glass)
    painter.drawEllipse(QRectF(11, 11, 42, 42))
    if luminous:
        color = QColor(accent)
        painter.setPen(QPen(color, 1.5))
        tint = QColor(color)
        tint.setAlpha(130)
        tint_edge = QColor(color)
        tint_edge.setAlpha(30)
        painter.setBrush(_gradient(QRadialGradient(32, 30, 22), (
            (0, tint), (1, tint_edge),
        )))
        painter.drawEllipse(QRectF(12, 12, 40, 40))

    glare = _gradient(QLinearGradient(0, 12, 0, 29), (
        (0, "#e8ffffff"), (1, "#00ffffff"),
    ))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(glare)
    painter.drawEllipse(QRectF(16, 13, 32, 15))

    color = QColor(accent).lighter(115) if luminous else QColor(accent)
    painter.setPen(QPen(color, 6 if luminous else 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for x, top, bottom in ((21, 30, 37), (32, 23, 43), (43, 28, 39)):
        painter.drawLine(x, top, x, bottom)


def somi_icon(accent=CYAN):
    icon = QIcon()
    for size in (16, 20, 24, 32, 48, 64, 96, 128):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(size / 64, size / 64)
        _orb(painter, accent)
        painter.end()
        icon.addPixmap(pixmap)
    return icon


def _bubble(painter, x, y, radius, color):
    glass = _gradient(QRadialGradient(QPointF(x - radius * .26, y - radius * .35), radius * 1.20), (
        (0, "#faffffff"), (.25, "#59ffffff"), (.52, "#105e81ce"),
        (.76, color), (.92, "#a0ffffff"), (1, "#36696ca5"),
    ))
    painter.setPen(QPen(QColor("#80ffffff"), 1))
    painter.setBrush(glass)
    painter.drawEllipse(QPointF(x, y), radius, radius)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#beffffff"))
    painter.drawEllipse(QRectF(x - radius * .56, y - radius * .66, radius * .65, radius * .24))


class OrbitArt(QQuickWidget):
    """Host the Home ornament in the compact QWidget panel."""

    def __init__(self):
        super().__init__()
        self._accent = CYAN
        self.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        self.setClearColor(Qt.GlobalColor.transparent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def set_accent(self, accent):
        self._accent = accent
        if item := self.rootObject():
            item.setProperty("accent", accent)

    def showEvent(self, event):
        if self.source().isEmpty():
            self.engine().addImageProvider("tray", TrayArtwork())
            self.setInitialProperties({
                "accent": self._accent, "running": False, "panelSize": QUICK_PANEL_SIZE,
                "panelX": self.x(), "panelY": self.y(),
            })
            self.setSource(QUrl.fromLocalFile(str(Path(__file__).with_name("qml") / "QuickControlsOrbit.qml")))
        super().showEvent(event)
        if item := self.rootObject():
            item.setProperty("running", True)

    def hideEvent(self, event):
        if item := self.rootObject():
            item.setProperty("running", False)
        super().hideEvent(event)

    def moveEvent(self, event):
        super().moveEvent(event)
        if item := self.rootObject():
            item.setProperty("panelX", self.x())
            item.setProperty("panelY", self.y())


def _desktop_ring(painter, front):
    ring = QRectF(5, 5, 234, 78)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    if front:
        painter.setPen(QPen(QColor("#e8ffffff"), 2.2))
        painter.drawArc(ring, 190 * 16, 138 * 16)
        painter.setPen(QPen(QColor("#9aa9cc"), 1.25))
        painter.drawArc(ring.adjusted(3, 3, -3, -3), 194 * 16, 127 * 16)
    else:
        painter.setPen(QPen(QColor("#7596c0"), 2))
        painter.drawEllipse(ring)
        painter.setPen(QPen(QColor("#d9ffffff"), 1.5))
        painter.drawEllipse(ring.adjusted(5, 4, -5, -4))


def control_icon(kind):
    icon = QIcon()
    for size in (56, 112):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(size / 56, size / 56)
        _chrome(painter, QRectF(3, 3, 50, 50))
        accent = {"microphone": CYAN, "speaker": LAVENDER, "power": MAGENTA,
                  "calendar": LAVENDER, "weather": "#f6d17a", "reminders": "#a5e6e0"}[kind]
        glass = _gradient(QLinearGradient(0, 8, 0, 48), (
            (0, "#fcfdff"), (.42, "#e4e7fd"), (.47, accent), (1, "#eaf2ff"),
        ))
        painter.setPen(QPen(QColor("#929fbd"), 1))
        painter.setBrush(glass)
        painter.drawEllipse(QRectF(7, 7, 42, 42))
        painter.setPen(QPen(QColor("#292947"), 2.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if kind == "microphone":
            painter.drawRoundedRect(QRectF(24, 17, 8, 14), 4, 4)
            painter.drawArc(QRectF(20, 20, 16, 16), 180 * 16, 180 * 16)
            painter.drawLine(28, 36, 28, 40)
        elif kind == "speaker":
            for a, b in (((18, 25), (22, 25)), ((22, 25), (28, 20)), ((28, 20), (28, 36)),
                         ((28, 36), (22, 31)), ((22, 31), (18, 31)), ((18, 31), (18, 25))):
                painter.drawLine(*a, *b)
            painter.drawArc(QRectF(25, 21, 13, 14), -62 * 16, 124 * 16)
        elif kind == "power":
            painter.drawLine(28, 16, 28, 27)
            painter.drawArc(QRectF(19, 20, 18, 18), 130 * 16, 280 * 16)
        elif kind == "calendar":
            painter.drawRoundedRect(QRectF(18, 20, 20, 18), 3, 3)
            painter.drawLine(18, 26, 38, 26)
            painter.drawLine(23, 17, 23, 23)
            painter.drawLine(33, 17, 33, 23)
            for x in (24, 28, 32):
                painter.drawPoint(x, 32)
        elif kind == "weather":
            painter.drawEllipse(QRectF(24, 17, 12, 12))
            painter.drawLine(30, 14, 30, 15)
            painter.drawLine(38, 19, 40, 18)
            painter.setBrush(QColor("#f5fbff"))
            painter.drawPath(_cloud(QRectF(15, 23, 25, 15)))
        else:
            painter.drawArc(QRectF(21, 18, 14, 19), 0, 180 * 16)
            painter.drawLine(21, 27, 18, 35)
            painter.drawLine(35, 27, 38, 35)
            painter.drawLine(18, 35, 38, 35)
            painter.drawPoint(28, 39)
        painter.end()
        icon.addPixmap(pixmap)
    return icon


def _cloud(bounds):
    path = QPainterPath()
    x, y, w, h = bounds.x(), bounds.y(), bounds.width(), bounds.height()
    path.moveTo(x + .18 * w, y + .94 * h)
    path.cubicTo(x - .07 * w, y + .94 * h, x - .07 * w, y + .35 * h, x + .20 * w, y + .36 * h)
    path.cubicTo(x + .26 * w, y - .10 * h, x + .62 * w, y - .12 * h, x + .70 * w, y + .30 * h)
    path.cubicTo(x + 1.06 * w, y + .21 * h, x + 1.07 * w, y + .95 * h, x + .81 * w, y + .94 * h)
    path.closeSubpath()
    return path


def _weather_art(painter, kind):
    if kind in ("sun", "partly"):
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_gradient(QRadialGradient(40, 23, 30), (
            (0, "#ffffe7a2"), (.53, "#fff4cb65"), (.56, "#62ffcb5b"), (1, "#00ffcb5b"),
        )))
        painter.drawEllipse(QPointF(40, 23), 30, 30)
    if kind in ("moon", "partly-night"):
        crescent = QPainterPath()
        crescent.addEllipse(QRectF(25, 7, 32, 32))
        shadow = QPainterPath()
        shadow.addEllipse(QRectF(36, 3, 28, 27))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_gradient(QLinearGradient(26, 8, 53, 36), (
            (0, "#ffffff"), (.56, "#e5e0ff"), (1, "#a1b5e4"),
        )))
        painter.drawPath(crescent.subtracted(shadow))
    if kind in ("sun", "moon"):
        return
    cloud = QRectF(7, 22, 48, 27)
    painter.setPen(QPen(QColor("#869bc2"), 1))
    painter.setBrush(_gradient(QLinearGradient(0, 22, 0, 48), (
        (0, "#ffffff"), (.44, "#eef7ff"), (1, "#a5bde5"),
    )))
    painter.drawPath(_cloud(cloud))
    pen = QPen(QColor("#3e74b3"), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    if kind == "rain":
        for x in (23, 33, 43):
            painter.drawLine(x, 50, x - 4, 57)
    elif kind == "snow":
        painter.setPen(QPen(QColor("#6588bd"), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for x, y in ((21, 52), (31, 57), (43, 52)):
            painter.drawPoint(x, y)
    elif kind == "fog":
        painter.drawLine(15, 50, 48, 50)
        painter.drawLine(20, 55, 43, 55)
    elif kind == "storm":
        bolt = QPainterPath(QPointF(33, 43))
        bolt.lineTo(25, 53)
        bolt.lineTo(32, 53)
        bolt.lineTo(29, 62)
        bolt.lineTo(42, 49)
        bolt.lineTo(34, 49)
        bolt.closeSubpath()
        painter.setPen(QPen(QColor("#b18841"), .8))
        painter.setBrush(QColor("#ffe49b"))
        painter.drawPath(bolt)


class TrayArtwork(QQuickImageProvider):
    """Render the tray's artwork at the size requested by the desktop window."""

    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Pixmap)

    def requestPixmap(self, image_id, size, requested_size):
        kind, _, variant = image_id.partition("/")
        if kind == "control":
            pixmap = control_icon(variant).pixmap(requested_size)
        else:
            pixmap = QPixmap(requested_size)
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            width, height = pixmap.width(), pixmap.height()
            if kind == "orb":
                painter.scale(width / 64, height / 64)
                _orb(painter, "#" + variant, luminous=True)
            elif kind in ("ring-front", "ring-back"):
                painter.scale(width / 244, height / 88)
                _desktop_ring(painter, kind == "ring-front")
            elif kind == "pearl":
                desktop_rim(painter, QRectF(2, 2, width - 4, height - 4))
            elif kind == "quick-panel":
                painter.scale(width / QUICK_PANEL_SIZE, height / QUICK_PANEL_SIZE)
                quick_panel_surface(painter)
            elif kind == "bubble":
                _bubble(painter, width / 2, height / 2, min(width, height) / 2 - 1, "#" + variant)
            elif kind == "sky":
                painter.scale(width / 64, height / 64)
                _weather_art(painter, variant)
            painter.end()
        size.setWidth(pixmap.width())
        size.setHeight(pixmap.height())
        return pixmap


PANEL_STYLE = """
QDialog {
    background: transparent;
    color: #22243f;
    font-family: "Segoe UI";
    font-size: 8pt;
}
QLabel#brand { color: #252947; font-size: 15pt; font-weight: 800; font-style: italic; }
QFrame#statusPill {
    border: 1px solid #a9bbd5;
    border-radius: 12px;
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #f9feff, stop:1 #d9e9fb);
}
QFrame#statusPill QLabel {
    color: #273456;
    font-weight: 600;
}
QToolButton {
    background: transparent;
    color: #252947;
    border: 1px solid transparent;
    border-radius: 19px;
    padding: 3px 2px 5px;
    font-weight: 600;
}
QToolButton:hover { background: #79ffffff; border-color: #a6bdd8; }
QToolButton:pressed { background: #90a5d4f2; }
QToolButton:focus { border-color: #5f78a8; }
QToolButton:disabled { color: #595f7b; }
QToolButton#dismiss {
    background: #c5f8fcff;
    border: 1px solid #a2b6d0;
    border-radius: 9px;
    font-size: 11pt;
    padding: 0;
}
QToolButton#dismiss:hover { background: #ffffff; }
QToolButton#dismiss:focus { border-color: #5f78a8; }
"""


MENU_STYLE = """
QMenu {
    background-color: #f0f5ff;
    color: #22243f;
    border: 1px solid #9eabc9;
    border-radius: 12px;
    padding: 5px;
}
QMenu::item { border-radius: 11px; padding: 6px 22px 6px 12px; }
QMenu::item:selected { background-color: #ccf2ff; color: #22243f; }
QMenu::item:disabled { color: #4e5978; }
QMenu::separator { height: 1px; background: #c7d3e7; margin: 4px 7px; }
"""
