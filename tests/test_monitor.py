import importlib
import math
from pathlib import Path
import sys
import subprocess
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "host"))


def pins(values):
    return [{"pin": i + 1, "currentA": value, "voltageV": 12.0}
            for i, value in enumerate(values)]


class MonitorTests(unittest.TestCase):
    def setUp(self):
        try:
            self.subject = importlib.import_module("pinmon.monitor")
        except ImportError:
            self.fail("Diagnostic state and snapshot storage are not implemented")

    def test_equal_currents_are_balanced(self):
        result = self.subject.ImbalanceTracker().update(pins([5] * 6), 10)
        self.assertEqual(result["state"], "BALANCED")
        self.assertEqual(result["spreadA"], 0)
        self.assertEqual(result["maxDeviationPct"], 0)

    def test_sustained_unequal_current_enters_and_clears_with_hysteresis(self):
        tracker = self.subject.ImbalanceTracker()
        unequal = pins([7, 5, 5, 5, 5, 5])
        self.assertEqual(tracker.update(unequal, 100)["state"], "DEVIATION_PENDING")
        self.assertEqual(tracker.update(unequal, 102.9)["state"], "DEVIATION_PENDING")
        result = tracker.update(unequal, 103)
        self.assertEqual(result["state"], "IMBALANCE")
        self.assertEqual(result["spreadA"], 2)
        self.assertAlmostEqual(result["maxDeviationPct"], 31.25)
        self.assertEqual(result["worstPin"], 1)
        self.assertEqual(tracker.update(pins([5] * 6), 104)["state"], "RECOVERING")
        self.assertEqual(tracker.update(pins([5] * 6), 106)["state"], "RECOVERING")
        self.assertEqual(tracker.update(pins([5] * 6), 108.9)["state"], "RECOVERING")
        self.assertEqual(tracker.update(pins([5] * 6), 109)["state"], "BALANCED")

    def test_low_current_suppresses_percentage_classification(self):
        result = self.subject.ImbalanceTracker().update(pins([0, 0, 0, 0, 0, 0.1]), 10)
        self.assertEqual(result["state"], "LOW_LOAD")
        self.assertIsNone(result["maxDeviationPct"])
        self.assertEqual(result["spreadA"], 0.1)

    def test_missing_pin_prevents_classification(self):
        result = self.subject.ImbalanceTracker().update(pins([5] * 5), 10)
        self.assertEqual(result["state"], "UNAVAILABLE")
        self.assertIsNone(result["spreadA"])

    def test_nonfinite_negative_and_duplicate_pin_inputs_are_unavailable(self):
        for value in (math.nan, math.inf, -1, None, True):
            self.assertEqual(self.subject.ImbalanceTracker().update(pins([value] + [5] * 5), 1)["state"],
                             "UNAVAILABLE")
        bad = pins([5] * 6)
        bad[5]["pin"] = 1
        self.assertEqual(self.subject.ImbalanceTracker().update(bad, 1)["state"], "UNAVAILABLE")

    def test_snapshot_becomes_stale_and_errors_do_not_refresh_source_age(self):
        clock = [10.0]
        store = self.subject.SnapshotStore(clock=lambda: clock[0])
        store.publish({"capturedAtMs": 1000, "pins": pins([5] * 6), "imbalance": {"state": "BALANCED"}})
        clock[0] = 12.9
        self.assertEqual(store.snapshot()["status"], "LIVE")
        store.fail("sensor disconnected")
        self.assertEqual(store.snapshot()["status"], "SOURCE_ERROR")
        self.assertFalse(store.snapshot()["pinSourceOk"])
        clock[0] = 13.001
        result = store.snapshot()
        self.assertEqual(result["status"], "STALE")
        self.assertEqual(result["imbalance"]["state"], "STALE")
        self.assertGreater(result["sourceAgeMs"], 3000)
        self.assertEqual(result["capturedAtMs"], 1000)

    def test_initial_snapshot_is_unavailable_and_publish_copies_input(self):
        store = self.subject.SnapshotStore()
        self.assertEqual(store.snapshot()["status"], "WAITING")
        data = {"capturedAtMs": 1000, "pins": pins([5] * 6), "imbalance": {"state": "BALANCED"}}
        store.publish(data)
        data["pins"][0]["currentA"] = 99
        self.assertEqual(store.snapshot()["pins"][0]["currentA"], 5)

    def test_slow_secondary_query_does_not_make_old_pin_data_fresh(self):
        store = self.subject.SnapshotStore(clock=lambda: 10.0)
        store.publish({"capturedAtMs": 1000, "_capturedMonotonic": 6.0,
                       "pins": pins([5] * 6), "imbalance": {"state": "BALANCED"}})
        result = store.snapshot()
        self.assertEqual(result["status"], "STALE")
        self.assertGreaterEqual(result["sourceAgeMs"], 4000)
        self.assertNotIn("_capturedMonotonic", result)

    def test_observation_gap_cannot_count_as_sustained_imbalance(self):
        tracker = self.subject.ImbalanceTracker()
        bad = pins([7, 5, 5, 5, 5, 5])
        tracker.update(bad, 0)
        self.assertEqual(tracker.update(bad, 60)["state"], "DEVIATION_PENDING")

    def test_recovery_requires_fresh_continuous_observations_after_gap(self):
        tracker = self.subject.ImbalanceTracker()
        bad = pins([7, 5, 5, 5, 5, 5])
        tracker.update(bad, 0)
        tracker.update(bad, 3)
        tracker.update(pins([5] * 6), 4)
        self.assertEqual(tracker.update(pins([5] * 6), 60)["state"], "RECOVERING")

    def test_secondary_query_latency_is_not_diagnostic_observation_time(self):
        from pinmon.__main__ import collect
        clock = [0.0]
        class Reader:
            def read(self):
                return {"capturedAtMs": 1000, "gpu": {}, "pins": pins([7, 5, 5, 5, 5, 5])}
        class Secondary:
            def read(self):
                clock[0] += 2.2
                return {}
        tracker = self.subject.ImbalanceTracker()
        collect(Reader(), Secondary(), tracker, [0] * 6, clock=lambda: clock[0])
        clock[0] = 1.0
        result = collect(Reader(), Secondary(), tracker, [0] * 6, clock=lambda: clock[0])
        self.assertEqual(result["imbalance"]["state"], "DEVIATION_PENDING")

    def test_stale_acquisition_cannot_advance_session_peaks_or_arm_imbalance(self):
        from pinmon.__main__ import collect
        tick=[0.0];values=[[7,5,5,5,5,5]];peaks=[0.0]*6;tracker=self.subject.ImbalanceTracker()
        class Reader:
            def read(self):return dict(gpu={},pins=pins(values[0]))
        class Secondary:
            delay=0
            def read(self):tick[0]+=self.delay;return {}
        secondary=Secondary();store=self.subject.SnapshotStore(clock=lambda:tick[0])
        store.publish(collect(Reader(),secondary,tracker,peaks,clock=lambda:tick[0]))
        accepted=peaks[:];tick[0]=3;values[0]=[50,5,5,5,5,5];secondary.delay=4
        store.publish(collect(Reader(),secondary,tracker,peaks,clock=lambda:tick[0]))
        self.assertEqual(store.snapshot()['status'],'STALE');self.assertEqual(peaks,accepted)
        tick[0]=8;values[0]=[1]*6;secondary.delay=0
        store.publish(collect(Reader(),secondary,tracker,peaks,clock=lambda:tick[0]))
        recovered=store.snapshot();self.assertEqual(recovered['status'],'LIVE')
        self.assertEqual([p['peakA'] for p in recovered['pins']],accepted)
        self.assertEqual(recovered['imbalance']['state'],'BALANCED')

    def test_worker_error_is_visible_and_next_sample_recovers(self):
        from pinmon.__main__ import sample_once
        store = self.subject.SnapshotStore()
        tracker = self.subject.ImbalanceTracker()
        class Reader:
            def read(self):
                raise ValueError("malformed provider output")
            def close(self):
                pass
        class Secondary:
            def read(self): return {}
        result = sample_once(store, tracker, [0] * 6, Reader(), Secondary())
        self.assertIsNone(result)
        self.assertIn("malformed provider output", " ".join(store.snapshot()["errors"]))
        class GoodReader:
            def read(self):
                return {"capturedAtMs": 1000, "gpu": {}, "pins": pins([5] * 6)}
        good = GoodReader()
        recovered = sample_once(store, tracker, [0] * 6, result, Secondary(), reader_factory=lambda: good)
        self.assertIs(recovered, good)
        self.assertEqual(store.snapshot()["status"], "LIVE")
        self.assertEqual(len(store.snapshot()["pins"]), 6)
        self.assertEqual(store.snapshot()["errors"], [])

    def test_secondary_sensor_failure_preserves_live_pin_readings(self):
        from pinmon.__main__ import sample_once
        from pinmon.nvapi import AcquisitionError
        class Reader:
            def read(self):
                return {"capturedAtMs": 1000, "gpu": {}, "pins": pins([5] * 6)}
        class Secondary:
            def read(self):
                raise AcquisitionError("nvidia-smi timed out")
        store = self.subject.SnapshotStore()
        sample_once(store, self.subject.ImbalanceTracker(), [0] * 6, Reader(), Secondary())
        result = store.snapshot()
        self.assertEqual(result["status"], "LIVE")
        self.assertTrue(result["pinSourceOk"])
        self.assertEqual(len(result["pins"]), 6)
        self.assertIn("timed out", result["errors"][0])


