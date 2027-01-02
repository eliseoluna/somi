"""Windows tray and status controls for the existing headless core."""

from pathlib import Path
import subprocess
import sys
from time import monotonic

from PySide6.QtCore import (QEasingCurve, QObject, Property, QRect, QSize,
                            QThread, QTimer, Qt, QUrl, QVariantAnimation, Signal, Slot)
from PySide6.QtGui import QPainter
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow
from PySide6.QtWidgets import (QApplication, QDialog, QFrame, QHBoxLayout, QLabel,
                               QMenu, QMessageBox, QSystemTrayIcon, QToolButton,
                               QVBoxLayout)
from pywintypes import error

from somi.desktop_activity import DesktopActivity, read_memory
from somi.desktop_settings import DesktopSettings
from somi.desktop_tools import DesktopTools, ToolsWorker
from somi.tray_theme import (CYAN, LAVENDER, LIME, MAGENTA, MENU_STYLE, PANEL_STYLE, QUICK_PANEL_SIZE,
                             SILVER, OrbitArt, TrayArtwork, control_icon, quick_panel_surface, somi_icon)
from somi.windows_ipc import InstanceActive, PipeServer, endpoint, request


_CONNECTION_ERRORS = (OSError, ValueError, error)
HOME_SIZE = 468
SETTINGS_SIZE = 700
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
_TIMING_LABELS = {
    "capture_ms": "Capture",
    "transcription_ms": "Transcription",
    "first_token_ms": "First text",
    "first_synthesis_ms": "First synthesis",
    "playback_dispatch_ms": "Capture to playback",
    "elapsed_ms": "Total turn",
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
    activity_updated = Signal(int, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._process = None
        self._startup_deadline = 0
        self._connected = False
        self._feedback = ""
        self._activity = ""
        self._activity_revision = 0
        self._latest_state = None
        self._diagnostic_cursor = None
        self._diagnostic_phases = []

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
            self._latest_state = None
            self._poll_activity()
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
            self._latest_state = state
            self.updated.emit(state, self._feedback)
            self._poll_activity()

    @Slot(int, str)
    def select_activity(self, revision, mode):
        self._activity, self._activity_revision = mode, revision
        self._diagnostic_cursor = None
        self._diagnostic_phases.clear()
        if mode == "memory":
            self.activity_updated.emit(revision, read_memory())
        else:
            self._poll_activity()

    def _poll_activity(self):
        if self._activity not in ("conversation", "developer"):
            return
        conversation = self._activity == "conversation"
        if self._latest_state is None:
            self._diagnostic_cursor = None
            self._diagnostic_phases.clear()
            data = {"conversationMessage" if conversation else "developerMessage": "Core disconnected."}
        else:
            try:
                if conversation:
                    data = {"conversation": request({"op": "conversation"}, timeout=.12)["turns"]}
                else:
                    data = self._read_diagnostics()
            except (*_CONNECTION_ERRORS, KeyError, TypeError):
                data = {"conversationMessage" if conversation else "developerMessage":
                        "This view couldn’t read the core. It will retry while open."}
        self.activity_updated.emit(self._activity_revision, data)

    def _read_diagnostics(self):
        state = self._latest_state
        instance = state["instance"]
        if self._diagnostic_cursor is None or self._diagnostic_cursor[0] != instance:
            self._diagnostic_cursor = instance, state["revision"]
            self._diagnostic_phases.clear()
            self._append_phase(state)
        _, revision = self._diagnostic_cursor
        reply = request({"op": "diagnostics", "instance": instance, "after": revision}, timeout=.12)
        confirmed = reply["state"]
        self._diagnostic_cursor = confirmed["instance"], confirmed["revision"]
        if reply["reset"]:
            self._diagnostic_phases.clear()
        for event in [*reply["events"], confirmed]:
            self._append_phase(event)
        timings = [{"label": label, "value": f"{reply['timings'][key]} ms"}
                   for key, label in _TIMING_LABELS.items() if key in reply["timings"]]
        return {"diagnostics": [*timings, *self._diagnostic_phases]}

    def _append_phase(self, state):
        phase, _ = _PHASES.get(state["phase"], ("Core connected", CYAN))
        value = phase + (" · Speech muted" if state["muted"] else "")
        if not self._diagnostic_phases or self._diagnostic_phases[0]["value"] != value:
            self._diagnostic_phases.insert(0, {"label": "Core state", "value": value})
            del self._diagnostic_phases[12:]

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
        self.setFixedSize(QUICK_PANEL_SIZE, QUICK_PANEL_SIZE)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setStyleSheet(PANEL_STYLE)

        self.orbit = OrbitArt()
        self.orbit.setFixedHeight(65)
        brand = QLabel("Somi", objectName="brand")
        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pill = QFrame(objectName="statusPill")
        pill.setFixedWidth(146)
        self.status = QLabel()
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status.setWordWrap(True)
        pill_layout = QHBoxLayout(pill)
        pill_layout.setContentsMargins(7, 3, 7, 3)
        pill_layout.addWidget(self.status)

        self.pause = QToolButton()
        self.mute = QToolButton()
        self.quit = QToolButton()
        actions = QHBoxLayout()
        actions.setSpacing(3)
        for button, glyph in ((self.pause, "microphone"), (self.mute, "speaker"), (self.quit, "power")):
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            button.setIcon(control_icon(glyph))
            button.setIconSize(QSize(34, 34))
            button.setFixedSize(44, 38)
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            actions.addWidget(button, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 12, 28, 12)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.setSpacing(2)
        layout.addWidget(self.orbit)
        layout.addWidget(brand)
        layout.addWidget(pill, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(3)
        layout.addLayout(actions)

        self.dismiss = QToolButton(self, objectName="dismiss", text="×")
        self.dismiss.setAccessibleName("Close status panel")
        self.dismiss.setToolTip("Close status panel")
        self.dismiss.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.dismiss.setFixedSize(19, 19)
        self.dismiss.move(145, 18)
        self.dismiss.clicked.connect(self.close)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        quick_panel_surface(painter)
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
    view_changed = Signal()
    circleResizeProgress = Signal(float)

    statusText = Property(str, lambda self: self._status_text, notify=view_changed)
    accent = Property(str, lambda self: self._accent, notify=view_changed)
    speechMuted = Property(bool, lambda self: bool(self._state and self._state["muted"]), notify=view_changed)
    feedback = Property(str, lambda self: self._feedback, notify=view_changed)
    listeningLabel = Property(str, lambda self: self._pause.text(), notify=view_changed)
    muteLabel = Property(str, lambda self: self._mute.text(), notify=view_changed)
    listeningEnabled = Property(bool, lambda self: self._pause.isEnabled(), notify=view_changed)
    muteEnabled = Property(bool, lambda self: self._mute.isEnabled(), notify=view_changed)
    quitEnabled = Property(bool, lambda self: self._quit.isEnabled(), notify=view_changed)

    def __init__(self, app):
        super().__init__(app)
        self._app = app
        self._state = None
        self._pending = None
        self._quitting = None
        self._feedback = "Connecting to core"
        self._accent = None
        self._icons = {accent: somi_icon(accent) for accent in {accent for _, accent in _PHASES.values()}}
        self._panel = StatusPanel(self.quitSomi)
        self._panel.setWindowIcon(self._icons[CYAN])
        self._menu = QMenu(self._panel)
        self._menu.setStyleSheet(MENU_STYLE)
        self._status = self._menu.addAction("")
        self._status.setEnabled(False)
        self._menu.addSeparator()
        self._menu.addAction("Open Somi", self.open_window)
        self._menu.addAction("Quick controls", self.open_panel)
        self._pause = self._menu.addAction("", self.toggleListening)
        self._mute = self._menu.addAction("", self.toggleMute)
        self._menu.addSeparator()
        self._quit = self._menu.addAction("Quit Somi", self.quitSomi)
        self._tray = QSystemTrayIcon(self)
        self._tray.setContextMenu(self._menu)
        self._tray.activated.connect(self._tray_activated)
        self._panel.pause.clicked.connect(self.toggleListening)
        self._panel.mute.clicked.connect(self.toggleMute)
        self._panel.quit.clicked.connect(self.quitSomi)
        self.activate.connect(self.open_window, Qt.ConnectionType.QueuedConnection)
        self._app.aboutToQuit.connect(self._tray.hide)
        self._render()
        self._engine = QQmlApplicationEngine(self)
        self._engine.addImageProvider("tray", TrayArtwork())
        self._preferences = DesktopSettings(self._engine)
        self.activity = DesktopActivity(self._engine)
        self.tools = DesktopTools(self._engine)
        self._engine.setInitialProperties({
            "desktop": self, "preferences": self._preferences, "activity": self.activity,
            "tools": self.tools, "homeSize": HOME_SIZE,
        })
        self._engine.load(QUrl.fromLocalFile(str(Path(__file__).with_name("qml") / "Main.qml")))
        roots = self._engine.rootObjects()
        if not roots or not isinstance(roots[0], QQuickWindow):
            raise RuntimeError("Couldn’t load the Somi desktop window.")
        self._window = roots[0]
        self._window.setIcon(self._icons[CYAN])
        self._circle_animation = QVariantAnimation(self)
        self._circle_animation.setDuration(240)
        self._circle_animation.setStartValue(0.0)
        self._circle_animation.setEndValue(1.0)
        self._circle_animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._circle_animation.valueChanged.connect(self._animate_circle)
        self._circle_animation.finished.connect(self._finish_circle_resize)
        self._tray.show()

    @Slot()
    def open_window(self):
        if self._window.windowState() == Qt.WindowState.WindowMinimized:
            self._window.showNormal()
        else:
            self._window.show()
        self._window.raise_()
        self._window.requestActivate()

    @Slot()
    def open_panel(self):
        self._panel.showNormal()
        self._panel.raise_()
        self._panel.activateWindow()
        self._panel.setFocus()

    def _tray_activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.open_window()

    @Slot(result=bool)
    def trayAvailable(self):
        return QSystemTrayIcon.isSystemTrayAvailable()

    def _settings_limit(self):
        area = self._window.screen().availableGeometry()
        limit = min(area.width(), area.height())
        return max(min(HOME_SIZE, limit), limit - 24)

    @Slot(result=bool)
    def canExpandSettings(self):
        return self._settings_limit() > SETTINGS_SIZE

    @Slot(bool, bool, bool)
    def resizeForPage(self, settings_open, expanded, animated):
        window = self._window
        self._circle_animation.stop()
        current = window.geometry()
        available = window.screen().availableGeometry()
        if settings_open:
            fit = self._settings_limit()
            diameter = fit if expanded else min(SETTINGS_SIZE, fit)
        else:
            diameter = HOME_SIZE

        size = QSize(diameter, diameter)
        geometry = QRect(current.topLeft(), size)
        geometry.moveCenter(current.center())
        x = max(available.left(), min(geometry.x(), available.right() + 1 - size.width()))
        y = max(available.top(), min(geometry.y(), available.bottom() + 1 - size.height()))
        self._circle_start = current
        self._circle_target = QRect(x, y, diameter, diameter)
        window.setMinimumSize(QSize(1, 1))
        window.setMaximumSize(current.size().expandedTo(size))
        if animated and self._circle_target != current:
            self._circle_animation.start()
        else:
            self._finish_circle_resize()

    def _animate_circle(self, fraction):
        start, target = self._circle_start, self._circle_target
        x = round(start.x() + (target.x() - start.x()) * fraction)
        y = round(start.y() + (target.y() - start.y()) * fraction)
        diameter = round(start.width() + (target.width() - start.width()) * fraction)
        self._window.setGeometry(x, y, diameter, diameter)
        animation = self._circle_animation
        self.circleResizeProgress.emit(min(0.99, animation.currentTime() / animation.duration()))

    def _finish_circle_resize(self):
        size = self._circle_target.size()
        self._window.setGeometry(self._circle_target)
        self._window.setMinimumSize(size)
        self._window.setMaximumSize(size)
        self.circleResizeProgress.emit(1.0)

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
        tray_missing = not self.trayAvailable() and not self._window.isVisible()
        activated = (previous and state and previous["instance"] == state["instance"]
                     and state["activation"] > previous["activation"])
        if tray_missing or activated:
            self.open_window()

    @Slot(str, bool)
    def completed(self, op, success):
        self._pending = None
        if op == "quit" and success and self._state is not None:
            self._quitting = self._state["instance"]
        self._render()

    @Slot()
    def toggleListening(self):
        op = "start" if self._state is None else "resume" if self._state["pause_requested"] else "pause"
        self._send(op)

    @Slot()
    def toggleMute(self):
        if self._state is not None:
            self._send("unmute" if self._state["muted"] else "mute")

    @Slot()
    def quitSomi(self):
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
        self._status_text = status
        self._tray.setToolTip(f"Somi · {status}" + (" · Speech muted" if muted else ""))
        self._status.setText(status + (" · Speech muted" if muted else ""))
        self._panel.status.setText(status + (" · Speech muted" if muted else ""))
        self._panel.status.setToolTip(self._feedback if self._feedback != status else "")
        for buttons, label, enabled in (
            ((self._pause, self._panel.pause), pause, bool(ready)),
            ((self._mute, self._panel.mute), mute, bool(ready and state)),
            ((self._quit, self._panel.quit), "Quit Somi", self._can_quit()),
        ):
            for button in buttons:
                button.setText(label)
                button.setEnabled(enabled)
                if isinstance(button, QToolButton):
                    button.setToolTip(label)
                    button.setAccessibleName(label)
        self.view_changed.emit()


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
        if controller is not None:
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

    with server:
        try:
            controller = TrayController(app)
        except RuntimeError as exc:
            QMessageBox.critical(None, "Somi", str(exc))
            return 1
        thread = QThread(app)
        client = CoreClient()
        client.moveToThread(thread)
        thread.started.connect(client.start)
        thread.finished.connect(client.deleteLater)
        controller.command.connect(client.send)
        controller.activity.requested.connect(client.select_activity)
        client.activity_updated.connect(controller.activity.update)
        tools_thread = QThread(app)
        tools_worker = ToolsWorker(request)
        tools_worker.moveToThread(tools_thread)
        tools_thread.finished.connect(tools_worker.deleteLater)
        controller.tools.requested.connect(tools_worker.run)
        tools_worker.completed.connect(controller.tools.update)
        client.updated.connect(controller.update)
        client.completed.connect(controller.completed)
        controller.open_window()
        thread.start()
        tools_thread.start()
        try:
            return app.exec()
        finally:
            controller.tools.stop()
            tools_thread.quit()
            thread.quit()
            thread.wait()
            tools_thread.wait()
