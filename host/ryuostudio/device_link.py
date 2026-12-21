"""Owned ADB link to the read-only Studio endpoint, for an explicitly selected cooler."""
import os
import re
import shutil
import subprocess
import threading
import time
from .android_boot import BOOT_STATE,parse_boot,SELECTED_STATE,selected_boot

OUR_ACTIVITY='local.ryuo.pinmon/.MainActivity'
STOCK_ACTIVITY='com.baiyi.homeui.hshomeui/.MainActivity'


class LinkStopped(RuntimeError):pass


def studio_device_link(platform,display,serial=None,adb=None,operation_lock=None,maintenance=None):
    options=dict(operation_lock=operation_lock,maintenance=maintenance)
    if serial:return DeviceLink(serial,adb=adb,display=display,**options)
    if platform=='nt' and display is not None:return DeviceLink(display.serial,adb=display.adb,display=display,**options)
    return None


class DeviceLink:
    def __init__(self,serial,adb=None,runner=subprocess.run,display=None,clock=None,operation_lock=None,maintenance=None):
        if not isinstance(serial,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,127}',serial):raise ValueError('Select an explicit device serial')
        self.serial=serial;self.adb=adb or shutil.which('adb') or 'adb';self.runner=runner;self.port=None;self.owned=False;self.owned_ports=[];self.reused_ports=set()
        if display is not None and display.serial!=serial:raise ValueError('Brightness and link must select the same cooler')
        self.display=display;self.clock=clock or time.monotonic
        self.operation_lock=operation_lock or threading.RLock();self.maintenance=maintenance or threading.Event()
        self._boot_id=None;self._recovering=True;self._recovery_started=None;self._last_restore=None;self._needs_brightness=display is not None
        self._stop=None;self._lock=threading.Lock();self._state=dict(status='CONNECTING',error=None);self._sampled=self.clock();self._resume=threading.Event()
        self._probe_ms=None;self._probe_retries=0
    def request_recovery(self):
        if self._stop is not None and self._stop.is_set():return
        self._resume.set();self.publish('RESTORING','Verifying the cooler after system resume or USB reconnection')
    def publish(self,status,error=None):
        with self._lock:self._state=dict(status=status,error=error);self._sampled=self.clock()
    def snapshot(self):
        with self._lock:state=dict(self._state,ageMs=int((self.clock()-self._sampled)*1000),probeMs=self._probe_ms,probeRetries=self._probe_retries)
        if state['status'] in ('READY','RESTORING') and not 0<=state['ageMs']<=6500:state.update(status='STALE',error='Cooler link status is stale')
        return state
    def command(self,args,timeout=3,cleanup=False):
        if not cleanup and self._stop is not None and self._stop.is_set():raise LinkStopped('Cooler link stopped')
        with self.operation_lock:
            if not cleanup and self._stop is not None and self._stop.is_set():raise LinkStopped('Cooler link stopped')
            r=self.runner([self.adb,'-s',self.serial,*args],capture_output=True,text=True,timeout=timeout,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        if r.returncode or len(r.stdout)>131072:raise RuntimeError('Selected cooler command failed')
        return r.stdout.strip()
    def identity(self,timeout=3,cleanup=False):
        if self.command(['get-state'],timeout,cleanup)!='device' or self.command(['shell','getprop ro.product.model; getprop ro.serialno'],timeout,cleanup).split()!=['cm16',self.serial]:raise RuntimeError('Selected device is not the expected cm16 cooler')
    def mappings(self,timeout=3,cleanup=False):
        return [line.split()[-2:] for line in self.command(['reverse','--list'],timeout,cleanup).splitlines() if len(line.split())>=3]
    def boot(self):
        began=self.clock()
        try:
            try:output=self.command(['shell',SELECTED_STATE])
            except subprocess.TimeoutExpired:
                # Retry only this read-only probe, within the existing health
                # lease. Invalid identity, unplug and writes are never retried.
                self._probe_retries+=1;output=self.command(['shell',SELECTED_STATE],timeout=.6)
            if output.splitlines()[:2]!=['cm16',self.serial]:raise RuntimeError('Selected device is not the expected cm16 cooler')
            boot,_=selected_boot(output,self.serial)
        finally:self._probe_ms=max(0,round((self.clock()-began)*1000))
        if boot.identity!=self._boot_id:
            self._boot_id=boot.identity;self._recovering=True;self._recovery_started=None;self._last_restore=None;self._needs_brightness=self.display is not None
        return boot
    def foreground(self):
        output=self.command(['shell','dumpsys','activity','activities'])
        pattern=r'(?m)^\s*(?:topResumedActivity|mResumedActivity)=ActivityRecord\{[^{}\r\n]*\bu0\s+([A-Za-z0-9_.]+/[A-Za-z0-9_.$]+)(?:\s|\})'
        activities=set(re.findall(pattern,output))
        if len(activities)!=1:raise RuntimeError('Could not verify the cooler foreground activity')
        return activities.pop()
    def launch_dashboard(self):
        self._last_restore=self.clock()
        result=self.command(['shell','am','start','-n',OUR_ACTIVITY,'--ei','studio_port',str(self.port),'--activity-reorder-to-front'])
        if re.search(r'(?m)^\s*(?:Error\b|Exception\b)|SecurityException|Permission Denial',result):raise RuntimeError('Cooler dashboard could not be started')
        self.request_brightness()
    def request_brightness(self):
        if self._stop is not None and self._stop.is_set():raise LinkStopped('Cooler link stopped')
        if self.display is not None:self.display.request_reapply()
        self._needs_brightness=False
    def recovery_due(self):
        now=self.clock()
        if self._recovery_started is None:self._recovery_started=now
        if now-self._recovery_started>90:raise RuntimeError('Cooler reboot restoration timed out; reopen Studio to retry')
        return self._last_restore is None or now-self._last_restore>=5
    def recovery(self,boot):
        if not self._recovering:self.publish('READY');return
        now=self.clock();due=self.recovery_due()
        activity=self.foreground()
        if activity not in (OUR_ACTIVITY,STOCK_ACTIVITY):raise RuntimeError('Cooler recovery paused while another app is open')
        if activity==STOCK_ACTIVITY:
            if due:self.launch_dashboard()
            self.publish('RESTORING','Restoring the dashboard after Android startup');return
        brightness=None if self.display is None else self.display.snapshot()
        applied=brightness is None or (brightness['status']=='APPLIED' and type(brightness.get('ageMs')) is int and 0<=brightness['ageMs']<=6000)
        if self._needs_brightness or not applied and due:
            self.request_brightness();self._last_restore=now
            self.publish('RESTORING','Verifying saved brightness for this Android boot');return
        # ASUS changes its launcher/brightness after boot_completed and unlock.
        # Watch that bounded startup period; never police later manual changes.
        if applied and boot.uptime>=60:self._recovering=False;self.publish('READY')
        else:self.publish('RESTORING','Verifying dashboard and saved brightness while Android startup settles')
    def connect(self,port,pin_port=None):
        if type(port) is not int or not 1024<=port<=65535 or port==8765:raise ValueError('Invalid read-only Studio port')
        if pin_port is not None and (type(pin_port) is not int or pin_port!=8765):raise ValueError('Invalid owned pin feed port')
        self.port=port;boot=self.boot()
        if not boot.ready:self.publish('RESTORING','Waiting for Android to finish booting and unlock');return
        if not self._recovering:
            self._recovering=True;self._recovery_started=None;self._last_restore=None;self._needs_brightness=self.display is not None
        if not self.recovery_due():self.publish('RESTORING','Waiting before retrying cooler reboot restoration');return
        if self.foreground() not in (OUR_ACTIVITY,STOCK_ACTIVITY):raise RuntimeError('Cooler recovery paused while another app is open')
        package=self.command(['shell','dumpsys','package','local.ryuo.pinmon'])
        if not re.search(r'(?m)^\s*versionCode=(?:5|6|7|8|9|10|11)(?:\s|$)',package):raise RuntimeError('Install a supported Android 0.5–0.11 dashboard using the verified firmware procedure first')
        try:
            for selected in ([port,pin_port] if pin_port is not None else [port]):
                remote='tcp:'+str(selected)
                matches=[row for row in self.mappings() if row[0]==remote]
                if selected==pin_port and matches==[[remote,remote]]:
                    self.reused_ports.add(selected);continue
                if matches:raise RuntimeError('An existing device mapping occupies this port and was preserved; restart Studio to allocate another port')
                self.command(['reverse','--no-rebind',remote,remote]);self.owned_ports.append(selected);self.owned=True
                if [remote,remote] not in self.mappings():raise RuntimeError('Device mapping verification failed')
            self.launch_dashboard();self.recovery(boot)
        except LinkStopped:raise
        except Exception:
            self.close();raise
    def step(self,port,pin_port=None):
        try:
            expected=[port,pin_port] if pin_port is not None else [port]
            if self._resume.is_set():
                self._resume.clear();self._recovering=True;self._recovery_started=None;self._last_restore=None;self._needs_brightness=self.display is not None
            try:boot=self.boot()
            except (OSError,subprocess.SubprocessError,RuntimeError,ValueError):self.request_recovery();raise
            if not boot.ready:self.publish('RESTORING','Waiting for Android to finish booting and unlock');return
            if self.owned:
                if set(self.owned_ports)|self.reused_ports!=set(expected):raise RuntimeError('Owned cooler mapping set changed')
                rows=self.mappings()
                for selected in expected:
                    remote='tcp:'+str(selected);matches=[row for row in rows if row[0]==remote]
                    if matches and matches!=[[remote,remote]]:raise RuntimeError('A changed device mapping was preserved')
                if all(['tcp:'+str(p),'tcp:'+str(p)] in rows for p in expected):self.recovery(boot);return
                if not self.close():raise RuntimeError('Owned cooler mappings could not be released before reconnecting')
            self.connect(port,pin_port)
        except LinkStopped:self.publish('STOPPED')
        except (OSError,subprocess.SubprocessError,RuntimeError,ValueError) as error:self.publish('UNAVAILABLE',str(error))
    def run(self,port,stop,pin_port=None):
        self._stop=stop
        while not stop.is_set():
            if not self.maintenance.is_set():
                with self.operation_lock:
                    if not self.maintenance.is_set():self.step(port,pin_port)
            if stop.wait(2):break
        self.publish('STOPPED')
    def close(self):
        if not self.owned:self.reused_ports.clear();return True
        try:
            self.identity(timeout=.5,cleanup=True)
            for port in list(reversed(self.owned_ports)):
                remote='tcp:'+str(port);rows=self.mappings(timeout=.5,cleanup=True)
                if [remote,remote] in rows:self.command(['reverse','--remove',remote],timeout=.5,cleanup=True)
                elif any(row[0]==remote for row in rows):return False
                self.owned_ports.remove(port)
            self.owned=False;self.reused_ports.clear();self.publish('STOPPED');return True
        except (OSError,subprocess.SubprocessError,RuntimeError):return False
