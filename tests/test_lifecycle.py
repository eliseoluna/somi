from contextlib import nullcontext
import json
from pathlib import Path
import sys
import tempfile
from threading import Event, Thread
import unittest
from unittest.mock import Mock, patch

from somi import launch, main, play
from somi.lifecycle import Lifecycle, TurnCancelled
from somi.reminders import Reminders


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.control = Lifecycle()

    def command(self, op):
        return self.control.request({"op": op})["state"]

    def test_state_changes_and_reconnection(self):
        initial = self.command("status")
        self.command("activate")
        self.control.phase("waiting")
        requested = self.command("pause")
        self.assertTrue(requested["pause_requested"])
        self.assertEqual(requested["phase"], "waiting")
        self.assertFalse(self.control.begin())
        self.command("mute")
        self.command("resume")
        self.assertTrue(self.control.begin())

        cursor = {"op": "events", "instance": initial["instance"], "after": initial["revision"]}
        changes = self.control.request(cursor)
        self.assertEqual([item["revision"] for item in changes["events"]], list(range(1, 7)))
        self.assertEqual(changes["state"]["activation"], 1)
        self.assertTrue(changes["state"]["muted"])
        self.assertFalse(changes["state"]["pause_requested"])
        replacement = Lifecycle().request(cursor)
        self.assertTrue(replacement["reset"])
        self.assertEqual(replacement["events"], [])

    def test_expired_event_cursor_and_invalid_commands(self):
        first = self.command("status")
        for _ in range(30):
            self.command("activate")
        reply = self.control.request({"op": "events", "instance": first["instance"], "after": 0})
        self.assertTrue(reply["reset"])
        self.assertEqual(reply["events"], [])
        for invalid in ({"op": "set-key"}, {"op": "quit", "args": []}, {"op": ["quit"]},
                        {"op": "events", "instance": first["instance"], "after": True}):
            with self.assertRaises(ValueError):
                self.control.request(invalid)
        self.assertFalse(self.control.stopping)

    def test_pause_then_resume_still_cancels_the_old_turn(self):
        self.command("pause")
        self.command("resume")
        with self.assertRaises(TurnCancelled):
            self.control.check()
        self.assertTrue(self.control.begin())
        self.control.check()

    def test_conversation_reply_is_bounded_and_stays_out_of_status_and_diagnostics(self):
        for index in range(6):
            self.control.record_conversation(f"synthetic {index} " + "😀" * 500, "😺" * 500)
        reply = self.control.request({"op": "conversation"})
        self.assertEqual(len(reply["turns"]), 5)
        self.assertTrue(reply["turns"][0]["question"].startswith("synthetic 5"))
        self.assertTrue(reply["turns"][0]["answer"].endswith("…"))
        self.assertLessEqual(len(json.dumps(reply, separators=(",", ":"))), 8192)
        status = self.command("status")
        self.control.record_timings({"elapsed_ms": 53, "unrelated": "synthetic", "capture_ms": True})
        diagnostics = self.control.request(
            {"op": "diagnostics", "instance": status["instance"], "after": status["revision"]}
        )
        self.assertEqual(diagnostics["timings"], {"elapsed_ms": 53})
        self.assertNotIn("synthetic", str(diagnostics))
        self.assertNotIn("turns", status)
        self.command("pause")
        self.control.record_conversation("cancelled", "reply")
        self.assertEqual(self.control.request({"op": "conversation"}), reply)

    def test_pause_acknowledges_after_microphone_closes_and_quit_unwinds(self):
        self.enterContext(patch.object(main, "get_tts_backend"))
        self.enterContext(patch.object(main, "configure_input"))
        self.enterContext(patch.object(main.settings, "get", return_value="5"))
        mic = self.enterContext(patch.object(main, "microphone"))

        def wake(*, check_due, **_):
            self.command("pause")
            check_due()

        def while_paused(_):
            self.assertEqual(self.command("status")["phase"], "paused")
            mic.return_value.__exit__.assert_called_once()
            self.command("quit")

        with patch.object(main, "listen_for_wake_word", side_effect=wake), \
                patch.object(self.control, "wait", side_effect=while_paused):
            main.main(control=self.control)
        self.assertEqual(self.command("status")["phase"], "stopping")
        mic.assert_called_once()

    def test_quit_unwinds_waiting_for_a_response_without_playback(self):
        reading = Event()
        release = Event()
        tts = Mock()

        def blocked_reply():
            reading.set()
            release.wait(3)
            yield "Finished."

        def quit_when_started():
            if reading.wait(2):
                self.command("quit")

        client = Thread(target=quit_when_started)
        client.start()
        self.addCleanup(client.join, 3)
        self.addCleanup(release.set)
        with (
            patch.object(main, "record_until_silence", return_value=Mock(size=1)),
            patch.object(main, "transcribe", return_value="question"),
            patch.object(main, "stream_chat", return_value=nullcontext(blocked_reply())),
            patch.object(main, "monitor_response", return_value=nullcontext(None)),
            patch.object(main, "play") as play,
        ):
            with self.assertRaises(TurnCancelled):
                main.run_turn(tts, control=self.control)
        play.assert_not_called()
        tts.synthesize.assert_not_called()

    def test_muted_reminder_stays_queued_and_plays_while_paused_when_unmuted(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        reminders = Reminders(root / "reminders.sqlite3", clock=lambda: 500)
        reminders.schedule.add("timer", "test", 500)
        tts = Mock()
        tts.synthesize.return_value = (b"voice", 24000)
        with patch.object(main, "play") as play:
            self.command("mute")
            self.command("pause")
            self.assertFalse(self.control.begin())
            main._deliver(tts, reminders, self.control)
            play.assert_not_called()
            self.assertEqual(len(reminders.schedule.upcoming()), 1)
            self.command("unmute")
            main._deliver(tts, reminders, self.control)
        play.assert_called_once()
        self.assertEqual(reminders.schedule.upcoming(), [])

    def test_muting_aborts_active_playback(self):
        stream = Mock(active=True)
        with (
            patch.object(play.sf, "read", return_value=(Mock(size=1), 24000)),
            patch.object(play, "_device_sample_rate", return_value=24000),
            patch.object(play.sd, "play", side_effect=lambda *_args, **_kw: self.command("mute")),
            patch.object(play.sd, "get_stream", return_value=stream),
            patch.object(play.sd, "stop") as stop,
        ):
            main._controlled_play(self.control)(b"voice", 24000)
        stream.abort.assert_called_once()
        stop.assert_called_once()


@unittest.skipUnless(sys.platform == "win32", "Windows launcher only")
class WindowsLaunchTests(unittest.TestCase):
    def test_busy_pipe_is_an_existing_instance(self):
        from pywintypes import error
        from somi import windows_ipc
        from winerror import ERROR_PIPE_BUSY

        with (
            patch.object(windows_ipc, "_security"),
            patch.object(windows_ipc.win32pipe, "CreateNamedPipe",
                         side_effect=error(ERROR_PIPE_BUSY, "CreateNamedPipe", "busy")),
            self.assertRaises(windows_ipc.InstanceActive),
        ):
            windows_ipc.PipeServer(Lifecycle().request, ("test-pipe", None))

    def test_second_launch_activates_before_core_setup(self):
        from somi import windows_ipc

        with (
            patch("sys.argv", ["somi"]),
            patch("builtins.print"),
            patch.object(windows_ipc, "PipeServer", side_effect=windows_ipc.InstanceActive),
            patch.object(windows_ipc, "request", return_value={"state": {"phase": "waiting"}}) as send,
            patch.object(launch, "run_core") as run,
        ):
            launch.main()
        send.assert_called_once_with({"op": "activate"})
        run.assert_not_called()

    def test_watcher_resubscribes_after_disconnect_and_restart(self):
        old, new = Lifecycle(), Lifecycle()
        send = Mock(side_effect=[old.request({"op": "status"}), TimeoutError(),
                                 new.request({"op": "status"})])
        with patch("builtins.print") as output, patch.object(
            launch, "sleep", side_effect=[None, None, KeyboardInterrupt]
        ):
            launch.watch_core(send, (OSError,))
        self.assertEqual(send.call_args_list[1].args[0]["op"], "events")
        self.assertEqual(send.call_args_list[2].args[0], {"op": "status"})
        self.assertIn('"connected": false', output.call_args_list[1].args[0])
        self.assertIn(new.request({"op": "status"})["state"]["instance"], output.call_args.args[0])
