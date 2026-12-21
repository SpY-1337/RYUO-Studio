"""Durable maxima are history, never a cache of live telemetry."""
import json
import copy
import math
import os
from pathlib import Path
import re
import tempfile
import threading
import time


def gpu_identity(gpu):
    if not isinstance(gpu,dict):return None
    bdf=gpu.get('pciBusId')
    if not isinstance(bdf,str) or not re.fullmatch(r'(?:0000)?[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7]',bdf):return None
    if any(type(gpu.get(key)) is not int or not 0<gpu[key]<=0xffffffff for key in ('deviceId','subsystemId')):return None
    return dict(pciBusId=bdf[-12:].lower(),deviceId=gpu['deviceId'],subsystemId=gpu['subsystemId'])


def valid_peak(value):return type(value) in (int,float) and 0<=value<=100 and math.isfinite(value)


class SessionPeaks(list):
    def __init__(self):super().__init__([0.0]*6);self.identity=None
    def select(self,gpu):
        identity=gpu_identity(gpu)
        if identity is None or identity==self.identity:return False
        self.identity=identity;self[:]=[0.0]*6;return True


def default_path():
    root=Path(os.environ.get('LOCALAPPDATA',Path.home()/'AppData'/'Local')) if os.name=='nt' else Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local'/'share'))
    return root/('RYUO Studio' if os.name=='nt' else 'ryuo-studio')/'pin-peaks.json'


class PeakArchive:
    def __init__(self,path,clock=time.monotonic,wall=time.time):
        self.path=Path(path);self.clock=clock;self.wall=wall;self.gpu=None;self.pins=[]
        self.dirty=False;self.next_write=0.;self.error=None
        self.lock=threading.RLock()
        try:
            if self.path.is_symlink() or self.path.stat().st_size>8192:raise ValueError('Invalid peak archive')
            with self.path.open('rb') as stream:raw=stream.read(8193)
            if len(raw)>8192:raise ValueError('Peak archive too large')
            record=json.loads(raw)
            if type(record.get('version')) is not int or record['version']!=1 or gpu_identity(record.get('gpu'))!=record.get('gpu'):raise ValueError('Invalid archive identity')
            pins=record.get('pins');now=self.wall()*1000
            if not isinstance(pins,list) or len(pins)!=6:raise ValueError('Invalid peak channels')
            for index,pin in enumerate(pins,1):
                if not isinstance(pin,dict) or type(pin.get('pin')) is not int or pin['pin']!=index or not valid_peak(pin.get('peakA')) or type(pin.get('atMs')) is not int or not 946684800000<=pin['atMs']<=now+300000:raise ValueError('Invalid historical peak')
                if pin.get('origin','measurement') not in ('measurement','checkpoint'):raise ValueError('Invalid peak origin')
            self.gpu=record['gpu'];self.pins=[dict(pin=p['pin'],peakA=p['peakA'],atMs=p['atMs'],origin=p.get('origin','measurement')) for p in pins]
        except FileNotFoundError:pass
        except (OSError,ValueError,TypeError,AttributeError,KeyError):self.error='Saved peak archive was unavailable or invalid'

    def annotate(self,sample,fresh=True):
        with self.lock:self._annotate(sample,fresh)

    def _annotate(self,sample,fresh=True,origin='measurement'):
        identity=gpu_identity(sample.get('gpu'));pins=sample.get('pins')
        if not fresh or identity is None or not isinstance(pins,list) or len(pins)!=6:return
        if not all(isinstance(p,dict) and type(p.get('pin')) is int and p['pin']==i and valid_peak(p.get('currentA')) for i,p in enumerate(pins,1)):return
        stamp=round(self.wall()*1000)
        if identity!=self.gpu:
            self.gpu=identity;self.pins=[dict(pin=i,peakA=0.,atMs=stamp,origin=origin) for i in range(1,7)];self.dirty=True
        for pin,saved in zip(pins,self.pins):
            if pin['currentA']>saved['peakA']:
                saved.update(peakA=pin['currentA'],atMs=stamp,origin=origin);self.dirty=True
            pin.update(historicalPeakA=saved['peakA'],historicalPeakAtMs=saved['atMs'],historicalPeakOrigin=saved.get('origin','measurement'))
        self.flush()
        if self.error:sample.setdefault('errors',[]).append(self.error)

    def flush(self,force=False):
        with self.lock:self._flush(force)

    def _flush(self,force=False):
        if not self.dirty or not force and self.clock()<self.next_write:return
        self.next_write=self.clock()+5
        temporary=None
        try:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            if self.path.is_symlink():raise OSError('Peak archive is a symlink')
            handle,temporary=tempfile.mkstemp(prefix='.pin-peaks-',suffix='.tmp',dir=self.path.parent)
            with os.fdopen(handle,'w',encoding='utf-8') as stream:
                json.dump(dict(version=1,gpu=self.gpu,pins=self.pins),stream,allow_nan=False);stream.write('\n');stream.flush();os.fsync(stream.fileno())
            os.replace(temporary,self.path);temporary=None;self.dirty=False;self.error=None
        except OSError:self.error='Saved peaks could not be written; live acquisition continues'
        finally:
            if temporary is not None:
                try:os.unlink(temporary)
                except OSError:pass

    def close(self):self.flush(force=True)

    def checkpoint(self,frame):
        """Explicit migration of a verified live reader's session maxima only."""
        if not isinstance(frame,dict) or frame.get('status')!='LIVE' or frame.get('pinSourceOk') is not True or type(frame.get('sourceAgeMs')) not in (int,float) or not 0<=frame['sourceAgeMs']<=3000 or gpu_identity(frame.get('gpu')) is None:
            raise ValueError('A fresh measured GPU snapshot is required for a checkpoint')
        pins=frame.get('pins')
        if not isinstance(pins,list) or len(pins)!=6 or not all(isinstance(p,dict) and type(p.get('pin')) is int and p['pin']==i and valid_peak(p.get('peakA')) for i,p in enumerate(pins,1)):raise ValueError('Six valid session maxima are required')
        record=copy.deepcopy(frame)
        for pin in record['pins']:pin['currentA']=pin['peakA']
        with self.lock:
            self._annotate(record,origin='checkpoint');self._flush(force=True)
            if self.error:raise OSError(self.error)
