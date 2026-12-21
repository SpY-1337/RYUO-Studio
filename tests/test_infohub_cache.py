"""Cached Windows logs must refresh independently of volume polling and Linux sensors."""
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'host'))
from ryuostudio import sources

class InfoHubCacheTests(unittest.TestCase):
    def test_log_updates_do_not_rejuvenate_storage_or_frozen_sensor_records(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'state.log';tick=[100.0]
            sampler=sources.StudioSampler(log_path=path,clock=lambda:tick[0]);sampler.platform_sources=None
            def state(timestamp):
                path.write_text('body: '+json.dumps(dict(timestamp=timestamp,cpu=dict(temperaturePackage=56),fans=[]))+'\n')
                os.utime(path,(tick[0],tick[0]))
            state(99000)
            with patch.object(sources.time,'time',side_effect=lambda:tick[0]),patch.object(sources,'read_storage',return_value=[dict(id='C:')]) as disks:
                sampler.collect_storage_once();sampler.collect_infohub_once()
                self.assertEqual(sampler.snapshot()['system']['sourceAgeMs'],1000)
                tick[0]=104;state(103000);sampler.collect_infohub_once()
                packet=sampler.snapshot()
                self.assertEqual(packet['system']['status'],'LIVE')
                self.assertEqual(packet['system']['sourceAgeMs'],1000)
                self.assertEqual(packet['storageAgeMs'],4000)
                self.assertEqual(packet['storage'],[])
                disks.assert_called_once()
                tick[0]=106.001;sampler.collect_infohub_once()
                self.assertEqual(sampler.snapshot()['system']['status'],'STALE')
                self.assertIsNone(sampler.snapshot()['system']['cpu']['packageTemperatureC'])

    def test_windows_refreshes_log_without_increasing_disk_polling(self):
        sampler=sources.StudioSampler();sampler.platform_sources=None
        stop=threading.Event()
        with patch.object(sampler,'collect_infohub_once') as logs,patch.object(sampler,'collect_storage_once') as disks,patch.object(sampler,'collect_gpu_once') as gpu:
            worker=threading.Thread(target=sampler.run,args=(stop,));worker.start()
            try:
                deadline=time.monotonic()+2
                while logs.call_count<3 and time.monotonic()<deadline:time.sleep(.01)
            finally:stop.set();worker.join(2)
            self.assertFalse(worker.is_alive())
            self.assertGreaterEqual(logs.call_count,3)
            self.assertEqual(disks.call_count,1)
            # GPU here is an HTTP cache read, not a physical acquisition. Its
            # faster refresh must not increase the independent disk cadence.

if __name__=='__main__':unittest.main()
