import io
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))


class LinuxCollectorTests(unittest.TestCase):
    def test_linux_sampler_requires_owned_identity_and_rejects_foreign_frames(self):
        from ryuostudio.sources import StudioSampler
        platform=SimpleNamespace()
        sampler=StudioSampler(platform_sources=platform,collector_identity=(4321,'owned'))
        frame=dict(status='LIVE',collectorPid=4322,sessionId='foreign',sequence=1,sourceAgeMs=0)
        sampler.publish_gpu(frame,0)
        self.assertIsNone(sampler.snapshot()['gpuSnapshot'])
        self.assertIn('owned',sampler.snapshot()['gpuError'])
        frame.update(collectorPid=4321,sessionId='owned')
        sampler.publish_gpu(frame,0)
        self.assertEqual(sampler.snapshot()['gpuSnapshot']['sessionId'],'owned')
        self.assertEqual(sampler.snapshot()['capabilities']['sixPinCurrents'],'linux-native')
    def test_owned_pin_identity_pins_conventional_queries_to_the_same_gpu(self):
        from ryuostudio.sources import StudioSampler
        backend=SimpleNamespace(gpu_id='0');sampler=StudioSampler(platform_sources=backend,collector_identity=(4321,'owned'))
        sampler.publish_gpu(dict(status='LIVE',collectorPid=4321,sessionId='owned',sequence=1,sourceAgeMs=0,pinSourceOk=True,gpu=dict(pciBusId='00000000:01:00.0')),0)
        self.assertEqual(backend.gpu_id,'0000:01:00.0')
    def test_linux_without_owned_collector_does_not_query_windows_localhost(self):
        from ryuostudio.sources import StudioSampler
        sampler=StudioSampler(platform_sources=SimpleNamespace())
        with patch.object(sampler.opener,'open',side_effect=AssertionError('foreign endpoint')):sampler.collect_gpu_once()
        self.assertIsNone(sampler.snapshot()['gpuSnapshot'])
    def test_wsl_is_explicitly_not_native_sensor_hardware(self):
        from ryuostudio.linux_collector import native_environment_error
        self.assertIn('WSL',native_environment_error('6.6.87.2-microsoft-standard-WSL2'))
        self.assertIsNone(native_environment_error('6.8.0-155-generic'))
    def test_owned_startup_validates_handshake_and_closes_only_its_child(self):
        from ryuostudio.linux_collector import OwnedLinuxCollector
        class Child:
            pid=4321
            def __init__(self,command,**kwargs):
                self.command=command; self.stdin=io.BytesIO();self.code=None;self.terminated=False
                session=command[command.index('--session-id')+1]
                self.stdout=io.StringIO(json.dumps(dict(collectorPid=4321,sessionId=session,port=8765))+'\n')
            def poll(self):return self.code
            def wait(self,timeout):self.code=0;return 0
            def terminate(self):self.terminated=True
            def kill(self):raise AssertionError('no forced termination needed')
        with tempfile.TemporaryDirectory() as tmp:
            with patch('ryuostudio.linux_collector.native_environment_error',return_value=None):
                owner=OwnedLinuxCollector(Path(tmp),factory=Child);owner.start()
            self.assertEqual(owner.identity[0],4321);self.assertIn('--gpu-id',owner.child.command)
            owner.close();self.assertTrue(owner.child.stdin.closed);self.assertFalse(owner.child.terminated)


if __name__=='__main__':unittest.main()
