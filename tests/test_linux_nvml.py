import ctypes as ct
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))


class Function:
    def __init__(self,call):self.call=call
    def __call__(self,*args):return self.call(*args)


class LinuxNvmlTests(unittest.TestCase):
    def test_selected_bus_and_per_fan_rpm_preserve_zero_and_unsupported_values(self):
        from ryuostudio.linux_nvml import LinuxFans,FanSpeedInfo
        buses=[]
        def handle(bus,out):buses.append(bus);ct.cast(out,ct.POINTER(ct.c_void_p))[0]=99;return 0
        def count(handle,out):ct.cast(out,ct.POINTER(ct.c_uint32))[0]=2;return 0
        def rpm(handle,out):
            info=ct.cast(out,ct.POINTER(FanSpeedInfo)).contents
            self.assertEqual(info.version,(1<<24)|12)
            info.speed=0 if info.fan==0 else 650
            return 0 if info.fan==0 else 3
        def percent(handle,fan,out):ct.cast(out,ct.POINTER(ct.c_uint32))[0]=0 if fan==0 else 30;return 0
        library=SimpleNamespace(**{name:Function(fn) for name,fn in {'nvmlInit_v2':lambda:0,'nvmlShutdown':lambda:0,'nvmlDeviceGetHandleByPciBusId_v2':handle,'nvmlDeviceGetNumFans':count,'nvmlDeviceGetFanSpeedRPM':rpm,'nvmlDeviceGetFanSpeed_v2':percent}.items()})
        reader=LinuxFans(loader=lambda name:library);fans=reader.read('00000000:01:00.0');reader.close()
        self.assertEqual(buses,[b'00000000:01:00.0']);self.assertEqual(fans,[dict(fan=1,rpm=0,percent=0),dict(fan=2,rpm=None,percent=30)])
    def test_missing_nvml_never_invents_a_fan_speed(self):
        from ryuostudio.linux_nvml import LinuxFans
        def missing(name):raise OSError('not installed')
        reader=LinuxFans(loader=missing);self.assertEqual(reader.read('0000:01:00.0'),[]);reader.close()
    def test_smi_selected_pci_bus_is_used_for_fans(self):
        from ryuostudio.linux_sources import LinuxSources
        class Fans:
            def read(self,bus):self.bus=bus;return [dict(fan=1,rpm=600,percent=30)]
        fans=Fans();run=lambda *a,**k:SimpleNamespace(returncode=0,stdout='GPU, 55, 150, 30, 31, 00000000:01:00.0\n')
        source=LinuxSources(smi='nvidia-smi',runner=run,fans=fans)
        packet=source.read_gpu();self.assertEqual(packet['gpu']['fans'][0]['rpm'],600);self.assertEqual(fans.bus,'00000000:01:00.0')

if __name__=='__main__':unittest.main()
