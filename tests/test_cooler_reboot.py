"""Real link/controller lifecycle against the external Android command boundary."""
from pathlib import Path
from types import SimpleNamespace
import sys
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
from ryuostudio.device_link import studio_device_link
from ryuostudio.display import PanelBrightness

BOOT='cat /proc/sys/kernel/random/boot_id; cat /proc/uptime; getprop sys.boot_completed; am get-started-user-state 0'
FIRST='11111111-1111-4111-8111-111111111111'
SECOND='22222222-2222-4222-8222-222222222222'
HOME='com.baiyi.homeui.hshomeui/.MainActivity'
OURS='local.ryuo.pinmon/.MainActivity'

class SavedSettings:
    revision=32
    def snapshot(self):return dict(revision=self.revision,settings=dict(brightness=85))

class Android:
    """Only ADB is external; the real link, factory and brightness code run."""
    def __init__(self):
        self.now=100.;self.uptime=300.;self.boot_id=FIRST;self.complete=True;self.user='RUNNING_UNLOCKED'
        self.foreground=HOME;self.brightness=217;self.mode=0;self.serial='TEST-COOLER';self.model='cm16'
        self.mappings={'tcp:8765':'tcp:8765'};self.actions=[];self.fail_launch=False;self.stop_on_launch=None;self.online=True
    def advance(self,seconds):self.now+=seconds;self.uptime+=seconds
    def reboot(self,uptime=30,ready=True):
        self.boot_id=SECOND;self.uptime=uptime;self.complete=ready;self.user='RUNNING_UNLOCKED' if ready else 'BOOTING'
        self.foreground=HOME;self.brightness=50
    def __call__(self,args,**kwargs):
        assert args[1:3]==['-s','TEST-COOLER'];tail=args[3:]
        from ryuostudio.android_boot import SELECTED_STATE
        from ryuostudio.display import READBACK
        if tail in (['shell',SELECTED_STATE],['shell',SELECTED_STATE+'; '+READBACK]):
            if not self.online:return SimpleNamespace(returncode=1,stdout='',stderr='offline')
            identity=self(args[:3]+['shell','getprop ro.product.model; getprop ro.serialno'],**kwargs).stdout
            boot=self(args[:3]+['shell',BOOT],**kwargs).stdout
            extra='\n'+self(args[:3]+['shell',READBACK],**kwargs).stdout if tail[1].endswith('; '+READBACK) else ''
            return SimpleNamespace(returncode=0,stdout=identity+'\n'+boot+extra,stderr='')
        if tail==['get-state'] and not self.online:return SimpleNamespace(returncode=1,stdout='',stderr='offline')
        if tail==['get-state']:out='device'
        elif tail==['shell','getprop ro.product.model; getprop ro.serialno']:out=self.model+'\n'+self.serial
        elif tail==['shell',BOOT]:out=f'{self.boot_id}\n{self.uptime:.2f} 123.00\n'+('1' if self.complete else '')+'\n'+self.user
        elif tail==['shell','dumpsys','activity','activities']:out=f'    topResumedActivity=ActivityRecord{{abc u0 {self.foreground}}} t12}}' if self.foreground else ''
        elif tail==['shell','dumpsys','package','local.ryuo.pinmon']:out='versionCode=7 targetSdk=33\nversionName=0.7.0'
        elif tail==['reverse','--list']:out='\n'.join('UsbFfs '+a+' '+b for a,b in self.mappings.items())
        elif tail[:2]==['reverse','--no-rebind']:
            assert tail[2] not in self.mappings;self.mappings[tail[2]]=tail[3];self.actions.append(tail);out=''
        elif tail[:2]==['reverse','--remove']:self.mappings.pop(tail[2]);self.actions.append(tail);out=''
        elif tail[:3]==['shell','am','start']:
            self.actions.append(tail)
            if self.stop_on_launch is not None:self.stop_on_launch.set()
            if self.fail_launch:out='Error: Activity not started'
            else:self.foreground=OURS;out='Starting: Intent'
        elif len(tail)==2 and tail[0]=='shell' and tail[1].startswith('settings get system screen_brightness;'):
            out=f'{self.brightness}\n{self.mode}\n{self.brightness}\n256\n'+('11' if self.brightness>=217 else '10' if self.brightness>=200 else '2')
        elif tail[:4]==['shell','cmd','display','set-brightness']:
            self.actions.append(tail);self.brightness={'0.85':217,'0.70':179}[tail[4]];out=''
        elif tail==['shell','settings','put','system','screen_brightness_mode','0']:self.actions.append(tail);self.mode=0;out=''
        else:raise AssertionError('Unexpected Android command: '+repr(tail))
        return SimpleNamespace(returncode=0,stdout=out,stderr='')

