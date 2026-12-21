"""Brightness checks exercise fixed command boundaries, device identity and readback."""
import importlib
from pathlib import Path
import sys
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import contextlib
import io
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))

class Store:
    revision=17
    brightness=85
    def snapshot(self):return dict(revision=self.revision,settings=dict(brightness=self.brightness))

class Runner:
    def __init__(self):self.responses=[];self.calls=[]
    def add(self,output='',code=0):self.responses.append(SimpleNamespace(stdout=output,stderr='',returncode=code))
    def __call__(self,args,**kwargs):
        from ryuostudio.android_boot import SELECTED_STATE
        from ryuostudio.display import READBACK
        if args[-2:]==['shell',SELECTED_STATE+'; '+READBACK]:
            self.calls.append((args,kwargs))
            def next_value():
                value=self.responses.pop(0)
                if isinstance(value,Exception):raise value
                return value() if callable(value) else value
            device=next_value()
            if device.returncode or device.stdout.strip()!='device':return SimpleNamespace(returncode=1,stdout='',stderr='offline')
            identity=next_value()
            if identity.stdout.strip()!='cm16\nTEST-COOLER':return identity
            actual=next_value()
            return SimpleNamespace(returncode=actual.returncode,stdout=identity.stdout.strip()+'\n11111111-1111-4111-8111-111111111111\n300.00 500.00\n1\nRUNNING_UNLOCKED\n'+actual.stdout,stderr=actual.stderr)
        if args[-2:]==['shell','cat /proc/sys/kernel/random/boot_id; cat /proc/uptime; getprop sys.boot_completed; am get-started-user-state 0']:
            return SimpleNamespace(stdout='11111111-1111-4111-8111-111111111111\n300.00 500.00\n1\nRUNNING_UNLOCKED',stderr='',returncode=0)
        self.calls.append((args,kwargs));value=self.responses.pop(0)
        if isinstance(value,Exception):raise value
        if callable(value):return value()
        return value
    def ready(self,level=50,mode=0):
        self.add('device\n');self.add('cm16\nTEST-COOLER\n');self.readback(level,mode)
    def readback(self,level,mode=0):self.add(f'{level}\n{mode}\n{level}\n256\n{11 if level>=200 else 2}\n')

