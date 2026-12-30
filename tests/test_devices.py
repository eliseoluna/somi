import unittest
from unittest.mock import Mock, patch

import sounddevice as sd

from somi import devices, main


class DeviceTests(unittest.TestCase):
    def test_stalled_input_never_enters_blocking_read(self):
        stream = Mock(active=True, read_available=0)
        with patch.object(devices.time, "monotonic", side_effect=[1, 4]):
            with self.assertRaises(sd.PortAudioError):
                devices.read_input(stream, 512)
        stream.read.assert_not_called()

    def test_unplugged_input(self):
        stream = Mock(active=False, read_available=0)
        with self.assertRaises(sd.PortAudioError):
            devices.read_input(stream, 1280)

    def test_reenumerates_and_selects_new_index_only_after_return(self):
        headset = dict(index=12, name="Headset", max_input_channels=1)
        other = dict(index=2, name="Other", max_input_channels=1)
        default = self.enterContext(patch.object(sd, "default"))
        default.device = [2, 6]
        self.enterContext(patch.object(devices.settings, "get", return_value="Headset"))
        self.enterContext(patch.object(sd, "query_devices", side_effect=[[other], [other, headset], headset]))
        check = self.enterContext(patch.object(sd, "check_input_settings"))
        pause = self.enterContext(patch.object(devices.time, "sleep"))
        terminate = self.enterContext(patch.object(sd, "_terminate"))
        initialize = self.enterContext(patch.object(sd, "_initialize"))
        devices.recover_input(Mock())
        self.assertEqual(pause.call_count, 2)
        self.assertEqual(terminate.call_count, 2)
        self.assertEqual(initialize.call_count, 2)
        self.assertEqual(default.device, [12, 6])
        check.assert_called_once()

    def test_recovery_is_interruptible(self):
        with patch.object(devices.time, "sleep", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                devices.recover_input(Mock())

    def test_failure_abandons_turn_and_requires_new_wake(self):
        self.enterContext(patch.object(main, "logger", Mock()))
        self.enterContext(patch.object(main, "get_tts_backend"))
        self.enterContext(patch.object(main.settings, "get", return_value="5"))
        self.enterContext(patch.object(main, "microphone"))
        self.enterContext(patch.object(main, "configure_input", side_effect=sd.PortAudioError()))
        recover = self.enterContext(patch.object(main, "recover_input"))
        wake = self.enterContext(patch.object(
            main, "listen_for_wake_word", side_effect=[sd.PortAudioError(), None, KeyboardInterrupt]
        ))
        record = self.enterContext(patch.object(main, "record_until_silence", side_effect=sd.PortAudioError()))
        transcribe = self.enterContext(patch.object(main, "transcribe"))
        main.main()
        self.assertEqual(recover.call_count, 3)
        self.assertEqual(wake.call_count, 3)
        record.assert_called_once()
        transcribe.assert_not_called()

    def test_empty_preference_follows_default_without_changing_output(self):
        default = self.enterContext(patch.object(sd, "default"))
        default.device = [12, 6]
        self.enterContext(patch.object(devices.settings, "get", return_value=""))
        self.enterContext(patch.object(sd, "query_devices", return_value={"name": "Default"}))
        self.enterContext(patch.object(sd, "check_input_settings"))
        devices.configure_input()
        self.assertEqual(default.device, [None, 6])
