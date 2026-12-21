"""Opt-in smoke test for this explicitly selected physical Astral card."""
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "host"))


@unittest.skipUnless(os.environ.get("PINMON_HARDWARE_TEST") == "1", "explicit hardware test only")
class HardwareTests(unittest.TestCase):
    def test_existing_nvml_driver_reports_both_fan_rpm_channels(self):
        from pinmon.gpu import ConventionalGpu
        gpu = ConventionalGpu()
        try:
            result = gpu.read()
            self.assertEqual(len(result["fans"]), 2)
            self.assertTrue(all(fan["rpm"] is not None for fan in result["fans"]),
                            "NVML rejected fan RPM query; inspect structure version/status")
        finally:
            gpu.close()
