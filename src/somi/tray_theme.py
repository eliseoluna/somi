"""Reflective silver and translucent color for Somi's desktop controls."""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPen, QPixmap, QRadialGradient
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtWidgets import QWidget


LAVENDER = "#bda3fb"
CYAN = "#69e9f4"
MAGENTA = "#ff92d9"
LIME = "#b9f28f"
SILVER = "#b5b7cb"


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


def panel_surface(painter, bounds):
    _chrome(painter, bounds)
    glass = bounds.adjusted(6, 6, -6, -6)
    pearl = _gradient(QLinearGradient(glass.topLeft(), glass.bottomRight()), (
        (0, "#fafcff"), (.40, "#d5e8f7"), (.72, "#e8dffa"), (1, "#bec6e7"),
    ))
    painter.setPen(QPen(QColor("#f8fbff"), 1))
    painter.setBrush(pearl)
    painter.drawEllipse(glass)


def _orb(painter, accent):
    _chrome(painter, QRectF(2, 2, 60, 60))
    _chrome(painter, QRectF(6, 6, 52, 52))
    glass = _gradient(QLinearGradient(11, 9, 52, 58), (
        (0, "#e2f7ff"), (.24, "#8697c8"), (.43, "#555780"),
        (.49, "#191e39"), (.68, "#272e54"), (.87, "#695b9b"), (1, "#ccdafa"),
    ))
    painter.setPen(QPen(QColor("#242a50"), 1.2))
    painter.setBrush(glass)
    painter.drawEllipse(QRectF(11, 11, 42, 42))

    glare = _gradient(QLinearGradient(0, 12, 0, 29), (
        (0, "#e8ffffff"), (1, "#00ffffff"),
    ))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(glare)
    painter.drawEllipse(QRectF(16, 13, 32, 15))

    painter.setPen(QPen(QColor(accent), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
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


class OrbitArt(QWidget):
    """A scalable illustration driven by the current tray status color."""

    def __init__(self):
        super().__init__()
        self._accent = CYAN
        self.setFixedHeight(158)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def set_accent(self, accent):
        self._accent = accent
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        scale = min(self.width() / 340, self.height() / 158)
        painter.translate((self.width() - 340 * scale) / 2, (self.height() - 158 * scale) / 2)
        painter.scale(scale, scale)

        _paint_orbit(painter, self._accent)
        painter.end()


def _paint_orbit(painter, accent):
    painter.save()
    painter.translate(170, 79)
    painter.scale(1, .54)
    halo = _gradient(QRadialGradient(QPointF(0, 0), 145), (
        (0, "#b5f6ffff"), (.42, "#a0a1eefc"), (.69, "#5fbca4fc"), (1, "#00d7d9ff"),
    ))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(halo)
    painter.drawEllipse(QPointF(0, 0), 145, 145)
    painter.restore()

    # Tilt the ring around the orb and keep the front arc in its own pass.
    painter.save()
    painter.translate(170, 83)
    painter.rotate(-16)
    ring = QRectF(-117, -39, 234, 78)
    painter.setPen(QPen(QColor("#7596c0"), 2))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawEllipse(ring)
    painter.setPen(QPen(QColor("#d9ffffff"), 1.5))
    painter.drawEllipse(ring.adjusted(5, 4, -5, -4))
    painter.restore()

    _bubble(painter, 73, 49, 20, "#acb0d2fa")
    _bubble(painter, 250, 46, 28, "#a5d8b9fa")
    _bubble(painter, 284, 99, 12, "#b29be8ff")
    _bubble(painter, 92, 126, 12, "#accbbbff")
    _bubble(painter, 233, 128, 7, "#b2efc5ff")

    painter.save()
    painter.translate(111, 23)
    painter.scale(118 / 64, 118 / 64)
    _orb(painter, accent)
    painter.restore()

    painter.save()
    painter.translate(170, 83)
    painter.rotate(-16)
    painter.setPen(QPen(QColor("#e8ffffff"), 2.2))
    painter.drawArc(ring, 190 * 16, 138 * 16)
    painter.setPen(QPen(QColor("#9aa9cc"), 1.25))
    painter.drawArc(ring.adjusted(3, 3, -3, -3), 194 * 16, 127 * 16)
    painter.restore()


def control_icon(kind):
    icon = QIcon()
    for size in (56, 112):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(size / 56, size / 56)
        _chrome(painter, QRectF(3, 3, 50, 50))
        accent = {"microphone": CYAN, "speaker": LAVENDER, "power": MAGENTA}[kind]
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
        else:
            painter.drawLine(28, 16, 28, 27)
            painter.drawArc(QRectF(19, 20, 18, 18), 130 * 16, 280 * 16)
        painter.end()
        icon.addPixmap(pixmap)
    return icon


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
            if kind == "orbit":
                painter.scale(width / 340, height / 158)
                _paint_orbit(painter, "#" + variant)
            elif kind == "pearl":
                panel_surface(painter, QRectF(1, 1, width - 2, height - 2))
            elif kind == "bubble":
                _bubble(painter, width / 2, height / 2, min(width, height) / 2 - 1, "#" + variant)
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
