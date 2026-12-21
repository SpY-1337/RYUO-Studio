"""Regression coverage for an absent/slow feed and owned-child recovery."""
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from urllib.error import URLError

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))

class CollectorLifecycleTests(unittest.TestCase):
    def test_inflight_timeout_after_stop_never_starts_a_new_reader(self):
        from ryuostudio.collector_lifecycle import WindowsCollector
        from ryuostudio.sources import StudioSampler
        with tempfile.TemporaryDirectory() as folder:
            stop=threading.Event();manager=WindowsCollector(Path(folder),stop=stop)
            sampler=StudioSampler();sampler.platform_sources=None
            def timed_out(*args,**kwargs):stop.set();raise URLError(TimeoutError('parent already closed'))
            with patch.object(sampler.opener,'open',side_effect=timed_out):sampler.collect_gpu_once(manager.ensure_running)
            self.assertTrue(stop.is_set());self.assertIsNone(manager.child);manager.close()

    def test_timeout_notifies_recovery_without_publishing_old_values_as_live(self):
        from ryuostudio.sources import StudioSampler
        sampler=StudioSampler();sampler.platform_sources=None  # Exercise the Windows loopback recovery path on either test OS.
        notifications=[]
        with patch.object(sampler.opener,'open',side_effect=URLError(TimeoutError('loopback timeout'))):
            sampler.collect_gpu_once(lambda:notifications.append('check'))
        self.assertEqual(notifications,['check'])
        self.assertIsNone(sampler.snapshot()['gpuSnapshot'])

    def test_bound_non_listening_port_is_preserved_without_starting_hardware(self):
        from ryuostudio.collector_lifecycle import WindowsCollector
        with tempfile.TemporaryDirectory() as folder,socket.socket() as occupied:
            occupied.bind(('127.0.0.1',0))
            manager=WindowsCollector(Path(folder),port=occupied.getsockname()[1],command=[sys.executable,'-c','raise SystemExit(99)'])
            try:
                manager.ensure_running()
                self.assertIsNone(manager.child)
            finally:manager.close()

    def test_spawn_failure_and_early_exit_retry_after_backoff_then_close_owned_child(self):
        from ryuostudio.collector_lifecycle import WindowsCollector
        now=[0.];attempts=[]
        def factory(*args,**kwargs):
            attempts.append(now[0])
            if len(attempts)==1:raise OSError('temporarily unavailable')
            return subprocess.Popen(*args,**kwargs)
        with tempfile.TemporaryDirectory() as folder,socket.socket() as probe:
            probe.bind(('127.0.0.1',0));port=probe.getsockname()[1];probe.close()
            manager=WindowsCollector(Path(folder),port=port,clock=lambda:now[0],factory=factory,
                command=[sys.executable,'-c','import sys;sys.stdin.buffer.read()'])
            manager.ensure_running();manager.ensure_running();self.assertEqual(attempts,[0.])
            now[0]=6;manager.ensure_running();first=manager.child
            self.assertIsNone(first.poll())
            first.terminate();first.wait(timeout=3)
            now[0]=7;manager.ensure_running();self.assertIs(manager.child,first)
            now[0]=12;manager.ensure_running();second=manager.child
            self.assertIsNot(first,second)
            manager.close();self.assertIsNotNone(second.poll())
            now[0]=100;manager.ensure_running();self.assertEqual(attempts,[0.,6,12])

    def test_concurrent_unavailable_notifications_own_only_one_child(self):
        from ryuostudio.collector_lifecycle import WindowsCollector
        with tempfile.TemporaryDirectory() as folder,socket.socket() as probe:
            probe.bind(('127.0.0.1',0));port=probe.getsockname()[1];probe.close()
            manager=WindowsCollector(Path(folder),port=port,command=[sys.executable,'-c','import sys;sys.stdin.buffer.read()'])
            threads=[threading.Thread(target=manager.ensure_running) for _ in range(8)]
            try:
                for thread in threads:thread.start()
                for thread in threads:thread.join(timeout=3)
                self.assertIsNotNone(manager.child);self.assertIsNone(manager.child.poll())
            finally:manager.close()

if __name__=='__main__':unittest.main()
