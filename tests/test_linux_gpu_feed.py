from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
from pinmon.__main__ import collect
from pinmon.monitor import ImbalanceTracker
from pinmon.nvapi import decode_pin_frame


class NativeGpuFeedTests(unittest.TestCase):
    def test_existing_android_pin_feed_contains_selected_gpu_temperature_power_and_fans(self):
        from pinmon.linux_collector import NativeGpuSensors
        class Backend:
            def read_gpu(self):return dict(status='LIVE',gpu=dict(name='Selected Astral',pciBusId=self.gpu_id,temperatureC=55,powerW=250,fans=[dict(fan=1,rpm=700,percent=30),dict(fan=2,rpm=710,percent=31)]))
        class Reader:
            def read(self):return dict(gpu=dict(deviceId=0x2B8510DE),pins=decode_pin_frame(bytes.fromhex('300003e8')*6))
        backend=Backend();gpu=NativeGpuSensors(backend);gpu.select('0000:01:00.0')
        frame=collect(Reader(),gpu,ImbalanceTracker(),[0.0]*6)
        self.assertEqual(frame['gpu']['pciBusId'],'0000:01:00.0');self.assertEqual(frame['gpu']['temperatureC'],55)
        self.assertEqual(frame['gpu']['fans'][1]['rpm'],710);self.assertEqual(frame['gpu']['powerW'],250);self.assertEqual(len(frame['pins']),6)
    def test_unavailable_conventional_metrics_do_not_invent_values_or_remove_healthy_pins(self):
        from pinmon.linux_collector import NativeGpuSensors
        class Backend:
            def read_gpu(self):return dict(status='UNAVAILABLE',gpu=None,error='unsupported')
        class Reader:
            def read(self):return dict(gpu=dict(name='Astral'),pins=decode_pin_frame(bytes.fromhex('300003e8')*6))
        gpu=NativeGpuSensors(Backend());gpu.select('0000:01:00.0')
        frame=collect(Reader(),gpu,ImbalanceTracker(),[0.0]*6)
        self.assertEqual(len(frame['pins']),6);self.assertNotIn('temperatureC',frame['gpu']);self.assertIn('unsupported',frame['errors'][0])
    def test_conventional_gpu_identity_cannot_cross_to_another_card(self):
        from pinmon.linux_collector import NativeGpuSensors
        from pinmon.nvapi import AcquisitionError
        class Backend:
            def read_gpu(self):return dict(status='LIVE',gpu=dict(pciBusId='00000000:02:00.0',temperatureC=90))
        gpu=NativeGpuSensors(Backend());gpu.select('0000:01:00.0')
        with self.assertRaisesRegex(AcquisitionError,'identity'):gpu.read()

if __name__=='__main__':unittest.main()