class DisplayTests(unittest.TestCase):
    def setUp(self):
        self.module=importlib.import_module('ryuostudio.display');self.store=Store();self.runner=Runner();self.now=100.
        self.controller=self.module.PanelBrightness(self.store,adb='C:/trusted/adb.exe',runner=self.runner,clock=lambda:self.now,serial='TEST-COOLER')
    def writes(self):return [call for call,_ in self.runner.calls if 'set-brightness' in call or 'put' in call]
    def test_selected_device_applies_and_verifies_real_driver_readback(self):
        self.runner.ready();self.runner.add();self.runner.readback(217);self.controller.step()
        status=self.controller.snapshot();self.assertEqual(status['status'],'APPLIED');self.assertEqual(status['requestedPercent'],85);self.assertAlmostEqual(status['settingPercent'],85,delta=1)
        self.assertEqual(self.writes(),[['C:/trusted/adb.exe','-s','TEST-COOLER','shell','cmd','display','set-brightness','0.85']])
        for args,kwargs in self.runner.calls:self.assertEqual(args[1:3],['-s','TEST-COOLER']);self.assertLessEqual(kwargs['timeout'],3)
    def test_wrong_identity_and_disconnection_never_write(self):
        self.runner.add('device\n');self.runner.add('other\nTEST-COOLER\n');self.controller.step();self.assertEqual(self.writes(),[]);self.assertEqual(self.controller.snapshot()['status'],'UNAVAILABLE')
        self.runner.add('error: not found',1);self.controller.step();self.assertEqual(self.writes(),[]);self.assertIsNone(self.controller.snapshot()['settingPercent'])
    def test_automatic_mode_is_changed_only_as_part_of_requested_application(self):
        self.runner.ready(50,1);self.runner.add();self.runner.add();self.runner.readback(217);self.controller.step()
        self.assertEqual(self.controller.snapshot()['status'],'APPLIED');self.assertEqual(len(self.writes()),2)
        self.assertEqual(self.writes()[0][-6:],['shell','settings','put','system','screen_brightness_mode','0'])
    def test_external_changes_are_reported_and_saved_revision_reapplies(self):
        self.runner.ready(217);self.controller.step();self.assertEqual(self.writes(),[])
        self.runner.ready(50);self.controller.step();self.assertEqual(self.controller.snapshot()['status'],'CHANGED');self.assertEqual(self.writes(),[])
        self.store.revision+=1;self.runner.ready(50);self.runner.add();self.runner.readback(217);self.controller.step();self.assertEqual(self.controller.snapshot()['status'],'APPLIED');self.assertEqual(len(self.writes()),1)
    def test_reconnect_reapplies_and_mismatch_never_reports_success(self):
        self.runner.ready(217);self.controller.step();self.runner.add('offline',1);self.controller.step()
        self.runner.ready(50);self.runner.add();self.runner.readback(50);self.controller.step();self.assertEqual(self.controller.snapshot()['status'],'ERROR');self.assertIsNone(self.controller.snapshot()['settingPercent'])
        self.store.revision+=1;self.runner.ready(50);self.runner.add();self.runner.readback(217);self.controller.step();self.assertEqual(self.controller.snapshot()['status'],'APPLIED')
    def test_stale_status_and_stopped_worker_do_not_claim_applied(self):
        self.runner.ready(217);self.controller.step();self.now+=6.1;self.assertEqual(self.controller.snapshot()['status'],'STALE');self.assertIsNone(self.controller.snapshot()['settingPercent'])
        stop=threading.Event();stop.set();before=len(self.runner.calls);self.controller.step(stop);self.assertEqual(len(self.runner.calls),before);self.assertEqual(self.controller.snapshot()['status'],'STOPPED')
    def test_invalid_settings_and_invalid_readback_fail_closed(self):
        for value in (True,0,101,20.5,'85'):
            self.store.brightness=value;self.controller.step();self.assertEqual(self.writes(),[]);self.assertEqual(self.controller.snapshot()['status'],'ERROR')
        self.store.brightness=85;self.runner.add('device\n');self.runner.add('cm16\nTEST-COOLER\n');self.runner.add('50\n0\n500\n256\n');self.controller.step();self.assertEqual(self.writes(),[])

    def test_adjacent_percent_change_is_written_at_android_quantization(self):
        self.store.brightness=100;self.runner.ready(255);self.controller.step()
        self.store.brightness=99;self.store.revision+=1;self.runner.ready(255);self.runner.add();self.runner.readback(252);self.controller.step()
        self.assertEqual(len(self.writes()),1);self.assertEqual(self.writes()[0][-1],'0.99')

    def test_status_is_bound_to_saved_revision(self):
        self.runner.ready(217);self.controller.step();self.assertEqual(self.controller.snapshot().get('settingsRevision'),17)

    def test_new_save_during_mode_change_cancels_obsolete_brightness_write(self):
        self.runner.ready(50,1)
        def change():
            self.store.brightness=70;self.store.revision+=1
            return SimpleNamespace(stdout='',stderr='',returncode=0)
        self.runner.responses.append(change);self.runner.add();self.runner.readback(217);self.controller.step()
        self.assertEqual([c for c in self.writes() if 'set-brightness' in c],[])

    def test_new_reboot_reapply_request_cancels_an_inflight_obsolete_attempt(self):
        self.runner.ready(50,1)
        def reapply():
            self.controller.request_reapply()
            return SimpleNamespace(stdout='',stderr='',returncode=0)
        self.runner.responses.append(reapply);self.controller.step()
        self.assertEqual([c for c in self.writes() if 'set-brightness' in c],[])
        self.runner.responses.clear();self.runner.ready(50);self.runner.add();self.runner.readback(217)
        self.controller.step();self.assertEqual(self.controller.snapshot()['status'],'APPLIED')

    def test_persistent_mismatch_is_polled_without_repeating_writes(self):
        for _ in range(2):
            self.runner.ready(50);self.runner.add();self.runner.readback(50);self.controller.step()
        self.assertEqual(len(self.writes()),1)

    def test_driver_actual_level_is_distinct_from_android_percentage(self):
        self.runner.add('device\n');self.runner.add('cm16\nTEST-COOLER\n');self.runner.add('217\n0\n217\n256\n11\n');self.controller.step()
        value=self.controller.snapshot();self.assertEqual(value.get('driverLevel'),11);self.assertAlmostEqual(value.get('settingPercent',-1),85,delta=.3)

    def test_lifecycle_probe_can_disable_the_physical_controller(self):
        entry=importlib.import_module('ryuostudio.__main__')
        class Sampler:
            def run(self,stop,callback):stop.wait(.1)
        class Server:
            server_port=59001
            def serve_forever(self,**kwargs):pass
            def shutdown(self):pass
            def server_close(self):pass
        with tempfile.TemporaryDirectory() as folder,contextlib.redirect_stdout(io.StringIO()),patch.object(sys,'argv',['studio','--assets',folder,'--data-dir',folder,'--no-collector-start','--no-display-control']),patch.object(entry,'PanelBrightness',side_effect=AssertionError('Physical controller must not start')) as physical,patch.object(entry,'StudioSampler',return_value=Sampler()),patch.object(entry,'create_server',side_effect=lambda *a,**k:Server()):
            entry.main();physical.assert_not_called()

    def test_shutdown_releases_only_the_owned_optional_mapping(self):
        self.runner.add('UsbFfs tcp:8765 tcp:8765\nUsbFfs tcp:59321 tcp:59321\n');self.runner.add()
        self.assertTrue(self.controller.release_device_link(59321))
        self.assertEqual(self.runner.calls[-1][0],['C:/trusted/adb.exe','-s','TEST-COOLER','reverse','--remove','tcp:59321'])
        self.runner.calls=[];self.runner.add('UsbFfs tcp:59321 tcp:9999\n')
        self.assertTrue(self.controller.release_device_link(59321));self.assertEqual(len(self.runner.calls),1)
        self.runner.calls=[];self.assertFalse(self.controller.release_device_link(8765));self.assertEqual(self.runner.calls,[])

    def test_parent_shutdown_releases_forward_before_device_listener_closes(self):
        entry=importlib.import_module('ryuostudio.__main__');events=[];servers=[]
        class Sampler:
            def run(self,stop,callback):stop.wait(.1)
        class Display:
            def run(self,stop):stop.wait(.1)
        class Link:
            def run(self,port,stop,pin_port=None):events.append(('map',port,pin_port));stop.wait();events.append(('link-stopped',port))
            def close(self):events.append(('release',59002));return True
        class Server:
            def __init__(self):self.server_port=59001+len(servers);servers.append(self)
            def serve_forever(self,**kwargs):pass
            def shutdown(self):pass
            def server_close(self):events.append(('close',self.server_port))
        with tempfile.TemporaryDirectory() as folder,contextlib.redirect_stdout(io.StringIO()),patch.object(sys,'argv',['studio','--assets',folder,'--data-dir',folder,'--no-collector-start']),patch.object(entry,'os',SimpleNamespace(name='nt',getpid=lambda:123)),patch.object(entry,'PanelBrightness',return_value=Display()),patch.object(entry,'studio_device_link',return_value=Link()),patch.object(entry,'StudioSampler',return_value=Sampler()),patch.object(entry,'create_server',side_effect=lambda *a,**k:Server()):entry.main()
        self.assertIn(('map',59002,8765),events)
        self.assertLess(events.index(('link-stopped',59002)),events.index(('release',59002)))
        self.assertLess(events.index(('release',59002)),events.index(('close',59002)))

if __name__=='__main__':unittest.main()
