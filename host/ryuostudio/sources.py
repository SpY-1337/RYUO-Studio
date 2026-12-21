"""Read-only upstream GPU/InfoHub/Windows sources, with monotonic cache age."""
import copy
import ctypes
from datetime import datetime
import errno
import json
import math
import os
from pathlib import Path
import shutil
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, HTTPRedirectHandler, build_opener
from urllib.parse import urlsplit

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,request,fp,code,message,headers,new_url):
        return None

def reject_constant(value):
    raise ValueError('Nonfinite upstream JSON: '+value)

def number(value, low=0, high=1e15, positive=False):
    return value if type(value) in (int,float) and math.isfinite(value) and low<=value<=high and (not positive or value>0) else None

def empty_system(status='UNAVAILABLE', age=None, error=None):
    return dict(status=status,source='ASUS InfoHub STATE log',sourceAgeMs=age,error=error,
                cpu=dict(temperatureC=None,packageTemperatureC=None,loadPercent=None,usagePercent=None,voltageV=None,powerW=None,speedMHz=None),
                motherboard=dict(temperatureC=None,chipsetTemperatureC=None),fans=[],
                memory=dict(loadPercent=None,temperatureC=None),
                disk=dict(activityPercent=None,temperatureC=None,readBytesPerSecond=None,writeBytesPerSecond=None))

def current_log():
    return Path(os.environ.get('APPDATA',str(Path.home()/'AppData/Roaming')))/'rog_infohub/logs'/(datetime.now().strftime('%Y-%m-%d')+'.log')

def _infohub_record(path):
    with path.open('rb') as stream:
        stream.seek(0,2); stream.seek(max(0,stream.tell()-1024*1024)); tail=stream.read(1024*1024).decode('utf-8','replace')
        # Inspect the file we opened, even if InfoHub renamed it during rotation.
        modified= os.fstat(stream.fileno()).st_mtime*1000
    for line in reversed(tail.splitlines()):
        line=line.strip()
        if not line.startswith('body: {'): continue
        try: candidate=json.loads(line[6:])
        except (ValueError,TypeError): continue
        if (isinstance(candidate,dict) and isinstance(candidate.get('cpu'),dict) and isinstance(candidate.get('fans'),list)
                and type(candidate.get('timestamp')) is int and candidate['timestamp']>0):
            return candidate,modified
    return None,modified

def read_infohub(path=None, now_ms=None):
    path=Path(path) if path else current_log(); observed=time.time()*1000 if now_ms is None else now_ms
    try:
        # A new log briefly has no complete STATE at the 16 MiB rotation.
        # Only the matching archive is eligible, and its original ages still apply.
        for rotation,path in enumerate((path,path.with_name(path.stem+'.old'+path.suffix))):
            try: data,modified=_infohub_record(path)
            except FileNotFoundError: continue
            if data is not None: break
        else:
            raise ValueError('No complete timestamped CPU/fan STATE in the last MiB')
        age=observed-data['timestamp']; log_age=observed-modified
        if age < -1000 or log_age < -1000: return empty_system('CLOCK_MISMATCH',round(age))
        if age>3000 or log_age>3000: return empty_system('STALE',round(max(age,log_age)))
        result=empty_system('LIVE',max(0,round(age)))
        if rotation: result['rotationFallback']=True
        cpu=data['cpu']; board=data.get('motherboard') or {}; memory=data.get('memory') or {}; disk=data.get('disk') or {}
        result['cpu']=dict(temperatureC=number(cpu.get('temperature'),high=150,positive=True),
                           packageTemperatureC=number(cpu.get('temperaturePackage'),high=150,positive=True),
                           loadPercent=number(cpu.get('load'),high=100),usagePercent=number(cpu.get('usage'),high=100),
                           voltageV=number(cpu.get('voltage'),high=5,positive=True),powerW=number(cpu.get('power'),high=2000),
                           speedMHz=number(cpu.get('speedAverage'),high=15000))
        result['motherboard']=dict(temperatureC=number(board.get('temperature'),high=150,positive=True),chipsetTemperatureC=number(board.get('chipsetTemperature'),high=150,positive=True))
        result['fans']=[dict(name=fan['name'][:80],rpm=number(fan.get('value'),high=50000)) for fan in data['fans'][:64] if isinstance(fan,dict) and isinstance(fan.get('name'),str)]
        result['memory']=dict(loadPercent=number(memory.get('load'),high=100),temperatureC=number(memory.get('temperature'),high=150,positive=True))
        result['disk']['activityPercent']=number(disk.get('activity'),high=100)
        result['disk']['temperatureC']=number(disk.get('temperature'),high=150,positive=True)
        usable=any(value is not None for group in ('cpu','motherboard','memory','disk') for value in result[group].values()) or any(f['rpm'] is not None for f in result['fans'])
        if not usable:return empty_system(error='No usable InfoHub metrics')
        return result
    except (OSError,ValueError,TypeError,AttributeError) as error:
        return empty_system(error=str(error))

