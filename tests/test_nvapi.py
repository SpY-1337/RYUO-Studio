import ctypes
import importlib
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "host"))


class NvApiTests(unittest.TestCase):
    def setUp(self):
        try:
            self.subject = importlib.import_module("pinmon.nvapi")
        except ImportError:
            self.fail("The read-only Astral acquisition module is not implemented")

    def test_reverses_rails_and_converts_milliamps(self):
        raw = bytes.fromhex("30000064300100c83002012c30030190300401f430050258")
        pins = self.subject.decode_pin_frame(raw)
        self.assertEqual([p["pin"] for p in pins], [1, 2, 3, 4, 5, 6])
        self.assertEqual([p["currentA"] for p in pins], [0.6, 0.5, 0.4, 0.3, 0.2, 0.1])
        self.assertEqual(pins[0]["voltageV"], 12.293)
        self.assertEqual(pins[5]["voltageV"], 12.288)

    def test_rejects_partial_frames(self):
        with self.assertRaises(self.subject.AcquisitionError):
            self.subject.decode_pin_frame(bytes(23))

    def test_zero_current_is_valid_with_real_voltage(self):
        pins = self.subject.decode_pin_frame(bytes.fromhex("30000000") * 6)
        self.assertEqual([p["currentA"] for p in pins], [0.0] * 6)

    def test_rejects_unavailable_sensor_voltage(self):
        with self.assertRaises(self.subject.AcquisitionError):
            self.subject.decode_pin_frame(bytes(24))

    def test_validates_x64_nvapi_structure_layout(self):
        cls = self.subject.I2cInfoV3
        self.assertEqual(ctypes.sizeof(cls), 64)
        self.assertEqual(cls.registerAddress.offset, 16)
        self.assertEqual(cls.data.offset, 32)
        self.assertEqual(cls.readSize.offset, 40)
        self.assertEqual(cls.isPortIdSet.offset, 56)

    def test_selects_exact_card_instead_of_first_nvidia_gpu(self):
        cards = [{"handle": 1, "deviceId": 0x268410DE, "subsystemId": 0x00000000},
                 {"handle": 2, "deviceId": 0x2B8510DE, "subsystemId": 0x89E31043}]
        self.assertEqual(self.subject.select_astral(cards)["handle"], 2)

    def test_rejects_wrong_board_before_sensor_access(self):
        with self.assertRaises(self.subject.AcquisitionError):
            self.subject.select_astral([{"handle": 1, "deviceId": 0x2B8510DE,
                                         "subsystemId": 0x00000000}])


if __name__ == "__main__":
    unittest.main()
