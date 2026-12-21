"""A fake sensor subprocess exercises real EOF/thread/archive cleanup, no GPU I/O."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest

class LinuxCollectorShutdownTests(unittest.TestCase):
    def test_orderly_eof_during_slow_acquisition_flushes_already_observed_maximum(self):
        host=Path(__file__).resolve().parents[1]/'host'
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);archive=root/'peaks.json';marker=root/'slow';script=root/'fake-native-collector.py'
            script.write_text('''import sys,time
from pathlib import Path
sys.path.insert(0,HOST)
import pinmon.linux_collector as entry
import ryuostudio.linux_collector as owner
import ryuostudio.linux_sources as sources
owner.native_environment_error=lambda:None
class Reader:
    bdf='0000:01:00.0'
    def __init__(self,*args):self.count=0
    def read(self):
        self.count+=1
        return dict(capturedAtMs=time.time_ns()//1000000,gpu=dict(pciBusId=self.bdf,deviceId=0x2B8510DE,subsystemId=0x89E31043),pins=[dict(pin=i,currentA=9 if self.count==2 else 1,voltageV=12) for i in range(1,7)])
    def close(self):pass
class Backend:
    def __init__(self,**kwargs):self.count=0;self.gpu_id='0'
    def read_gpu(self):
        self.count+=1
        if self.count==3:Path(MARKER).write_text('fake slow acquisition');time.sleep(2)
        return dict(status='LIVE',sourceAgeMs=0,gpu=dict(pciBusId=self.gpu_id,temperatureC=40))
    def close(self):pass
entry.LinuxAstralReader=Reader;sources.LinuxSources=Backend
sys.argv=['fake-collector','--port','0','--parent-pipe','--history',ARCHIVE]
raise SystemExit(entry.main())
'''.replace('HOST',repr(str(host))).replace('MARKER',repr(str(marker))).replace('ARCHIVE',repr(str(archive))))
            child=subprocess.Popen([sys.executable,'-I','-B',str(script)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
            try:
                deadline=time.monotonic()+8
                while not marker.exists() and child.poll() is None and time.monotonic()<deadline:time.sleep(.02)
                self.assertTrue(marker.exists(),'fake reader did not reach the controlled slow call')
                child.stdin.close();child.wait(timeout=7)
                self.assertEqual(child.returncode,0,child.stderr.read())
                self.assertEqual([p['peakA'] for p in json.loads(archive.read_text())['pins']],[9]*6)
            finally:
                if child.poll() is None:child.kill();child.wait(timeout=3)
                child.stdout.close();child.stderr.close()

if __name__=='__main__':unittest.main()
