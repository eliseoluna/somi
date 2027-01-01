"""Windows tray and status controls for the existing headless core."""

import subprocess
import sys
from time import monotonic

from PySide6.QtCore import QObject, QRectF, QSize, QThread, QTimer, Qt, Signal, Slot
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import (QApplication, QDialog, QFrame, QHBoxLayout, QLabel,
                               QMenu, QMessageBox, QSystemTrayIcon, QToolButton,
                               QVBoxLayout)
from pywintypes import error

from somi.tray_theme import (CYAN, LAVENDER, LIME, MAGENTA, MENU_STYLE, PANEL_STYLE, SILVER,
                             OrbitArt, control_icon, panel_surface, somi_icon)
from somi.windows_ipc import InstanceActive, PipeServer, endpoint, request


_CONNECTION_ERRORS = (OSError, ValueError, error)
_PHASES = {
    "starting": ("Starting core", LAVENDER),
    "waiting": ("Waiting for “Hey Somi”", CYAN),
    "listening": ("Listening", LIME),
    "thinking": ("Thinking", LAVENDER),
    "speaking": ("Speaking", MAGENTA),
    "paused": ("Listening paused", SILVER),
    "error": ("Core reported an error", MAGENTA),
    "stopping": ("Stopping", SILVER),
}


def _snapshot(op, timeout):
    state = request({"op": op}, timeout=timeout).get("state")
    if not isinstance(state, dict) or not {"instance", "phase", "activation", "pause_requested", "muted"} <= state.keys():
        raise ValueError("Missing core state.")
    return state


