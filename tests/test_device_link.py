from pathlib import Path
from types import SimpleNamespace
import sys
import threading
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))


class DeviceLinkTests(unittest.TestCase):
    def runner(self,identity='cm16\nTEST-COOLER',existing=False,version=5):
        calls=[];state={'mapped':existing}
        def run(args,**kwargs):
            calls.append(args);tail=args[3:]
            if tail==['get-state']:out='device'
            elif tail==['shell','cat /proc/sys/kernel/random/boot_id; cat /proc/uptime; getprop sys.boot_completed; am get-started-user-state 0']:out='11111111-1111-4111-8111-111111111111\n300.00 500.00\n1\nRUNNING_UNLOCKED'
            elif tail==['shell','dumpsys','activity','activities']:out='topResumedActivity=ActivityRecord{abc u0 local.ryuo.pinmon/.MainActivity} t12}'
            elif tail==['shell','getprop ro.product.model; getprop ro.serialno']:out=identity
            elif tail==['shell','getprop ro.product.model; getprop ro.serialno; cat /proc/sys/kernel/random/boot_id; cat /proc/uptime; getprop sys.boot_completed; am get-started-user-state 0']:out=identity+'\n11111111-1111-4111-8111-111111111111\n300.00 500.00\n1\nRUNNING_UNLOCKED'
            elif tail==['shell','dumpsys','package','local.ryuo.pinmon']:out=f'versionCode={version} targetSdk=33\nversionName=0.{version}.0'
            elif tail==['reverse','--list']:out='TEST-COOLER tcp:54321 tcp:54321' if state['mapped'] else ''
            elif tail==['reverse','--no-rebind','tcp:54321','tcp:54321']:state['mapped']=True;out=''
            elif tail==['reverse','--remove','tcp:54321']:state['mapped']=False;out=''
            elif tail[:3]==['shell','am','start']:out='Starting: Intent'
            else:raise AssertionError(tail)
            return SimpleNamespace(returncode=0,stdout=out,stderr='')
        return run,calls,state
    def link(self,run):
        from ryuostudio.device_link import DeviceLink
        return DeviceLink('TEST-COOLER',adb='adb',runner=run)
    def test_selected_identity_maps_only_read_only_port_and_releases_owned_mapping(self):
        run,calls,state=self.runner();link=self.link(run);link.connect(54321);self.assertTrue(state['mapped']);self.assertTrue(link.close());self.assertFalse(state['mapped']);self.assertFalse(any('tcp:8765' in call for call in calls));self.assertTrue(any('--activity-reorder-to-front' in call for call in calls))
    def test_streaming_dashboard_uses_the_same_owned_link(self):
        run,calls,state=self.runner(version=6);link=self.link(run);link.connect(54321);self.assertTrue(state['mapped']);self.assertTrue(link.close());self.assertFalse(state['mapped'])
    def test_standalone_dashboard_v8_uses_the_existing_verified_link(self):
        run,calls,state=self.runner(version=8);link=self.link(run);link.connect(54321);self.assertTrue(state['mapped']);self.assertTrue(link.close())
        run,calls,state=self.runner(version=9);link=self.link(run);link.connect(54321);self.assertTrue(state['mapped']);self.assertTrue(link.close())
        run,calls,state=self.runner(version=10);link=self.link(run);link.connect(54321);self.assertTrue(state['mapped']);self.assertTrue(link.close())
        run,calls,state=self.runner(version=12)
        with self.assertRaises(RuntimeError):self.link(run).connect(54321)
        self.assertFalse(any('reverse' in call or 'am' in call for call in calls))
    def test_background_library_v11_uses_the_verified_read_only_link(self):
        run,calls,state=self.runner(version=11);link=self.link(run);link.connect(54321)
        self.assertTrue(state['mapped']);self.assertTrue(link.close());self.assertFalse(state['mapped'])
    def test_wrong_identity_never_maps_or_starts_an_app(self):
        run,calls,state=self.runner('other\nTEST-COOLER');link=self.link(run)
        with self.assertRaises(RuntimeError):link.connect(54321)
        self.assertTrue(link.close());self.assertFalse(any('reverse' in call or 'am' in call for call in calls))
    def test_older_dashboard_is_rejected_before_mapping_new_artwork(self):
        run,calls,state=self.runner(version=4)
        with self.assertRaises(RuntimeError):self.link(run).connect(54321)
        self.assertFalse(any('reverse' in call or 'am' in call for call in calls))
    def test_preexisting_mapping_is_preserved_even_when_its_target_matches(self):
        run,calls,state=self.runner(existing=True);link=self.link(run)
        with self.assertRaises(RuntimeError):link.connect(54321)
        self.assertTrue(link.close());self.assertTrue(state['mapped']);self.assertFalse(any('--remove' in call for call in calls))
    def test_invalid_serial_and_reserved_port_are_rejected(self):
        from ryuostudio.device_link import DeviceLink
        with self.assertRaises(ValueError):DeviceLink('bad serial')
        run,calls,state=self.runner()
        with self.assertRaises(ValueError):self.link(run).connect(8765)
        self.assertEqual(calls,[])

    def test_reconnects_missing_owned_studio_mapping_and_keeps_pin_feed_unowned(self):
        run,calls,state=self.runner();link=self.link(run)
        link.step(54321);self.assertEqual(link.snapshot()['status'],'READY')
        count=len([c for c in calls if 'am' in c]);link.step(54321)
        self.assertEqual(len([c for c in calls if 'am' in c]),count)
        state['mapped']=False;link.step(54321)
        self.assertTrue(state['mapped']);self.assertEqual(len([c for c in calls if 'am' in c]),count+1)
        self.assertFalse(any('tcp:8765' in c for c in calls));self.assertTrue(link.close())

    def test_unavailable_device_recovers_and_foreign_mapping_remains_untouched(self):
        run,calls,state=self.runner();offline=[True]
        def flaky(args,**kwargs):
            if offline[0]:return SimpleNamespace(returncode=1,stdout='',stderr='offline')
            return run(args,**kwargs)
        link=self.link(flaky);link.step(54321)
        self.assertEqual(link.snapshot()['status'],'UNAVAILABLE');self.assertFalse(state['mapped'])
        offline[0]=False;link.step(54321);self.assertEqual(link.snapshot()['status'],'READY');link.close()
        run,calls,state=self.runner(existing=True);link=self.link(run);link.step(54321)
        self.assertEqual(link.snapshot()['status'],'UNAVAILABLE');self.assertTrue(state['mapped'])
        self.assertFalse(any('--remove' in c or 'am' in c for c in calls))

    def test_stop_during_mapping_never_launches_and_cleanup_releases_only_owned_port(self):
        run,calls,state=self.runner();stop=threading.Event()
        def interrupted(args,**kwargs):
            result=run(args,**kwargs)
            if '--no-rebind' in args:stop.set()
            return result
        link=self.link(interrupted);deadline=threading.Timer(1,stop.set);deadline.start()
        try:link.run(54321,stop)
        finally:deadline.cancel()
        self.assertFalse(any('am' in c for c in calls));self.assertTrue(state['mapped'])
        self.assertTrue(link.close());self.assertFalse(state['mapped'])

    def test_automatic_link_uses_selected_windows_cooler_but_not_desktop_preview_or_linux_without_selection(self):
        from ryuostudio.device_link import studio_device_link
        display=SimpleNamespace(serial='TEST-COOLER',adb='selected-adb')
        link=studio_device_link('nt',display)
        self.assertEqual((link.serial,link.adb),(display.serial,display.adb))
        self.assertIsNone(studio_device_link('nt',None))
        self.assertIsNone(studio_device_link('posix',display))
        self.assertEqual(studio_device_link('posix',None,serial=display.serial,adb='linux-adb').adb,'linux-adb')

    def test_owned_pin_feed_is_mapped_and_partial_failure_rolls_back(self):
        for occupied in (False,True):
            calls=[];mapped={'tcp:8765':'tcp:9999'} if occupied else {}
            def run(args,**kwargs):
                tail=args[3:];calls.append(tail)
                if tail==['get-state']:out='device'
                elif tail==['shell','cat /proc/sys/kernel/random/boot_id; cat /proc/uptime; getprop sys.boot_completed; am get-started-user-state 0']:out='11111111-1111-4111-8111-111111111111\n300.00 500.00\n1\nRUNNING_UNLOCKED'
                elif tail==['shell','dumpsys','activity','activities']:out='topResumedActivity=ActivityRecord{abc u0 local.ryuo.pinmon/.MainActivity} t12}'
                elif tail==['shell','getprop ro.product.model; getprop ro.serialno']:out='cm16\nTEST-COOLER'
                elif tail==['shell','getprop ro.product.model; getprop ro.serialno; cat /proc/sys/kernel/random/boot_id; cat /proc/uptime; getprop sys.boot_completed; am get-started-user-state 0']:out='cm16\nTEST-COOLER\n11111111-1111-4111-8111-111111111111\n300.00 500.00\n1\nRUNNING_UNLOCKED'
                elif tail[:3]==['shell','dumpsys','package']:out='versionCode=5 targetSdk=33'
                elif tail==['reverse','--list']:out='\n'.join('TEST-COOLER '+a+' '+b for a,b in mapped.items())
                elif tail[:2]==['reverse','--no-rebind']:mapped[tail[2]]=tail[3];out=''
                elif tail[:2]==['reverse','--remove']:mapped.pop(tail[2]);out=''
                elif tail[:3]==['shell','am','start']:out='Starting: Intent'
                else:raise AssertionError(tail)
                return SimpleNamespace(returncode=0,stdout=out)
            link=self.link(run)
            if occupied:
                with self.assertRaises(RuntimeError):link.connect(54321,pin_port=8765)
                self.assertEqual(mapped,{'tcp:8765':'tcp:9999'})
                self.assertFalse(any(c[:2]==['reverse','--remove'] and c[-1]=='tcp:8765' for c in calls))
            else:
                link.connect(54321,pin_port=8765);self.assertEqual(mapped,{'tcp:54321':'tcp:54321','tcp:8765':'tcp:8765'})
                mapped.pop('tcp:54321');link.step(54321,pin_port=8765)
                self.assertEqual(mapped,{'tcp:54321':'tcp:54321','tcp:8765':'tcp:8765'})
                self.assertEqual(link.snapshot()['status'],'READY')
                self.assertTrue(link.close());self.assertEqual(mapped,{})

    def test_matching_preexisting_pin_mapping_is_reused_without_taking_ownership(self):
        from test_cooler_reboot import Android
        android=Android();link=self.link(android)
        link.step(54321,pin_port=8765)
        self.assertEqual(link.snapshot()['status'],'READY')
        self.assertEqual(android.mappings,{'tcp:8765':'tcp:8765','tcp:54321':'tcp:54321'})
        self.assertTrue(link.close());self.assertEqual(android.mappings,{'tcp:8765':'tcp:8765'})

    def test_lost_borrowed_pin_mapping_is_recreated_after_android_reboot(self):
        from test_cooler_reboot import Android
        android=Android();link=self.link(android);link.step(54321,pin_port=8765)
        self.assertEqual(link.snapshot()['status'],'READY')
        android.reboot(uptime=70);android.mappings.clear()
        for _ in range(3):android.advance(6);link.step(54321,pin_port=8765)
        self.assertEqual(link.snapshot()['status'],'READY')
        self.assertEqual(android.mappings,{'tcp:8765':'tcp:8765','tcp:54321':'tcp:54321'})
        self.assertTrue(link.close());self.assertEqual(android.mappings,{})


if __name__=='__main__':unittest.main()
