"""External driver latency must not delay publication of measured pin frames."""
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import io,sys,tempfile,threading,time,unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))

class CollectorSchedulingTests(unittest.TestCase):
    def test_optional_cache_leaves_room_for_collector_and_screen_poll_transit(self):
        from pinmon.conventional_cache import ConventionalCache
        from pinmon.__main__ import collect
        from pinmon.monitor import SnapshotStore,ImbalanceTracker
        tick=[0.]
        class Optional:
            def read(self):return dict(temperatureC=55.,pciBusId='0000:01:00.0')
            def close(self):pass
        class Reader:
            def read(self):return dict(gpu={},pins=[dict(pin=i,currentA=1.,voltageV=12.) for i in range(1,7)])
        cache=ConventionalCache(Optional,clock=lambda:tick[0])
        try:
            end=time.monotonic()+1
            while cache.read()['_conventional']['status']!='LIVE' and time.monotonic()<end:time.sleep(.01)
            tick[0]=.9;store=SnapshotStore(clock=lambda:tick[0])
            store.publish(collect(Reader(),cache,ImbalanceTracker(),[0.]*6,clock=lambda:tick[0]))
            # One collector phase plus a receiver poll and transport delay;
            # the pins themselves are still only2.2 seconds old.
            tick[0]=3.1
            self.assertEqual(store.snapshot()['status'],'LIVE','Do not expire fresh pins because optional data exceeded the presentation budget')
            self.assertNotIn('temperatureC',store.snapshot()['gpu'])
        finally:cache.close()

    def test_included_optional_measurements_keep_their_older_capture_age(self):
        from pinmon.__main__ import collect
        from pinmon.monitor import SnapshotStore,ImbalanceTracker
        tick=[10.]
        class Reader:
            def read(self):return dict(gpu={},pins=[dict(pin=i,currentA=1.,voltageV=12.) for i in range(1,7)])
        class Cached:
            def read(self):return dict(temperatureC=55.,_capturedMonotonic=8.9)
        store=SnapshotStore(clock=lambda:tick[0]);store.publish(collect(Reader(),Cached(),ImbalanceTracker(),[0.]*6,clock=lambda:tick[0]))
        self.assertEqual(store.snapshot()['sourceAgeMs'],1100)
        tick[0]=12.1
        self.assertEqual(store.snapshot()['status'],'STALE','Older optional fields must never acquire the new pin timestamp')

    def exercise(self,secondary,check):
        from pinmon import __main__ as app
        release=secondary.release
        class Reader:
            def read(self):
                return dict(capturedAtMs=round(time.time()*1000),gpu=dict(name='Selected Astral',deviceId=0x2B8510DE,subsystemId=0x89E31043),pins=[dict(pin=i,currentA=1.,voltageV=12.) for i in range(1,7)])
            def close(self):pass
        class Server:
            def __init__(self,store):self.store=store
            def serve_forever(self):
                try:check(self.store)
                finally:release.set()
                raise KeyboardInterrupt()
            def server_close(self):pass
        from pinmon.nvapi import AstralReader as PhysicalReader
        with tempfile.TemporaryDirectory() as directory,patch.object(sys,'argv',['pinmon','--port','54322','--history',str(Path(directory)/'peaks.json')]),patch.object(PhysicalReader,'__init__',side_effect=AssertionError('Physical driver access forbidden in unit tests')),patch.object(app.sample_once,'__defaults__',(Reader,None)),patch.object(app,'AstralReader',Reader),patch.object(app,'ConventionalGpu',lambda:secondary),patch.object(app,'create_server',lambda store,port:Server(store)),redirect_stdout(io.StringIO()):
            app.main()

    def test_blocked_optional_query_does_not_hold_back_first_six_pin_frame(self):
        class Secondary:
            release=threading.Event();entered=threading.Event()
            def read(self):self.entered.set();self.release.wait(5);return dict(pciBusId='0000:01:00.0',temperatureC=55.)
            def close(self):pass
        secondary=Secondary()
        def check(store):
            self.assertTrue(secondary.entered.wait(1))
            end=time.monotonic()+.5
            while store.snapshot()['status']=='WAITING' and time.monotonic()<end:time.sleep(.01)
            frame=store.snapshot()
            self.assertEqual(frame['status'],'LIVE','Pins must publish while the optional driver query is still blocked')
            self.assertEqual(len(frame['pins']),6)
            self.assertTrue(all(p['currentA']==1. for p in frame['pins']))
        self.exercise(secondary,check)

    def test_slow_later_optional_query_expires_metrics_without_stalling_pins(self):
        class Secondary:
            release=threading.Event();entered=threading.Event();first=True
            def read(self):
                if self.first:self.first=False;return dict(pciBusId='0000:01:00.0',temperatureC=55.,powerW=100.)
                self.entered.set();self.release.wait(7);return dict(pciBusId='0000:01:00.0',temperatureC=56.)
            def close(self):pass
        secondary=Secondary()
        def check(store):
            self.assertTrue(secondary.entered.wait(2))
            time.sleep(3.2)
            frame=store.snapshot()
            self.assertEqual(frame['status'],'LIVE','Only the optional metrics may expire')
            self.assertGreaterEqual(frame['sequence'],4)
            self.assertNotIn('temperatureC',frame['gpu'])
            self.assertEqual(frame['gpu']['pciBusId'],'0000:01:00.0','Retain confirmed identity without retaining stale measurements')
        self.exercise(secondary,check)