class RebootTests(unittest.TestCase):
    def setUp(self):
        self.android=Android();self.store=SavedSettings()
        self.clock=patch('ryuostudio.device_link.time.monotonic',lambda:self.android.now);self.clock.start();self.addCleanup(self.clock.stop)
        self.panel=PanelBrightness(self.store,adb='adb',runner=self.android,clock=lambda:self.android.now,serial=self.android.serial)
        self.link=studio_device_link('nt',self.panel);self.link.runner=self.android
    def tick(self,seconds=2):
        self.android.advance(seconds);self.panel.step();self.link.step(54321,pin_port=8765)
    def ready(self):
        for _ in range(4):self.tick()
        self.assertEqual(self.link.snapshot()['status'],'READY');self.assertEqual(self.panel.snapshot()['status'],'APPLIED')
    def test_new_boot_with_preserved_mappings_reopens_dashboard_and_restores_brightness(self):
        self.ready();self.android.reboot(uptime=70)
        for _ in range(4):self.tick()
        self.assertEqual(self.android.foreground,OURS)
        self.assertEqual(self.android.brightness,217)
        self.assertEqual(self.panel.snapshot()['status'],'APPLIED')
        self.assertEqual(self.link.snapshot()['status'],'READY')
        self.assertEqual(self.store.revision,32)
    def test_booting_and_locked_android_are_not_ready_and_receive_no_writes(self):
        self.ready();self.android.reboot(uptime=20,ready=False);self.android.actions.clear();self.tick()
        self.assertNotEqual(self.link.snapshot()['status'],'READY');self.assertEqual(self.android.actions,[])
        self.android.complete=True;self.android.user='RUNNING_LOCKED';self.tick()
        self.assertNotEqual(self.link.snapshot()['status'],'READY');self.assertEqual(self.android.actions,[])
    def test_late_asus_reset_is_recovered_then_manual_changes_are_respected(self):
        self.ready();self.android.reboot(uptime=30)
        for _ in range(3):self.tick()
        self.assertEqual(self.android.foreground,OURS);self.assertEqual(self.android.brightness,217)
        self.android.foreground=HOME;self.android.brightness=212
        for _ in range(4):self.tick()
        self.assertEqual(self.android.foreground,OURS);self.assertEqual(self.android.brightness,217)
        self.android.advance(30)
        for _ in range(4):self.tick()
        self.assertEqual(self.link.snapshot()['status'],'READY')
        self.android.foreground=HOME;self.android.brightness=50;self.android.actions.clear()
        for _ in range(4):self.tick()
        self.assertEqual(self.android.foreground,HOME);self.assertEqual(self.android.brightness,50)
        self.assertEqual(self.panel.snapshot()['status'],'CHANGED');self.assertEqual(self.android.actions,[])
    def test_failed_activity_launch_does_not_claim_ready(self):
        self.ready();self.android.reboot(uptime=70);self.android.fail_launch=True;self.tick()
        self.assertNotEqual(self.link.snapshot()['status'],'READY');self.assertEqual(self.android.foreground,HOME)
    def test_recovery_does_not_take_foreground_from_an_unrelated_app(self):
        self.ready();self.android.reboot(uptime=70);self.android.foreground='org.example.reader/.MainActivity';self.android.actions.clear()
        self.tick()
        self.assertEqual(self.android.foreground,'org.example.reader/.MainActivity')
        self.assertFalse(any(a[:3]==['shell','am','start'] for a in self.android.actions))
        self.assertNotEqual(self.link.snapshot()['status'],'READY')
    def test_old_applied_brightness_cannot_acknowledge_a_new_boot(self):
        self.ready();self.android.reboot(uptime=70);self.android.foreground=OURS
        self.link.step(54321,pin_port=8765)  # Link can poll before the independent display worker.
        self.assertNotEqual(self.link.snapshot()['status'],'READY')
        for _ in range(4):self.tick()
        self.assertEqual(self.android.brightness,217);self.assertEqual(self.link.snapshot()['status'],'READY')
    def test_failed_reboot_restoration_stops_retrying_after_its_bounded_window(self):
        self.ready();self.android.reboot(uptime=30);self.android.mappings.pop('tcp:54321');self.android.fail_launch=True
        for _ in range(50):self.tick()
        self.assertNotEqual(self.link.snapshot()['status'],'READY');self.android.actions.clear()
        for _ in range(8):self.tick()
        self.assertEqual(self.android.actions,[])
    def test_invalid_boot_readback_prevents_writes_even_for_a_new_saved_revision(self):
        self.ready()
        for identity,uptime,user in [('bad',300,'RUNNING_UNLOCKED'),(SECOND,float('nan'),'RUNNING_UNLOCKED'),(SECOND,300,'unknown')]:
            with self.subTest(identity=identity,uptime=uptime,user=user):
                self.android.boot_id=identity;self.android.uptime=uptime;self.android.user=user
                self.android.brightness=50;self.store.revision+=1;self.android.actions.clear();self.tick()
                self.assertEqual(self.android.actions,[]);self.assertNotEqual(self.link.snapshot()['status'],'READY')
                self.assertNotEqual(self.panel.snapshot()['status'],'APPLIED')
    def test_completed_boot_restores_both_lost_transports_with_live_dashboard(self):
        self.ready();self.android.reboot(uptime=70);self.android.mappings.clear()
        for _ in range(4):self.tick()
        self.assertEqual(self.android.mappings,{'tcp:54321':'tcp:54321','tcp:8765':'tcp:8765'})
        self.assertEqual(self.android.foreground,OURS);self.assertEqual(self.android.brightness,217)
        self.assertEqual(self.link.snapshot()['status'],'READY')

    def test_usb_offline_then_online_restores_same_boot_with_preserved_mappings(self):
        self.ready();self.android.online=False;self.tick()
        self.assertEqual(self.link.snapshot()['status'],'UNAVAILABLE')
        self.android.online=True;self.android.foreground=HOME;self.android.brightness=212
        for _ in range(4):self.tick()
        self.assertEqual(self.android.foreground,OURS);self.assertEqual(self.android.brightness,217)
        self.assertEqual(self.link.snapshot()['status'],'READY')

    def test_explicit_resume_restores_same_boot_without_stealing_foreign_foreground(self):
        self.ready();request=getattr(self.link,'request_recovery',None)
        self.assertIsNotNone(request,'System resume does not request cooler verification')
        self.android.foreground='com.example.other/.MainActivity';self.android.brightness=212
        request();self.tick();self.assertEqual(self.android.foreground,'com.example.other/.MainActivity')
        self.android.foreground=HOME
        for _ in range(4):self.tick()
        self.assertEqual(self.android.foreground,OURS);self.assertEqual(self.android.brightness,217)

if __name__=='__main__':unittest.main()
