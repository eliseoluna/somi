import importlib.util
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import time
import tomllib
import unittest
from unittest.mock import patch

from somi.lifecycle import Lifecycle
from somi.archive import Archive
from somi.reminders import Reminders


@unittest.skipUnless(sys.platform == "win32" and importlib.util.find_spec("PySide6"),
                     "Windows desktop extra required")
class TrayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        from somi import tray

        cls.tray = tray
        with patch.dict(os.environ, {"QT_QPA_PLATFORM": os.getenv("QT_QPA_PLATFORM", "offscreen")}):
            cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.control = Lifecycle()
        self.control.phase("waiting")
        folder = self.enterContext(TemporaryDirectory())
        self.config = Path(folder) / "config.toml"
        self.enterContext(patch.dict(os.environ, {"SOMI_CONFIG": str(self.config)}))
        self.view = self.tray.TrayController(self.app)
        self.addCleanup(self.view._window.hide)
        self.addCleanup(self.view._panel.hide)
        self.addCleanup(self.view._tray.hide)
        self.addCleanup(self.view.deleteLater)
        self.commands = []
        self.view.command.connect(self.commands.append)

    def show_state(self, op="status"):
        self.view.update(self.control.request({"op": op})["state"], "")

    def test_pause_and_mute_follow_confirmed_core_state(self):
        self.show_state()
        self.view._panel.pause.click()
        self.assertEqual(self.commands, ["pause"])
        self.assertEqual(self.view._panel.pause.text(), "Pause listening")
        self.assertFalse(self.view._panel.pause.isEnabled())
        self.show_state("pause")
        self.view.completed("pause", True)
        self.assertEqual(self.view._panel.pause.text(), "Resume listening")
        self.assertEqual(self.view._panel.status.text(), "Pausing listening")
        self.control.begin()
        self.show_state()
        self.view._panel.mute.click()
        self.assertEqual(self.commands, ["pause", "mute"])
        self.show_state("mute")
        self.view.completed("mute", True)
        self.assertEqual(self.view._panel.status.text(), "Listening paused · Speech muted")
        self.assertEqual(self.view._mute.text(), "Unmute speech")

    def test_disconnected_panel_can_start_core_and_disables_mute(self):
        self.view.update(None, "")
        self.assertEqual(self.view._panel.status.text(), "Core disconnected")
        self.assertFalse(self.view._mute.isEnabled())
        self.view._panel.pause.click()
        self.assertEqual(self.commands, ["start"])
        self.view.update(None, "Starting core")
        self.view.completed("start", True)
        self.assertFalse(self.view._pause.isEnabled())

    def test_quit_waits_for_the_core_to_disconnect(self):
        self.show_state()
        with patch.object(self.app, "quit") as quit_app:
            self.view._panel.quit.click()
            self.assertEqual(self.commands, ["quit"])
            self.show_state("quit")
            self.view.completed("quit", True)
            quit_app.assert_not_called()
            self.view.update(None, "")
        quit_app.assert_called_once_with()

    def test_activation_event_opens_somi(self):
        self.show_state()
        with patch.object(self.view, "open_window") as opened, patch.object(
            self.tray.QSystemTrayIcon, "isSystemTrayAvailable", return_value=True
        ):
            self.show_state("activate")
        opened.assert_called_once_with()

    def test_main_window_closes_to_tray_and_reopens_in_place(self):
        self.show_state()
        window = self.view._window
        self.view.open_window()
        with patch.object(self.tray.QSystemTrayIcon, "isSystemTrayAvailable", return_value=True):
            self.assertTrue(window.close())
        self.assertFalse(window.isVisible())
        self.assertEqual(self.commands, [])
        action = next(action for action in self.view._menu.actions() if action.text() == "Open Somi")
        action.trigger()
        self.assertTrue(window.isVisible())
        self.assertIs(self.view._window, window)

    def test_main_window_stays_accessible_without_tray(self):
        with patch.object(self.tray.QSystemTrayIcon, "isSystemTrayAvailable", return_value=False):
            self.show_state()
            window = self.view._window
            self.assertTrue(window.isVisible())
            self.qml_click(self.qml_item("settingsTab"))
            self.assertTrue(window.property("changingPage"))
            self.assertFalse(window.close())
            self.assertTrue(window.isVisible())
            self.assertFalse(window.property("changingPage"))
            self.assertEqual(self.commands, [])
            self.qml_click(self.qml_item("quitButton"))
            self.assertEqual(self.commands, ["quit"])

    def qml_item(self, name):
        from PySide6.QtQuick import QQuickItem

        items = [self.view._window.contentItem()]
        while items:
            item = items.pop()
            if item.objectName() == name:
                return item
            items.extend(item.childItems())
        self.fail(f"Missing QML item {name}")

    def qml_click(self, button):
        from PySide6.QtCore import QMetaObject

        self.assertTrue(QMetaObject.invokeMethod(button, "click"))

    def resize_frames(self, button_name):
        from PySide6.QtCore import QEventLoop, QTimer

        loop = QEventLoop()
        deadline = QTimer()
        deadline.setSingleShot(True)
        deadline.timeout.connect(loop.quit)
        frames = []

        def sample(progress):
            frames.append((progress, self.view._window.size()))
            if progress == 1.0:
                loop.quit()

        self.view.circleResizeProgress.connect(sample)
        try:
            self.qml_click(self.qml_item(button_name))
            if not frames or frames[-1][0] != 1.0:
                deadline.start(2000)
                loop.exec()
        finally:
            deadline.stop()
            self.view.circleResizeProgress.disconnect(sample)
        self.assertTrue(frames and frames[-1][0] == 1.0)
        self.assertTrue(all(size.width() == size.height() for _, size in frames))
        return [size.width() for _, size in frames]

    def test_main_window_controls_use_confirmed_core_state(self):
        self.show_state()
        button = self.qml_item("listeningButton")
        self.assertEqual(button.property("text"), "Pause listening")
        self.qml_click(button)
        self.assertEqual(self.commands, ["pause"])
        self.assertFalse(button.isEnabled())
        self.show_state("pause")
        self.view.completed("pause", True)
        self.assertEqual(button.property("text"), "Resume listening")
        self.assertTrue(button.isEnabled())

    def test_qml_settings_edit_save_and_reload(self):
        from PySide6.QtCore import QMetaObject

        self.qml_click(self.qml_item("settingsTab"))
        entry = self.qml_item("stt.language")
        entry.setProperty("text", "auto")
        self.assertTrue(QMetaObject.invokeMethod(entry, "textEdited"))
        save = self.qml_item("saveSettingsButton")
        self.assertTrue(save.isEnabled())
        self.qml_click(save)
        self.assertEqual(tomllib.loads(self.config.read_text(encoding="utf-8")), {"stt": {"language": "auto"}})
        self.config.write_text('[stt]\nlanguage = "en"\n', encoding="utf-8")
        self.qml_click(self.qml_item("reloadSettingsButton"))
        self.assertEqual(entry.property("text"), "en")

    def test_main_window_switches_between_two_circle_sizes(self):
        window = self.view._window
        self.view.open_window()
        home_size = window.size()
        self.assertEqual(home_size.width(), home_size.height())
        self.assertEqual(window.minimumSize(), window.maximumSize())
        growing = self.resize_frames("settingsTab")
        settings_size = window.size()
        self.assertTrue(any(home_size.width() < width < settings_size.width() for width in growing))
        self.assertEqual(settings_size.width(), settings_size.height())
        self.assertEqual(window.minimumSize(), window.maximumSize())
        if self.qml_item("resizeCircleButton").isVisible():
            self.resize_frames("resizeCircleButton")
            self.assertGreater(window.width(), settings_size.width())
            self.assertEqual(window.width(), window.height())
            self.resize_frames("resizeCircleButton")
            self.assertEqual(window.size(), settings_size)
        shrinking = self.resize_frames("homeTab")
        self.assertTrue(any(home_size.width() < width < settings_size.width() for width in shrinking))
        self.assertEqual(window.size(), home_size)
        self.resize_frames("settingsTab")
        self.assertEqual(window.size(), settings_size)

    def test_activity_views_use_local_data_and_developer_requires_opt_in(self):
        root = self.config.parent
        self.config.write_text("[history]\nretention_days = 7\n", encoding="utf-8")
        (root / "facts.toml").write_text('example = "synthetic fact"\n', encoding="utf-8")
        Archive(root / "history.sqlite3", 7).append("saved question", "saved answer", int(time()))
        self.control.record_conversation("live question", "<b>literal response</b>",
                                         sources=("https://example.org/about",))
        self.control.record_timings({"elapsed_ms": 65})
        client = self.tray.CoreClient()
        model = self.view.activity
        model.requested.connect(client.select_activity)
        client.activity_updated.connect(model.update)
        with (
            patch("somi.settings.config_dir", return_value=root),
            patch.object(self.tray, "request", side_effect=lambda command, **_: self.control.request(command)) as request,
        ):
            client.poll()
            self.view.open_window()
            self.resize_frames("activityTab")
            self.assertEqual(model.conversation[0]["answer"], "<b>literal response</b>")
            self.assertEqual(self.qml_item("webSourceButton").property("text"), "example.org")
            browser_url = "https://www.google.com/search?q=example"
            self.control.record_conversation("look up example", "Open the results?", browser_url=browser_url)
            client.poll()
            self.app.processEvents()
            self.assertEqual(model.conversation[0]["browserUrl"], browser_url)
            self.assertTrue(self.qml_item("openWebLookupInBrowser").isVisible())
            self.qml_click(self.qml_item("memoryTab"))
            self.assertEqual(model.conversation, [])
            self.assertEqual(model.savedTurns[0]["question"], "saved question")
            self.assertEqual(model.facts, [{"name": "example", "value": "synthetic fact"}])
            self.qml_click(self.qml_item("developerTab"))
            self.assertFalse(model.developerEnabled)
            self.assertNotIn("diagnostics", [call.args[0]["op"] for call in request.call_args_list])
            self.qml_click(self.qml_item("toggleDeveloperButton"))
            self.assertTrue(model.developerEnabled)
            self.assertIn({"label": "Total turn", "value": "65 ms"}, model.diagnostics)
            self.assertNotIn("literal response", str(model.diagnostics))
            self.resize_frames("homeTab")
            self.assertFalse(model.developerEnabled)
            self.assertEqual(model.diagnostics, [])

    def test_tools_can_add_and_confirm_cancelling_a_timer(self):
        self.control.set_reminders(Reminders(self.config.parent / "reminders.sqlite3"))
        worker = self.tray.ToolsWorker(lambda command, **_: self.control.request(command))
        tools = self.view.tools
        tools.requested.connect(worker.run)
        worker.completed.connect(tools.update)
        self.view._preferences.edit("desktop.left_pin", "reminders")
        self.view._preferences.save()
        self.show_state()
        self.view.open_window()
        self.resize_frames("leftToolPin")
        self.assertEqual(tools.section, "reminders")
        self.qml_click(self.qml_item("selectTimerButton"))
        self.qml_item("reminderWhen").setProperty("text", "10 minutes")
        self.qml_click(self.qml_item("addReminderButton"))
        self.assertEqual(tools.rows[0]["title"], "10 minutes")
        self.qml_click(self.qml_item("cancelReminderButton"))
        self.assertEqual(len(tools.rows), 1)
        self.qml_click(self.qml_item("confirmCancelButton"))
        self.assertEqual(tools.rows, [])
        self.assertEqual(tools.message, "Cancelled.")

    def test_panel_renders_as_a_circle_with_transparent_corners(self):
        self.show_state()
        image = self.view._panel.grab().toImage()
        self.assertEqual(self.view._panel.width(), 210)
        self.assertEqual(image.width(), image.height())
        last = image.width() - 1
        for x, y in ((0, 0), (0, last), (last, 0), (last, last)):
            self.assertEqual(image.pixelColor(x, y).alpha(), 0)
        self.assertEqual(image.pixelColor(last // 2, last // 2).alpha(), 255)

    def test_quick_controls_orbit_runs_only_while_visible(self):
        from PySide6.QtTest import QTest

        self.show_state()
        orbit = self.view._panel.orbit
        self.assertIsNone(orbit.rootObject())
        self.view.open_panel()
        art = orbit.rootObject()
        self.assertTrue(art.property("running"))
        initial = art.property("phase")
        QTest.qWait(120)
        self.assertGreater(art.property("phase"), initial)
        surface = orbit.grabFramebuffer()
        self.assertEqual(surface.pixelColor(1, 1).alpha(), 0)
        self.assertEqual(surface.pixelColor(surface.width() // 2, 1).alpha(), 255)
        self.control.phase("speaking")
        self.show_state()
        self.assertEqual(art.property("accent"), self.view.accent)
        self.view._panel.hide()
        self.assertFalse(art.property("running"))
        stopped = art.property("phase")
        QTest.qWait(80)
        self.assertEqual(art.property("phase"), stopped)

    def test_dismiss_hides_to_tray_and_requests_quit_when_tray_is_unavailable(self):
        self.show_state()
        self.view.open_panel()
        with patch.object(self.tray.QSystemTrayIcon, "isSystemTrayAvailable", return_value=True):
            self.view._panel.dismiss.click()
        self.assertFalse(self.view._panel.isVisible())
        self.assertEqual(self.commands, [])

        self.view.open_panel()
        with patch.object(self.tray.QSystemTrayIcon, "isSystemTrayAvailable", return_value=False):
            self.view._panel.dismiss.click()
        self.assertTrue(self.view._panel.isVisible())
        self.assertEqual(self.commands, ["quit"])

    def test_client_attaches_to_existing_core_and_stops_timer(self):
        client = self.tray.CoreClient()
        with patch.object(self.tray, "request", side_effect=lambda command, **_: self.control.request(command)), \
                patch.object(self.tray.subprocess, "Popen") as spawn:
            client.start()
            client._timer.stop()
        spawn.assert_not_called()

    def test_client_opens_background_core_with_console_detached(self):
        client = self.tray.CoreClient()
        with patch.object(self.tray, "request", side_effect=TimeoutError), \
                patch.object(self.tray.subprocess, "Popen") as spawn:
            client.send("start")
        self.assertEqual(spawn.call_args.args[0][-1], "--background-core")
        self.assertEqual(spawn.call_args.kwargs["stdin"], self.tray.subprocess.DEVNULL)