class ReadOnlyHealthTests(unittest.TestCase):
    def fixture(self):
        from test_cooler_reboot import Android,SavedSettings,BOOT
        from ryuostudio.display import IDENTITY,READBACK,PanelBrightness
        from ryuostudio.device_link import DeviceLink
        android=Android();android.brightness=217
        class Runner:
            cost=0.;timeouts=0
            def __call__(self,args,**kwargs):
                import subprocess
                android.advance(self.cost)
                if self.timeouts and len(args)>4 and args[3]=='shell' and args[4].startswith(IDENTITY):
                    self.timeouts-=1;android.advance(kwargs.get('timeout',3));raise subprocess.TimeoutExpired(args,kwargs.get('timeout',3))
                command=args[3:]
                if len(command)==2 and command[0]=='shell' and command[1].startswith(IDENTITY+'; '+BOOT):
                    if not android.online:return SimpleNamespace(returncode=1,stdout='',stderr='offline')
                    first=android(args[:3]+['shell',IDENTITY],**kwargs).stdout
                    boot=android(args[:3]+['shell',BOOT],**kwargs).stdout
                    extra='\n'+android(args[:3]+['shell',READBACK],**kwargs).stdout if command[1].endswith('; '+READBACK) else ''
                    return SimpleNamespace(returncode=0,stdout=first+'\n'+boot+extra,stderr='')
                return android(args,**kwargs)
        runner=Runner();panel=PanelBrightness(SavedSettings(),adb='adb',runner=runner,clock=lambda:android.now,serial=android.serial);link=DeviceLink(android.serial,adb='adb',runner=runner,display=panel,clock=lambda:android.now)
        for _ in range(4):android.advance(2);panel.step();link.step(54321,pin_port=8765)
        self.assertEqual(link.snapshot()['status'],'READY');android.actions.clear()
        return android,runner,panel,link

    def test_one_slow_read_only_health_probe_recovers_without_reopening_dashboard(self):
        android,runner,panel,link=self.fixture();runner.timeouts=1
        link.step(54321,pin_port=8765)
        self.assertEqual(link.snapshot()['status'],'READY','A bounded retry must verify the device before declaring this transient unavailable')
        self.assertEqual(android.actions,[],'Successful health retry must not rewrite brightness or relaunch the dashboard')

    def test_batched_poll_cycle_keeps_process_start_cost_within_budget(self):
        android,runner,panel,link=self.fixture();runner.cost=.6;before=android.now
        panel.step();link.step(54321,pin_port=8765)
        self.assertLessEqual(android.now-before,2.1,'Redundant host process launches exhaust the polling budget')
        self.assertEqual(link.snapshot()['status'],'READY');self.assertEqual(android.actions,[])

    def test_real_disconnect_or_wrong_identity_cannot_be_hidden_by_health_retry(self):
        for failure in ('offline','wrong-device'):
            android,runner,panel,link=self.fixture()
            if failure=='offline':android.online=False
            else:android.model='other-model'
            panel.step();link.step(54321,pin_port=8765)
            self.assertEqual(link.snapshot()['status'],'UNAVAILABLE')
            self.assertEqual(android.actions,[])

if __name__=='__main__':unittest.main()
