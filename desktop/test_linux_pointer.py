import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

from linux_pointer import LinuxPointer


class LinuxPointerTests(unittest.TestCase):
    def setUp(self):
        names = "EV_KEY EV_REL BTN_LEFT BTN_RIGHT REL_X REL_Y REL_HWHEEL REL_WHEEL"
        self.codes = SimpleNamespace(**{name: index for index, name in enumerate(names.split())})
        self.device = Mock()
        self.factory = Mock(return_value=self.device)
        evdev = SimpleNamespace(UInput=self.factory, UInputError=RuntimeError, ecodes=self.codes)
        modules = patch.dict(sys.modules, {"evdev": evdev})
        modules.start()
        self.addCleanup(modules.stop)

    def test_motion_scroll_and_buttons(self):
        pointer = LinuxPointer()
        c = self.codes
        pointer.move(-4, 6)
        pointer.scroll(0, -2)
        pointer.press(pointer.button())
        pointer.release(pointer.button())
        pointer.click(pointer.button(right=True), count=2)

        self.assertEqual(pointer.position, (-4, 6))
        self.assertEqual(self.device.mock_calls, [
            call.write(c.EV_REL, c.REL_X, -4), call.write(c.EV_REL, c.REL_Y, 6), call.syn(),
            call.write(c.EV_REL, c.REL_WHEEL, -2), call.syn(),
            call.write(c.EV_KEY, c.BTN_LEFT, 1), call.syn(),
            call.write(c.EV_KEY, c.BTN_LEFT, 0), call.syn(),
            call.write(c.EV_KEY, c.BTN_RIGHT, 1), call.syn(),
            call.write(c.EV_KEY, c.BTN_RIGHT, 0), call.syn(),
            call.write(c.EV_KEY, c.BTN_RIGHT, 1), call.syn(),
            call.write(c.EV_KEY, c.BTN_RIGHT, 0), call.syn(),
        ])

    def test_emit_failure_destroys_device_even_during_drag(self):
        pointer = LinuxPointer()
        pointer.press(pointer.button())
        self.device.write.side_effect = OSError("device lost")
        with self.assertRaises(OSError):
            pointer.move(3, 0)
        self.assertTrue(pointer.closed)
        pointer.release(pointer.button())
        pointer.close()
        self.device.close.assert_called_once()

    def test_unavailable_uinput_has_setup_guidance(self):
        self.factory.side_effect = PermissionError("permission denied")
        with self.assertRaisesRegex(RuntimeError, "/dev/uinput"):
            LinuxPointer()
