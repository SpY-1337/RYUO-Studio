import importlib
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "host"))


class BridgeTests(unittest.TestCase):
    def test_selected_usb_device_mapping_recovers_after_loss(self):
        try:
            module = importlib.import_module("pinmon.adb")
        except ImportError:
            self.fail("USB reconnection is not implemented")
        clock = [0.0]
        class Adb:
            online = True
            mapped = False
            def __call__(self, args, **kwargs):
                if args[1:3] != ["-s", "selected-cooler"]:
                    raise AssertionError("Wrong ADB device selected")
                command = args[3:]
                if not self.online:
                    self.mapped = False
                    return subprocess.CompletedProcess(args, 1, "", "offline")
                if command == ["get-state"]:
                    return subprocess.CompletedProcess(args, 0, "device\n", "")
                if command == ["reverse", "--list"]:
                    return subprocess.CompletedProcess(args, 0, "UsbFfs tcp:8765 tcp:8765\n" if self.mapped else "", "")
                if command == ["reverse", "tcp:8765", "tcp:8765"]:
                    self.mapped = True
                    return subprocess.CompletedProcess(args, 0, "8765\n", "")
                raise AssertionError(command)
        backend = Adb()
        bridge = module.AdbBridge("adb.exe", "selected-cooler", 8765, runner=backend, clock=lambda: clock[0])
        self.assertEqual(bridge.poll(), "READY")
        self.assertTrue(backend.mapped)
        backend.online = False
        clock[0] = 2
        self.assertEqual(bridge.poll(), "DISCONNECTED")
        backend.online = True
        clock[0] = 20
        self.assertEqual(bridge.poll(), "READY")
        self.assertTrue(backend.mapped)
