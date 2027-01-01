import importlib.util
import os
import sys
import unittest
from unittest.mock import patch

from somi.lifecycle import Lifecycle


@unittest.skipUnless(sys.platform == "win32" and importlib.util.find_spec("PySide6"),
                     "Windows desktop extra required")
class TrayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        from somi import tray

        cls.tray = tray
        with patch.dict(os.environ, {"QT_QPA_PLATFORM": "offscreen"}):
            cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.control = Lifecycle()
        self.control.phase("waiting")
        self.view = self.tray.TrayController(self.app)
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
        with patch.object(self.view, "open_panel") as opened, patch.object(
            self.tray.QSystemTrayIcon, "isSystemTrayAvailable", return_value=True
        ):
            self.show_state("activate")
        opened.assert_called_once_with()

    def test_open_somi_menu_action_reopens_the_status_panel(self):
        self.show_state()
        self.view._panel.hide()
        action = next(action for action in self.view._menu.actions() if action.text() == "Open Somi")
        action.trigger()
        self.assertTrue(self.view._panel.isVisible())

    def test_panel_renders_as_a_circle_with_transparent_corners(self):
        self.show_state()
        image = self.view._panel.grab().toImage()
        self.assertEqual(image.width(), image.height())
        last = image.width() - 1
        for x, y in ((0, 0), (0, last), (last, 0), (last, last)):
            self.assertEqual(image.pixelColor(x, y).alpha(), 0)
        self.assertEqual(image.pixelColor(last // 2, last // 2).alpha(), 255)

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
