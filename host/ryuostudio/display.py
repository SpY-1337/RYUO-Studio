"""Selected-cooler brightness through Android's stock API; no firmware writes."""
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
import time
from .android_boot import BOOT_STATE,parse_boot,SELECTED_STATE,selected_boot

IDENTITY='getprop ro.product.model; getprop ro.serialno'
READBACK='settings get system screen_brightness; settings get system screen_brightness_mode; cat /sys/class/backlight/backlight/brightness /sys/class/backlight/backlight/max_brightness /sys/class/backlight/backlight/actual_brightness'

class Unavailable(RuntimeError):pass
class Stopped(RuntimeError):pass

class PanelBrightness:
    def __init__(self,settings,adb=None,runner=None,clock=time.monotonic,serial=None,operation_lock=None,maintenance=None):
        if not isinstance(serial,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,127}',serial):raise ValueError('Invalid cooler serial')
        self.settings=settings;self.serial=serial;self.adb=str(adb or (Path.home()/'platform-tools/adb.exe' if os.name=='nt' else shutil.which('adb') or 'adb'))
        self.runner=runner or subprocess.run;self.clock=clock;self._lock=threading.Lock();self._attempted=None;self._sampled=None
        self.operation_lock=operation_lock or threading.RLock();self.maintenance=maintenance or threading.Event()
        self._boot_id=None;self._reapply_generation=0
        self._state=dict(status='PENDING',requestedPercent=None,settingsRevision=None,settingPercent=None,driverLevel=None,panelResponse=None,error=None)

    def _command(self,args,stop,timeout=3):
        if stop is not None and stop.is_set():raise Stopped()
        with self.operation_lock:
            if stop is not None and stop.is_set():raise Stopped()
            result=self.runner([self.adb,'-s',self.serial,*args],capture_output=True,text=True,timeout=timeout,
                               creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        if result.returncode!=0:raise Unavailable('Cooler USB connection unavailable')
        if len(result.stdout)>65536:raise ValueError('Unexpected brightness response')
        return result.stdout.strip()

    def _read(self,stop):
        sampled=self.clock();rows=self._command(['shell',READBACK],stop).splitlines()
        return self._parse_readback(rows),sampled

    def _parse_readback(self,rows):
        if len(rows)!=5 or any(re.fullmatch(r'[0-9]+',v) is None for v in rows):raise ValueError('Panel readback unavailable')
        setting,mode,level,maximum,actual_level=map(int,rows)
        if not(0<=setting<=255 and mode in (0,1) and 1<=maximum<=65535 and 0<=level<=maximum and 0<=actual_level<=65535):raise ValueError('Invalid panel readback')
        return dict(setting=setting,settingPercent=max(0,setting-1)/254*100,mode=mode,driverRequest=level,driverMaximum=maximum,driverLevel=actual_level)

    def _publish(self,status,requested,revision,actual=None,error=None,sampled=None,response=None):
        with self._lock:
            self._state=dict(status=status,requestedPercent=requested,settingsRevision=revision,
                             settingPercent=None if actual is None else actual['settingPercent'],
                             driverLevel=None if actual is None else actual['driverLevel'],panelResponse=response,error=error)
            self._sampled=self.clock() if sampled is None else sampled

    def snapshot(self):
        with self._lock:
            data=dict(self._state);age=None if self._sampled is None else int((self.clock()-self._sampled)*1000)
        data['ageMs']=age
        if age is not None and (age<0 or age>6000) and data['status'] not in ('STOPPED','UNAVAILABLE','ERROR'):
            data.update(status='STALE',settingPercent=None,driverLevel=None,error='Brightness status is stale')
        return data

    def request_reapply(self):
        """Invalidate one attempt after the selected link observes reboot recovery."""
        with self._lock:
            self._reapply_generation+=1
            self._state.update(status='PENDING',settingPercent=None,driverLevel=None,panelResponse=None,error=None)
            self._sampled=self.clock()

    def step(self,stop=None):
        requested=None;revision=None
        try:
            if stop is not None and stop.is_set():raise Stopped()
            record=self.settings.snapshot();requested=record['settings']['brightness'];revision=record['revision']
            if type(requested) is not int or not 5<=requested<=100:raise ValueError('Brightness must be a whole percent from 5 to 100')
            if type(revision) is not int or revision<0:raise ValueError('Invalid settings revision')
            with self._lock:generation=self._reapply_generation
            key=(revision,requested,generation)
            sampled=self.clock()
            try:
                output=self._command(['shell',SELECTED_STATE+'; '+READBACK],stop)
                if output.splitlines()[:2]!=['cm16',self.serial]:raise Unavailable('Connected device does not match this cooler')
                boot,rows=selected_boot(output,self.serial,extra=5)
            except Unavailable:self._attempted=None;raise
            if boot.identity!=self._boot_id:self._boot_id=boot.identity;self._attempted=None
            if not boot.ready:
                self._attempted=None
                self._publish('PENDING',requested,revision,error='Waiting for Android to finish booting and unlock')
                return
            actual=self._parse_readback(rows)
            expected=1+math.floor(requested*254/100+.5)
            matches=lambda:actual['mode']==0 and actual['setting']==expected and abs(actual['driverRequest']-expected*actual['driverMaximum']/255)<=actual['driverMaximum']/255+1e-6
            def superseded():
                latest=self.settings.snapshot()
                with self._lock:current_generation=self._reapply_generation
                if (latest['revision'],latest['settings']['brightness'],current_generation)!=key:
                    self._publish('PENDING',latest['settings']['brightness'],latest['revision'],actual,sampled=sampled)
                    return True
                return False
            response='observed'
            if key!=self._attempted:
                if superseded():return
                self._attempted=key
                if not matches():
                    before_level=actual['driverLevel']
                    self._publish('APPLYING',requested,revision,actual,sampled=sampled)
                    if actual['mode']!=0:self._command(['shell','settings','put','system','screen_brightness_mode','0'],stop)
                    if superseded():return
                    self._command(['shell','cmd','display','set-brightness',format(requested/100,'.2f')],stop)
                    actual,sampled=self._read(stop)
                    response='changed' if actual['driverLevel']!=before_level else 'unchanged'
                    if not matches():raise ValueError('Cooler did not confirm the requested brightness')
            if not superseded():self._publish('APPLIED' if matches() else 'CHANGED',requested,revision,actual,sampled=sampled,response=response)
        except Stopped:self._publish('STOPPED',requested,revision)
        except (Unavailable,FileNotFoundError,subprocess.TimeoutExpired) as error:
            message=str(error) if isinstance(error,Unavailable) else 'Cooler brightness connection unavailable'
            self._publish('UNAVAILABLE',requested,revision,error=message)
        except (OSError,ValueError,KeyError,TypeError):
            self._publish('ERROR',requested,revision,error='Could not verify the Android brightness setting. Retry when the cooler is connected.')

    def run(self,stop):
        while not stop.is_set():
            if not self.maintenance.is_set():
                with self.operation_lock:
                    if not self.maintenance.is_set():self.step(stop)
            if stop.wait(2):break

    def release_device_link(self,port):
        # Detach our forward while its host listener is still alive. Closing a
        # mapped listener first hung the Windows ADB server in two hardware runs.
        if type(port) is not int or not 1024<=port<=65535 or port==8765:return False
        remote='tcp:'+str(port)
        try:
            rows=[line.split()[-2:] for line in self._command(['reverse','--list'],None,timeout=1).splitlines() if len(line.split())>=3]
            matches=[row for row in rows if row[0]==remote]
            if not matches or all(row[1]!=remote for row in matches):return True
            if matches!=[[remote,remote]]:return False
            self._command(['reverse','--remove',remote],None,timeout=1)
            return True
        except (OSError,ValueError,Unavailable,subprocess.TimeoutExpired):return False