class CoreClient(QObject):
    """Poll and send pipe requests on a worker thread."""

    updated = Signal(object, str)
    completed = Signal(str, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._process = None
        self._startup_deadline = 0
        self._connected = False
        self._feedback = ""

    @Slot()
    def start(self):
        self._timer = QTimer(self)
        self._timer.setInterval(350)
        self._timer.timeout.connect(self.poll)
        self.poll()
        if not self._connected:
            self.send("start")
        self._timer.start()

    @Slot()
    def poll(self):
        try:
            state = _snapshot("status", .12)
        except _CONNECTION_ERRORS:
            self._connected = False
            if self._process is not None and self._startup_deadline:
                if self._process.poll() is None and monotonic() < self._startup_deadline:
                    self.updated.emit(None, "Starting core")
                    return
                self._startup_deadline = 0
                self._feedback = "Open Somi in a terminal to check startup."
            self.updated.emit(None, self._feedback)
        else:
            if not self._connected:
                self._feedback = ""
            self._connected = True
            self._startup_deadline = 0
            self.updated.emit(state, self._feedback)

    @Slot(str)
    def send(self, op):
        self._feedback = ""
        if op == "start":
            self._start_core()
            self.completed.emit(op, True)
            return
        try:
            state = _snapshot(op, .6)
        except _CONNECTION_ERRORS:
            self._feedback = "The core didn’t confirm the command. Try again when connected."
            self.poll()
            self.completed.emit(op, False)
        else:
            self.updated.emit(state, "")
            self.completed.emit(op, True)

    def _start_core(self):
        self.poll()
        if self._connected or (self._process is not None and self._process.poll() is None):
            return
        try:
            self._process = subprocess.Popen(
                [sys.executable, "-m", "somi.launch", "--background-core"],
                creationflags=subprocess.CREATE_NO_WINDOW,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except OSError:
            self._feedback = "Couldn’t start the core. Open Somi in a terminal to check startup."
            self.updated.emit(None, self._feedback)
        else:
            self._startup_deadline = monotonic() + 12
            self.updated.emit(None, "Starting core")


class StatusPanel(QDialog):
    def __init__(self, close_requested):
        super().__init__(None, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self._close_requested = close_requested
        self.setWindowTitle("Somi status")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(420, 420)
        self.setStyleSheet(PANEL_STYLE)

        self.orbit = OrbitArt()
        brand = QLabel("Somi", objectName="brand")
        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pill = QFrame(objectName="statusPill")
        pill.setMinimumWidth(272)
        self.status = QLabel()
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status.setWordWrap(True)
        pill_layout = QHBoxLayout(pill)
        pill_layout.setContentsMargins(12, 7, 12, 7)
        pill_layout.addWidget(self.status)

        self.pause = QToolButton()
        self.mute = QToolButton()
        self.quit = QToolButton()
        self.feedback = QLabel(objectName="feedback")
        self.feedback.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.feedback.setWordWrap(True)
        self.feedback.setMaximumWidth(272)
        self.feedback.hide()
        actions = QHBoxLayout()
        actions.setSpacing(4)
        for button, glyph in ((self.pause, "microphone"), (self.mute, "speaker"), (self.quit, "power")):
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            button.setIcon(control_icon(glyph))
            button.setIconSize(QSize(56, 56))
            button.setMinimumWidth(108)
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            actions.addWidget(button, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(44, 26, 44, 28)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.setSpacing(2)
        layout.addWidget(self.orbit)
        layout.addWidget(brand)
        layout.addWidget(pill, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self.feedback, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(7)
        layout.addLayout(actions)

        self.dismiss = QToolButton(self, objectName="dismiss", text="×")
        self.dismiss.setAccessibleName("Close status panel")
        self.dismiss.setToolTip("Close status panel")
        self.dismiss.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.dismiss.setFixedSize(28, 28)
        self.dismiss.move(289, 35)
        self.dismiss.clicked.connect(self.close)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        panel_surface(painter, QRectF(self.rect()).adjusted(1, 1, -1, -1))
        painter.end()

    def mousePressEvent(self, event):
        window = self.windowHandle()
        if event.button() == Qt.MouseButton.LeftButton and window and window.startSystemMove():
            event.accept()
            return
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            event.accept()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event):
        if QSystemTrayIcon.isSystemTrayAvailable():
            super().closeEvent(event)
        else:
            event.ignore()
            self._close_requested()


class TrayController(QObject):
    command = Signal(str)
    activate = Signal()

    def __init__(self, app):
        super().__init__(app)
        self._app = app
        self._state = None
        self._pending = None
        self._quitting = None
        self._feedback = "Connecting to core"
        self._accent = None
        self._icons = {accent: somi_icon(accent) for accent in {accent for _, accent in _PHASES.values()}}
        self._panel = StatusPanel(self.quit)
        self._panel.setWindowIcon(self._icons[CYAN])
        self._menu = QMenu(self._panel)
        self._menu.setStyleSheet(MENU_STYLE)
        self._status = self._menu.addAction("")
        self._status.setEnabled(False)
        self._menu.addSeparator()
        self._menu.addAction("Open Somi", self.open_panel)
        self._pause = self._menu.addAction("", self.toggle_listening)
        self._mute = self._menu.addAction("", self.toggle_mute)
        self._menu.addSeparator()
        self._quit = self._menu.addAction("Quit Somi", self.quit)
        self._tray = QSystemTrayIcon(self)
        self._tray.setContextMenu(self._menu)
        self._tray.activated.connect(self._tray_activated)
        self._panel.pause.clicked.connect(self.toggle_listening)
        self._panel.mute.clicked.connect(self.toggle_mute)
        self._panel.quit.clicked.connect(self.quit)
        self.activate.connect(self.open_panel, Qt.ConnectionType.QueuedConnection)
        self._app.aboutToQuit.connect(self._tray.hide)
        self._render()
        self._tray.show()

    @Slot()
    def open_panel(self):
        self._panel.showNormal()
        self._panel.raise_()
        self._panel.activateWindow()

    def _tray_activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.open_panel()

    @Slot(object, str)
    def update(self, state, feedback):
        previous = self._state
        changed = previous != state or self._feedback != feedback
        self._state, self._feedback = state, feedback
        if self._quitting and (state is None or state["instance"] != self._quitting):
            self._app.quit()
            return
        if changed:
            self._render()
        if not QSystemTrayIcon.isSystemTrayAvailable() and not self._panel.isVisible():
            self.open_panel()
        if previous and state and previous["instance"] == state["instance"]:
            if state["activation"] > previous["activation"]:
                self.open_panel()

    @Slot(str, bool)
    def completed(self, op, success):
        self._pending = None
        if op == "quit" and success and self._state is not None:
            self._quitting = self._state["instance"]
        self._render()

    def toggle_listening(self):
        op = "start" if self._state is None else "resume" if self._state["pause_requested"] else "pause"
        self._send(op)

    def toggle_mute(self):
        if self._state is not None:
            self._send("unmute" if self._state["muted"] else "mute")

    def quit(self):
        if self._state is not None:
            self._send("quit")
        elif self._can_quit():
            self._app.quit()

    def _can_quit(self):
        return (not self._pending and not self._quitting
                and self._feedback not in ("Connecting to core", "Starting core"))

    def _send(self, op):
        if self._pending or self._quitting:
            return
        self._pending = op
        self._render()
        self.command.emit(op)

    def _render(self):
        state = self._state
        if state is None:
            status = self._feedback if self._feedback in ("Starting core", "Connecting to core") else "Core disconnected"
            accent = SILVER
        else:
            status, accent = _PHASES.get(state["phase"], ("Core connected", CYAN))
            if state["pause_requested"] and state["phase"] in ("starting", "waiting", "listening", "thinking"):
                status, accent = "Pausing listening", SILVER
        muted = bool(state and state["muted"])
        pause = ("Start Somi" if state is None else
                 "Resume listening" if state["pause_requested"] else "Pause listening")
        mute = "Unmute speech" if muted else "Mute speech"
        ready = not self._pending and not self._quitting and (
            state["phase"] not in ("starting", "stopping") if state else
            status == "Core disconnected"
        )
        if self._accent != accent:
            self._accent = accent
            self._tray.setIcon(self._icons[accent])
            self._panel.orbit.set_accent(accent)
        self._tray.setToolTip(f"Somi · {status}" + (" · Speech muted" if muted else ""))
        self._status.setText(status + (" · Speech muted" if muted else ""))
        self._panel.status.setText(status + (" · Speech muted" if muted else ""))
        self._panel.feedback.setText(self._feedback)
        show_feedback = bool(self._feedback and self._feedback != status)
        self._panel.orbit.setFixedHeight(116 if show_feedback else 146)
        self._panel.feedback.setVisible(show_feedback)
        for buttons, label, enabled in (
            ((self._pause, self._panel.pause), pause, bool(ready)),
            ((self._mute, self._panel.mute), mute, bool(ready and state)),
            ((self._quit, self._panel.quit), "Quit Somi", self._can_quit()),
        ):
            for button in buttons:
                button.setText(label)
                button.setEnabled(enabled)


def run_tray():
    app = QApplication([sys.argv[0]])
    app.setApplicationName("Somi")
    app.setQuitOnLastWindowClosed(False)
    name, user = endpoint()
    address = name + ".desktop", user
    controller = None

    def activate(message):
        if message != {"op": "activate"}:
            raise ValueError("Invalid desktop command.")
        controller.activate.emit()
        return {"ok": True}

    try:
        try:
            server = PipeServer(activate, address)
        except InstanceActive:
            request({"op": "activate"}, address=address)
            return 0
    except _CONNECTION_ERRORS:
        QMessageBox.critical(None, "Somi", "Couldn’t contact the local Somi tray.")
        return 1

    controller = TrayController(app)
    thread = QThread(app)
    client = CoreClient()
    client.moveToThread(thread)
    thread.started.connect(client.start)
    thread.finished.connect(client.deleteLater)
    controller.command.connect(client.send)
    client.updated.connect(controller.update)
    client.completed.connect(controller.completed)
    with server:
        controller.open_panel()
        thread.start()
        try:
            return app.exec()
        finally:
            thread.quit()
            thread.wait()