class ConventionalSensorTests(unittest.TestCase):
    def setUp(self):
        try:
            self.subject = importlib.import_module("pinmon.gpu")
        except ImportError:
            self.fail("Conventional GPU telemetry is not implemented")

    def test_selects_exact_subsystem_and_preserves_unsupported_memory_temperature(self):
        csv = ("0x00001043, 00000000:02:00.0, Other GPU, 90, 90, 400, 99, 100\n"
               "0x89E31043, 00000000:01:00.0, NVIDIA GeForce RTX 5090, 53.7, N/A, 63.54, 0, 7\n")
        result = self.subject.parse_smi_csv(csv)
        self.assertEqual(result["temperatureC"], 53.7)
        self.assertEqual(result["powerW"], 63.54)
        self.assertEqual(result["fanPercent"], 0)
        self.assertIsNone(result["memoryTemperatureC"])
        self.assertEqual(result["pciBusId"], "00000000:01:00.0")

    def test_nonfinite_or_unavailable_fields_do_not_become_zero(self):
        result = self.subject.parse_smi_csv(
            "0x89E31043, 00000000:01:00.0, RTX 5090, N/A, N/A, nan, N/A, N/A\n")
        self.assertIsNone(result["temperatureC"])
        self.assertIsNone(result["powerW"])
        self.assertIsNone(result["fanPercent"])

    def test_query_timeout_is_a_typed_acquisition_error(self):
        from unittest.mock import patch
        def timeout(*args, **kwargs):
            self.assertLess(kwargs["timeout"], 1.5)
            raise subprocess.TimeoutExpired("nvidia-smi", 3)
        from pinmon.nvapi import AcquisitionError
        with patch.dict('os.environ',{'SystemRoot':'C:/Windows'}),self.assertRaises(AcquisitionError):
            self.subject.query_smi(runner=timeout)

    def test_csv_decode_failure_is_an_acquisition_error(self):
        from pinmon.nvapi import AcquisitionError
        with self.assertRaises(AcquisitionError):
            self.subject.parse_smi_csv('x' * 150000)


if __name__ == "__main__":
    unittest.main()
