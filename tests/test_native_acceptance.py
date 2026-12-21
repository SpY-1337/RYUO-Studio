from pathlib import Path
import json
import platform
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))

class NativeAcceptanceTests(unittest.TestCase):
    def test_read_only_brightness_check_accepts_the_users_saved_percent(self):
        from native_acceptance import report
        def command(args,**kwargs):
            self.assertEqual(args[:3],['adb','-s','test-cooler'])
            values={('get-state',):'device',('shell','getprop ro.product.model; getprop ro.serialno'):'cm16\ntest-cooler',('shell','settings get system screen_brightness; settings get system screen_brightness_mode'):'255\n0'}
            self.assertIn(tuple(args[3:]),values,'Diagnostic attempted a write or unapproved device command')
            return subprocess.CompletedProcess(args,0,values[tuple(args[3:])],'')
        # A hard reader-constructor failure guarantees no GPU hardware is opened.
        with patch('native_acceptance.environment_error',return_value=None),patch('pinmon.linux.LinuxAstralReader',side_effect=RuntimeError('No test hardware')),patch('native_acceptance.subprocess.run',side_effect=command):
            try:result=report(device='test-cooler',expected_brightness=100)
            except TypeError as error:self.fail('Saved brightness cannot be checked: '+str(error))
            self.assertEqual(result['cooler']['status'],'PASS');self.assertEqual(result['cooler']['expectedBrightnessPercent'],100)
            self.assertFalse(result['measured'])
            result=report(device='test-cooler',expected_brightness=85)
            self.assertEqual(result['cooler']['status'],'CHECK_BRIGHTNESS')

    def test_windows_and_wsl_reports_cannot_claim_native_measurements(self):
        from native_acceptance import environment_error
        self.assertIsNotNone(environment_error('Windows','11'))
        self.assertIsNotNone(environment_error('Linux','6.6.87.2-microsoft-standard-WSL2'))
        self.assertIsNone(environment_error('Linux','6.8.0-60-generic'))
        if platform.system()=='Windows' or environment_error():
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/'report.json'
                result=subprocess.run([sys.executable,str(Path(__file__).resolve().parents[1]/'host/native_acceptance.py'),'--output',str(path)],capture_output=True,text=True,timeout=5)
                self.assertEqual(result.returncode,2);report=json.loads(path.read_text())
                self.assertFalse(report['measured']);self.assertEqual(report['gpuPins']['status'],'NOT_TESTED')

if __name__=='__main__':unittest.main()
