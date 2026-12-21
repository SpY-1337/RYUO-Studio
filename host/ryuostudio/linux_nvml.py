"""Optional read-only NVML fan queries, selected by nvidia-smi's PCI identity.

NVML reports intended fan RPM; unsupported readings stay null. No fan control
or power/clock-changing APIs are loaded.
"""
import ctypes as ct
import re


class FanSpeedInfo(ct.Structure):
    _fields_=[('version',ct.c_uint32),('fan',ct.c_uint32),('speed',ct.c_uint32)]


class LinuxFans:
    def __init__(self,loader=ct.CDLL):
        self.library=None;self.rpm=None;self.percent=None;library=None;initialized=False
        try:
            library=loader('libnvidia-ml.so.1');library.nvmlInit_v2.restype=ct.c_int
            if library.nvmlInit_v2()!=0:return
            initialized=True
            for name,args in [('nvmlShutdown',[]),('nvmlDeviceGetHandleByPciBusId_v2',[ct.c_char_p,ct.POINTER(ct.c_void_p)]),('nvmlDeviceGetNumFans',[ct.c_void_p,ct.POINTER(ct.c_uint32)])]:
                fn=getattr(library,name);fn.argtypes=args;fn.restype=ct.c_int
            self.rpm=getattr(library,'nvmlDeviceGetFanSpeedRPM',None);self.percent=getattr(library,'nvmlDeviceGetFanSpeed_v2',None)
            if self.rpm is not None:self.rpm.argtypes=[ct.c_void_p,ct.POINTER(FanSpeedInfo)];self.rpm.restype=ct.c_int
            if self.percent is not None:self.percent.argtypes=[ct.c_void_p,ct.c_uint32,ct.POINTER(ct.c_uint32)];self.percent.restype=ct.c_int
            self.library=library
        except (OSError,AttributeError):
            if initialized:
                try:library.nvmlShutdown()
                except (OSError,AttributeError):pass
    def read(self,bus):
        if self.library is None or not isinstance(bus,str) or not re.fullmatch(r'(?:0000)?[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7]',bus):return []
        try:
            device=ct.c_void_p();count=ct.c_uint32()
            if self.library.nvmlDeviceGetHandleByPciBusId_v2(bus.encode('ascii'),ct.byref(device))!=0:return []
            if self.library.nvmlDeviceGetNumFans(device,ct.byref(count))!=0 or count.value>16:return []
            result=[]
            for index in range(count.value):
                info=FanSpeedInfo(version=(1<<24)|ct.sizeof(FanSpeedInfo),fan=index);percentage=ct.c_uint32()
                rpm_ok=self.rpm is not None and self.rpm(device,ct.byref(info))==0 and info.speed<=50000
                percent_ok=self.percent is not None and self.percent(device,index,ct.byref(percentage))==0 and percentage.value<=100
                result.append(dict(fan=index+1,rpm=info.speed if rpm_ok else None,percent=percentage.value if percent_ok else None))
            return result
        except OSError:return []
    def close(self):
        if self.library is not None:
            library,self.library=self.library,None
            try:library.nvmlShutdown()
            except OSError:pass