def read_storage():
    if os.name!='nt': return []
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.GetDriveTypeW.argtypes=[ctypes.c_wchar_p]; kernel.GetDriveTypeW.restype=ctypes.c_uint
    result=[]; mask=kernel.GetLogicalDrives()
    for index in range(26):
        path=chr(65+index)+':\\'
        if mask & (1<<index) and kernel.GetDriveTypeW(path)==3:
            try:
                usage=shutil.disk_usage(path)
                result.append(dict(id=path[:2],path=path,totalBytes=usage.total,usedBytes=usage.used,freeBytes=usage.free))
            except OSError: pass
    return result

def is_connection_refused(error):
    if isinstance(error,HTTPError): return False
    reason=error.reason if isinstance(error,URLError) else error
    return isinstance(reason,ConnectionRefusedError) or (isinstance(reason,OSError) and (reason.errno==errno.ECONNREFUSED or getattr(reason,'winerror',None)==10061))

class StudioSampler:
    def __init__(self,log_path=None,clock=time.monotonic,collector_url='http://127.0.0.1:8765/api/snapshot',platform_sources=None,collector_identity=None,linux_pin_error=None):
        address=urlsplit(collector_url)
        if address.scheme!='http' or address.hostname!='127.0.0.1' or address.username or address.password or address.path!='/api/snapshot' or address.query or address.fragment:
            raise ValueError('Collector must be the literal loopback snapshot endpoint')
        self.collector_url=collector_url
        self.log_path=log_path; self.clock=clock; self._lock=threading.Lock()
        self._gpu=None; self._gpu_at=None; self._gpu_error='Waiting for collector'; self._system=empty_system(); self._system_at=None; self._storage=[]; self._storage_at=None
        self._identity=None;self._sequence=None;self._source_floor=None
        self.opener=build_opener(ProxyHandler({}),NoRedirect())
        if platform_sources is None and os.name!='nt':
            from .linux_sources import LinuxSources
            platform_sources=LinuxSources()
        self.platform_sources=platform_sources;self._gpu_sensors=None
        self.collector_identity=collector_identity;self.linux_pin_error=linux_pin_error

    def publish_gpu(self,data,acquired_at,error=None):
        with self._lock:
            receipt=acquired_at
            if data is not None and self.collector_identity is not None and (data.get('collectorPid'),data.get('sessionId'))!=self.collector_identity:
                data=None;error='Frame does not belong to the owned Linux collector'
            if data is not None and data.get('status')=='LIVE':
                valid=(type(data.get('collectorPid')) is int and data['collectorPid']>0 and isinstance(data.get('sessionId'),str) and 0<len(data['sessionId'])<=200
                       and type(data.get('sequence')) is int and data['sequence']>=0 and number(data.get('sourceAgeMs')) is not None)
                if not valid:data=None;error='Invalid collector identity or source age'
                else:
                    identity=(data['collectorPid'],data['sessionId']);sequence=data['sequence'];estimate=acquired_at-data['sourceAgeMs']/1000
                    if identity==self._identity and sequence<self._sequence:
                        data=None;error='Out-of-order collector frame'
                    else:
                        if identity==self._identity and sequence==self._sequence:self._source_floor=min(self._source_floor,estimate)
                        else:self._identity=identity;self._sequence=sequence;self._source_floor=estimate
                        receipt=min(acquired_at,self._source_floor+data['sourceAgeMs']/1000)
            self._gpu=copy.deepcopy(data);self._gpu_at=receipt;self._gpu_error=error
            if self.platform_sources is not None and self.collector_identity is not None and data is not None and data.get('status')=='LIVE' and data.get('pinSourceOk') is True:
                from pinmon.linux import normalize_bdf
                gpu=data.get('gpu');bdf=normalize_bdf(gpu.get('pciBusId')) if isinstance(gpu,dict) else None
                if bdf is not None:self.platform_sources.gpu_id=bdf

    def collect_gpu_once(self,on_refused=None):
        captured=self.clock()
        if self.platform_sources is not None and self.collector_identity is None:
            self.publish_gpu(None,captured,self.linux_pin_error or 'Native Linux pin collector is not running; no foreign feed was adopted');return
        try:
            with self.opener.open(self.collector_url,timeout=.8) as response:
                raw=response.read(131073)
            if len(raw)>131072: raise ValueError('Collector response too large')
            data=json.loads(raw,parse_constant=reject_constant)
            if not isinstance(data,dict) or type(data.get('schemaVersion')) is not int or data['schemaVersion']!=1: raise ValueError('Unsupported collector schema')
            self.publish_gpu(data,captured)
        except Exception as error:
            self.publish_gpu(None,captured,str(error))
            # Recovery checks their own port/child ownership. Timeouts and
            # malformed responses must not permanently suppress those checks.
            if on_refused:on_refused()

    def collect_host_once(self):
        captured=self.clock()
        if self.platform_sources is None:system=read_infohub(self.log_path);storage=read_storage();gpu_sensors=None
        else:system=self.platform_sources.read_system();storage=self.platform_sources.read_storage();gpu_sensors=self.platform_sources.read_gpu()
        with self._lock:self._system=system;self._system_at=captured;self._storage=storage;self._storage_at=captured;self._gpu_sensors=gpu_sensors

    def collect_infohub_once(self):
        """Refresh an existing Windows log, without requesting any hardware read."""
        captured=self.clock();system=read_infohub(self.log_path)
        with self._lock:self._system=system;self._system_at=captured

    def collect_storage_once(self):
        captured=self.clock();storage=read_storage()
        with self._lock:self._storage=storage;self._storage_at=captured

    def snapshot(self):
        with self._lock:
            now=self.clock(); gpu=copy.deepcopy(self._gpu); system=copy.deepcopy(self._system)
            host_elapsed=max(0,round((now-self._system_at)*1000)) if self._system_at is not None else None
            storage_elapsed=max(0,round((now-self._storage_at)*1000)) if self._storage_at is not None else None
            if system['status']=='LIVE':
                system['sourceAgeMs']+=host_elapsed
                if system['sourceAgeMs']>3000:
                    label=system['source'];system=empty_system('STALE',system['sourceAgeMs']);system['source']=label
            gpu_sensors=copy.deepcopy(self._gpu_sensors)
            if gpu_sensors is not None and gpu_sensors.get('status')=='LIVE':
                gpu_sensors['sourceAgeMs']+=host_elapsed
                if gpu_sensors['sourceAgeMs']>3000:gpu_sensors.update(status='STALE',gpu=None)
            return dict(studioSchemaVersion=1,sampledAtMs=round(time.time()*1000),gpuSnapshot=gpu,gpuSensors=gpu_sensors,
                        capabilities=dict(platform='linux' if self.platform_sources is not None else 'windows',sixPinCurrents=('linux-native' if self.collector_identity is not None else 'unsupported') if self.platform_sources is not None else 'nvapi',gpuSensors='nvidia-smi' if self.platform_sources is not None else 'collector'),
                        bridgeAgeMs=max(0,round((now-self._gpu_at)*1000)) if self._gpu_at is not None else None,
                        gpuError=self._gpu_error,system=system,storageAgeMs=storage_elapsed,
                        storage=copy.deepcopy(self._storage) if storage_elapsed is not None and storage_elapsed<=3000 else [])

    def run(self,stop,on_refused=None):
        def loop(read,host=False,interval=1):
            while not stop.is_set():
                start=self.clock()
                try:read()
                except Exception as error:
                    if host:
                        with self._lock:self._system=empty_system(error=str(error))
                    else:self.publish_gpu(None,start,str(error))
                stop.wait(max(.05,interval-(self.clock()-start)))
        workers=[threading.Thread(target=loop,args=(lambda:self.collect_gpu_once(on_refused),False,.2),daemon=True)]
        if self.platform_sources is None:
            # InfoHub writes about once a second. A one-second cache can retain
            # the previous STATE for another full cycle and exhaust the Android
            # freshness budget despite a newer STATE already being on disk.
            workers += [threading.Thread(target=loop,args=(self.collect_infohub_once,True,.2),daemon=True),
                        threading.Thread(target=loop,args=(self.collect_storage_once,),daemon=True)]
        else:
            workers.append(threading.Thread(target=loop,args=(self.collect_host_once,True),daemon=True))
        for worker in workers:worker.start()
        stop.wait()
        for worker in workers:worker.join(timeout=.8)
        if self.platform_sources is not None and not workers[1].is_alive() and hasattr(self.platform_sources,'close'):
            self.platform_sources.close()
