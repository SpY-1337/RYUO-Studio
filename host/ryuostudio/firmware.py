"""Guided, exact-base cm16 product update using the device's supported fastbootd.

Only the reviewed logical product is writable. Vendor partitions, boot policy,
kernel, drivers and panel configuration are preserved. Unknown bases fail closed.
"""
from dataclasses import dataclass
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from .device_config import valid_serial,tool_path
from .product_patch import make_patch,apply_patch
from .compatibility_report import collect_report,validate_report,MESSAGES as REPORT_MESSAGES

PRODUCT='/dev/block/mapper/product'
SUPER='/dev/block/by-name/super'
PARTITIONS=tuple('/dev/block/mapper/'+p for p in ('system','vendor','product','odm','system_ext','vendor_dlkm','odm_dlkm','system_dlkm'))+tuple('/dev/block/by-name/'+p for p in ('boot','recovery','vbmeta','dtbo','uboot','super'))
INSPECT='getprop ro.product.model; getprop ro.serialno; getprop ro.build.fingerprint; getprop ro.build.display.id; getprop sys.boot_completed; blockdev --getsize64 '+PRODUCT+'; blockdev --getsize64 '+SUPER
FASTBOOT_EXPECTED={'is-userspace':'yes','product':'cm16','unlocked':'yes','is-logical:product':'yes','has-slot:product':'no','super-partition-name':'super','partition-type:product':'raw','current-slot':''}
PROTECTED=(
('/dev/block/mapper/system','c079c89391bf9b259e794119e09fa388ada827805097e9cf5e829b7f07d72b9a'),
('/dev/block/mapper/vendor','dd12236e02e965741d8c8954af8d8073901f4fd7696dde3c8453a8e00d9fc26e'),
('/dev/block/mapper/odm','4c6bba64757afe5d0ff0ed4ea7cebfbc7b2aba967e513bdedcf8cb0ade1460f0'),
('/dev/block/mapper/system_ext','1b39ddf89d3f39f495cce5cacadb2f75a466db34cd7597f07b596fb2f076bfeb'),
('/dev/block/mapper/vendor_dlkm','1bbef8cf0ce2cc4d5387eef009819d713d4c785b1429aa4279384ac952713513'),
('/dev/block/mapper/odm_dlkm','e2e791fa35e24eac24ee989d64354e8f4dab6e0b1f39fc4560dae16e03526343'),
('/dev/block/mapper/system_dlkm','a182587d4e1fbfe3c217026c223c7a2eb1f1de8b15040e9f337a5bc2d694d1a6'),
('/dev/block/by-name/boot','a63ba4612e4595c49967b227294495aa92a2fb388997504e8c6db017363a12c4'),
('/dev/block/by-name/recovery','35ad0b934e52f85cc060049ceb3fb7bf6486420e6551d7fbf4a006e3fe67ca8c'),
('/dev/block/by-name/vbmeta','76ff77959f2451ee3838de5b2d90a0e21017345cac4f7ce56c9da7a630edc752'),
('/dev/block/by-name/dtbo','d639d1236c2906b144fe3d16a0b8ee462024b1bb6792fe32336dc5793ad71137'),
('/dev/block/by-name/uboot','2e3386eec5b47c9ba7b4509af1070b4455a350728e2f789c5c64df7d9d76bed7'))

@dataclass(frozen=True)
class ReviewedRelease:
    image_bytes:int=19738624
    super_bytes:int=2516582400
    product_offset:int=2234936*512
    stock_hash:str='5bf01f21125e8fd75f3dc456967fcf966a9481cbc0bd5c085a785d2d67997ee4'
    custom_hash:str='4adfa5d0606f94700a0e6d0e759ccd170e0a617907e4c392f758aff976bb38fe'
    stock_super_hash:str='9227ad0e3f22ef04cfeb1c6ce19b74fb88a65a875325439a2a45d0be11143085'
    custom_super_hash:str='77dccaecdb3b4cbee10fc33bb21a2b14ccd8009bb06e445fb581123348f39474'
    fingerprint:str='rockchip/cm16/cm16:13/TQ3C.230805.001.B2/eng.server.20261114.100507:user/release-keys'
    metadata_hashes:tuple=('487e4d9a35d175ed66d1876dfd5ffd5dede16c8c363fd80c59a6760785155b48','e42bcdfc0702708136eac1052b5c4268ad6dc9ac4de0b1697201a7419b8a4e42')
    protected_hashes:tuple=PROTECTED
RELEASE=ReviewedRelease()

def require(condition,message):
    if not condition:raise ValueError(message)
def sha_bytes(value):return hashlib.sha256(value).hexdigest()
def sha_file(path):
    path=Path(path);require(not path.is_symlink() and path.is_file(),'Backup or image is missing or linked')
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(4*1024*1024),b''):h.update(chunk)
    return h.hexdigest()
def utc():return datetime.now(timezone.utc).isoformat()

def firmware_package_files(root):
    root=Path(root);manifest=root/'manifest.json'
    require(not root.is_symlink() and not manifest.is_symlink() and manifest.is_file() and manifest.stat().st_size<=65536,'Compiled firmware manifest is unavailable')
    value=json.loads(manifest.read_text(encoding='utf-8'))
    require(value.get('format')=='ryuo-firmware-delta' and value.get('version')==1 and value.get('stockProductSha256')==RELEASE.stock_hash and value.get('customProductSha256')==RELEASE.custom_hash,'Compiled firmware manifest differs from the reviewed release')
    expected={'dashboard.apk':(57861,'f51411f406d38fabe7991ce7e259a3d01e6454c4fcf20362794b40b818e826bf'),'dashboard.product.patch':(107974,'d82bfc32fce4e2e94571c175d8ad59e3d484766bdfd991adb67327c5bb6b9472')}
    rows=value.get('files');require(type(rows) is list and len(rows)==2,'Invalid firmware component list')
    require({row.get('file') for row in rows if type(row) is dict}==set(expected),'Unexpected firmware component')
    for row in rows:
        size,digest=expected[row['file']];path=root/row['file']
        require(row.get('bytes')==size and row.get('sha256')==digest and path.stat().st_size==size and sha_file(path)==digest,'Compiled firmware component differs from the reviewed release')
    return [manifest,*[root/name for name in sorted(expected)]]

class Transport:
    def __init__(self,serial,adb=None,fastboot=None):
        require(valid_serial(serial),'Select a cooler before checking firmware')
        self.serial=serial;self.adb_path=tool_path('adb',adb);self.fastboot_path=tool_path('fastboot',fastboot)
    def run(self,program,args,timeout):
        result=subprocess.run([program,'-s',self.serial,*args],capture_output=True,text=True,timeout=timeout,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        require(result.returncode==0,'Selected cooler command failed. Check USB, platform tools and the fastboot driver.')
        require(len(result.stdout)+len(result.stderr)<131072,'Unexpected device response')
        return result.stdout+result.stderr
    def adb(self,args,timeout=15):return self.run(self.adb_path,args,timeout)
    def fastboot(self,args,timeout=15):return self.run(self.fastboot_path,args,timeout)
    def dump(self,device,size,destination,cancel=None,progress=None):
        require(device in (PRODUCT,SUPER),'This backup path is not supported')
        destination=Path(destination);require(not destination.exists() and not destination.is_symlink(),'Backup output already exists')
        written=0;h=hashlib.sha256();expired=threading.Event()
        with tempfile.TemporaryFile() as errors:
            process=subprocess.Popen([self.adb_path,'-s',self.serial,'exec-out','cat',device],stdout=subprocess.PIPE,stderr=errors,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
            def expire():expired.set();process.kill()
            timer=threading.Timer(600,expire);timer.start()
            try:
                with destination.open('xb') as stream:
                    while True:
                        if cancel is not None and cancel.is_set():raise ValueError('Backup cancelled; no firmware was written')
                        chunk=process.stdout.read(1024*1024)
                        if not chunk:break
                        written+=len(chunk);require(written<=size,'Device returned more than the reviewed partition size')
                        stream.write(chunk);h.update(chunk)
                        if progress:progress(written)
                    stream.flush();os.fsync(stream.fileno())
                require(process.wait(timeout=5)==0 and not expired.is_set() and written==size,'Backup incomplete; nothing will be flashed')
            finally:
                timer.cancel()
                if process.poll() is None:process.kill()
                process.wait(timeout=5);process.stdout.close()
        return h.hexdigest()

class FirmwareManager:
    def __init__(self,root,bundle,serial=None,adb=None,fastboot=None,transport=None,release=RELEASE,operation_lock=None,maintenance=None,on_resume=None,enabled=True,allow_device_changes=True):
        self.root=Path(root);self.bundle=Path(bundle);self.serial=serial;self.release=release
        self.transport=transport or (Transport(serial,adb,fastboot) if serial else None)
        self.operation_lock=operation_lock or threading.RLock();self.maintenance=maintenance or threading.Event();self.on_resume=on_resume
        self.enabled=enabled;self.lock=threading.Lock();self.cancel=threading.Event();self.worker=None;self.prepared=None
        self.allow_device_changes=allow_device_changes
        self.compatibility_report=None
        self.marker=self.root.parent/'firmware-operation.json';self._operation_id=None
        self.state=dict(state='IDLE',busy=False,canInstall=False,canCancel=False,id=None,error=None,message='Check compatibility before preparing an installation.',backupFolder=None,readbackVerified=False)
    def snapshot(self):
        with self.lock:return dict(self.state,serial=self.serial,enabled=self.enabled and self.serial is not None,deviceChangesSupported=self.allow_device_changes,model='ASUS ROG RYUO IV SLC 360 ARGB',testedBase='ASUS V1.0.11 / 20261114.100507',receiver='0.11.0',compatibilityReport=None if self.compatibility_report is None else validate_report(self.compatibility_report))
    def publish(self,state,message,**values):
        with self.lock:self.state.update(state=state,message=message,**values)
    def _reserve(self,action,params):
        require(self.enabled and self.transport is not None,'Select a cm16 cooler and restart Studio first. Firmware installation is disabled in desktop previews.')
        expected={'report':set(),'check':set(),'prepare':{'mode'},'recovery':{'id'},'install':{'id','confirmation'},'return':set()}
        require(action in expected and set(params)==expected[action],'Invalid firmware request')
        if action in ('recovery','install','return'):require(self.allow_device_changes,'Native Linux device changes are not enabled until this platform has verified hardware acceptance. Use the tested Windows installer.')
        if action=='prepare':require(params['mode'] in ('dashboard','stock'),'Choose dashboard installation or exact stock restore')
        with self.lock:
            require(not self.state['busy'],'A firmware operation is already running')
            if action in ('recovery','install'):
                require(self.prepared is not None and params['id']==self.prepared['id'],'Prepare verified backups first')
            if action=='install':
                require(self.prepared.get('recoveryTested') is True and time.monotonic()-self.prepared.get('testedAt',0)<600,'Complete the recovery test again before installing')
                require(params['confirmation']==self.serial,'Type the selected cooler serial to confirm this installation')
            self._claim_marker()
            if action in ('prepare','check','report'):
                self.prepared=None;self.state.update(id=None,backupFolder=None,canTestRecovery=False)
            if action=='report':self.compatibility_report=None
            self.state.update(busy=True,canInstall=False,canCancel=action in ('check','prepare','report'),error=None,readbackVerified=False)
        self.cancel.clear();self.maintenance.set()
    def action(self,value):
        require(type(value) is dict and isinstance(value.get('action'),str),'Choose a firmware action')
        params={k:v for k,v in value.items() if k!='action'};action=value['action']
        if action=='cancel':
            require(not params,'Invalid cancellation request')
            with self.lock:require(self.state['busy'] and self.state['canCancel'],'This step cannot be cancelled; keep USB and power connected')
            self.cancel.set();return self.snapshot()
        self._reserve(action,params)
        self.worker=threading.Thread(target=self._work,args=(action,params),daemon=False);self.worker.start();return self.snapshot()
    def execute(self,action,**params):
        self._reserve(action,params);return self._work(action,params)
    def _work(self,action,params):
        try:
            with self.operation_lock:
                if action=='report':
                    self.publish('REPORTING','Reading model, build and partition sizes. No recovery, firmware hashing or writes.')
                    report=collect_report(self.transport,self.release,self.cancel)
                    with self.lock:self.compatibility_report=report
                    self.publish('REPORTED',REPORT_MESSAGES[report['assessment']])
                elif action=='check':
                    self.publish('CHECKING','Reading firmware identity, partition hashes and layout. No device writes.');self._probe();self.publish('CHECKED','Exact tested ASUS base verified. Prepare backups next.')
                elif action=='prepare':self._prepare(params['mode'])
                elif action=='recovery':self._recovery()
                elif action=='install':self._install()
                else:
                    self._fastboot_identity();self.transport.fastboot(['reboot']);self._wait_android();self.publish('RETURNED','Cooler returned to Android. No firmware was written.')
        except (OSError,ValueError,subprocess.SubprocessError) as error:
            if self.prepared:self.prepared['recoveryTested']=False
            self.publish('ERROR','Stopped. Keep the verified backup folder. No automatic retry or restore write will occur.',error=str(error),canInstall=False,readbackVerified=False)
        finally:
            self.maintenance.clear()
            with self.lock:self.state.update(busy=False,canCancel=False)
            if self.on_resume and action in ('recovery','install','return'):self.on_resume()
            self._report()
            self._release_marker()
        return self.snapshot()
    def _claim_marker(self):
        require(not self.marker.is_symlink() and not self.marker.exists(),'A previous firmware operation marker remains. Retain its backups and verify recovery before starting another operation.')
        require(not self.marker.parent.is_symlink(),'Linked firmware operation folders are not supported')
        self.marker.parent.mkdir(parents=True,exist_ok=True);identity=uuid.uuid4().hex;created=False
        try:
            with self.marker.open('x',encoding='utf-8') as stream:
                created=True;json.dump(dict(format='ryuo-firmware-operation',version=1,pid=os.getpid(),busy=True,id=identity),stream);stream.flush();os.fsync(stream.fileno())
            self._operation_id=identity
        except OSError:
            if created:self.marker.unlink(missing_ok=True)
            raise ValueError('The native firmware-operation guard could not be saved; no operation was started') from None
    def _release_marker(self):
        try:
            if self.marker.is_symlink() or not self.marker.is_file() or self.marker.stat().st_size>8192:return
            value=json.loads(self.marker.read_text(encoding='utf-8'))
            if value.get('pid')==os.getpid() and value.get('id')==self._operation_id:self.marker.unlink()
        except (OSError,ValueError):pass
    def _probe(self):
        if self.cancel.is_set():raise ValueError('Cancelled before any device write')
        r=self.release;rows=self.transport.adb(['shell',INSPECT]).strip().splitlines()
        require(len(rows)==7 and rows[:2]==['cm16',self.serial],'Selected device is not the expected cm16 cooler')
        require(rows[2]==r.fingerprint and rows[3]=='V1.0.11','Unsupported ASUS firmware. Only the exact tested V1.0.11 / 20261114.100507 base is accepted. Older, newer and modified bases require separate verification.')
        require(rows[4]=='1' and rows[5:]==[str(r.image_bytes),str(r.super_bytes)],'Android is not ready or partition sizes differ')
        require('Update state: none' in self.transport.adb(['shell','snapshotctl dump']),'An Android update or snapshot is active')
        layouts=tuple(self.transport.adb(['shell','lpdump','-s',str(slot),SUPER]).strip() for slot in (0,1))
        require(tuple(sha_bytes(v.encode()) for v in layouts)==r.metadata_hashes,'Unsupported partition layout; no firmware will be written')
        hashes=self._hashes()
        require(hashes[PRODUCT] in (r.stock_hash,r.custom_hash),'Unsupported product firmware hash; no firmware will be written')
        require(hashes[SUPER]==(r.stock_super_hash if hashes[PRODUCT]==r.stock_hash else r.custom_super_hash),'Unsupported full firmware hash; no firmware will be written')
        require(all(hashes.get(p)==h for p,h in r.protected_hashes),'Unsupported vendor/boot firmware hashes; no firmware will be written')
        return hashes
    def _hashes(self):
        output=self.transport.adb(['shell','sha256sum '+' '.join(PARTITIONS)],timeout=180)
        rows=re.findall(r'(?m)^([0-9a-f]{64})\s+(\S+)\s*$',output)
        require(len(rows)==len(PARTITIONS) and {p for _,p in rows}==set(PARTITIONS),'Incomplete device partition hashes')
        return {p:h for h,p in rows}
    def _prepare(self,mode):
        self.publish('CHECKING','Checking the exact ASUS firmware before creating backups.')
        before=self._probe();r=self.release
        require(not self.root.is_symlink(),'Linked backup folders are not supported');self.root.mkdir(parents=True,exist_ok=True)
        require(shutil.disk_usage(self.root).free>=r.super_bytes+4*r.image_bytes+64*1024*1024,'Not enough free disk space for verified firmware backups (allow at least 3 GB)')
        identity=uuid.uuid4().hex;folder=self.root/identity;folder.mkdir()
        self.prepared=dict(id=identity,mode=mode,folder=folder,before=before,recoveryTested=False,files={})
        self.publish('BACKING_UP','Saving product and full super. This can take several minutes; the cooler remains in Android.',id=identity,backupFolder=str(folder),bytesDone=0,bytesTotal=r.image_bytes+r.super_bytes)
        for device,size,name,offset in ((PRODUCT,r.image_bytes,'current-product.img',0),(SUPER,r.super_bytes,'super.img',r.image_bytes)):
            path=folder/name
            copied=self.transport.dump(device,size,path,self.cancel,lambda n:self.publish('BACKING_UP','Saving and hashing the current firmware.',bytesDone=offset+n))
            require(copied==before[device] and sha_file(path)==copied,'Backup hash differs from the device; installation is disabled')
            self.prepared['files'][name]=copied
        require(self._probe()==before,'Device firmware changed during backup')
        current=(folder/'current-product.img').read_bytes();patch=self.bundle/'dashboard.product.patch'
        require(not patch.is_symlink() and patch.is_file() and patch.stat().st_size<=2*1024*1024,'The compiled firmware patch is unavailable')
        other=apply_patch(current,patch.read_bytes())
        stock=current if before[PRODUCT]==r.stock_hash else other
        custom=other if before[PRODUCT]==r.stock_hash else current
        require(sha_bytes(stock)==r.stock_hash and sha_bytes(custom)==r.custom_hash,'Compiled patch does not reconstruct the reviewed firmware')
        target=custom if mode=='dashboard' else stock
        for name,data in (('stock-product.img',stock),('install-product.img',target)):
            with (folder/name).open('xb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
            self.prepared['files'][name]=sha_file(folder/name)
        expected_super=self._future_super(folder/'super.img',current,target)
        require(expected_super==(r.custom_super_hash if mode=='dashboard' else r.stock_super_hash),'The product extent differs from the reviewed full firmware')
        self.prepared.update(targetHash=sha_bytes(target),expectedSuper=expected_super)
        self.prepared['backupVerified']=True
        require(self._report(),'The backup transaction record could not be saved; installation is disabled')
        self.publish('PREPARED','Backups and exact image verified. Test recovery before installation.' if self.allow_device_changes else 'Read-only preparation verified. Native Linux recovery and firmware writes remain disabled until hardware acceptance.',mode=mode,imageSha256=sha_bytes(target),alreadyInstalled=before[PRODUCT]==sha_bytes(target),canTestRecovery=self.allow_device_changes)
    def _future_super(self,path,current,target):
        h=hashlib.sha256();remaining=self.release.product_offset
        with path.open('rb') as stream:
            while remaining:
                chunk=stream.read(min(4*1024*1024,remaining));require(bool(chunk),'Truncated super backup');h.update(chunk);remaining-=len(chunk)
            require(stream.read(len(current))==current,'Logical product does not match the reviewed physical extent')
            h.update(target)
            for chunk in iter(lambda:stream.read(4*1024*1024),b''):h.update(chunk)
        return h.hexdigest()
    def _verify_files(self):
        require(self.prepared is not None and self.prepared.get('backupVerified') is True,'Prepare verified backups first')
        report=self.prepared['folder']/'transaction.json'
        require(not report.is_symlink() and report.is_file() and report.stat().st_size<=131072,'The backup transaction record is missing')
        record=json.loads(report.read_text(encoding='utf-8'))
        require(record.get('id')==self.prepared['id'] and record.get('files')==self.prepared['files'] and record.get('before')==self.prepared['before'],'The backup transaction record changed')
        for name,digest in self.prepared['files'].items():require(sha_file(self.prepared['folder']/name)==digest,'A prepared backup or installation image changed')
    def _getvar(self,key):
        output=self.transport.fastboot(['getvar',key],timeout=3)
        rows=re.findall(r'(?m)^(?:\(bootloader\)[ \t]*)?'+re.escape(key)+r':[ \t]*([^\r\n]*)',output)
        require(len(rows)==1,'Fastboot did not return the required '+key)
        return rows[0].strip()
    def _fastboot_identity(self):
        require(self._getvar('serialno')==self.serial and self._getvar('product')=='cm16' and self._getvar('is-userspace')=='yes','Selected device is not cm16 userspace fastbootd')
    def _fastboot_ready(self):
        deadline=time.monotonic()+60
        while True:
            try:self._fastboot_identity();break
            except (OSError,ValueError,subprocess.SubprocessError):
                if time.monotonic()>=deadline:raise ValueError('Userspace fastbootd is unavailable. Check the signed USB driver, then use Return to Android. No firmware was written.')
                time.sleep(.5)
        for key,wanted in FASTBOOT_EXPECTED.items():require(self._getvar(key)==wanted,'Unsupported fastbootd '+key+' state. Installation refused.')
        try:size=int(self._getvar('partition-size:product'),0);maximum=int(self._getvar('max-download-size'),0)
        except ValueError:raise ValueError('Invalid fastboot partition size response') from None
        require(size==self.release.image_bytes and maximum>=size,'Fastboot product/download size differs')
    def _wait_android(self):
        deadline=time.monotonic()+150
        while True:
            try:
                rows=self.transport.adb(['shell',INSPECT],timeout=4).strip().splitlines()
                if len(rows)==7 and rows[:2]==['cm16',self.serial] and rows[4]=='1':return
            except (OSError,ValueError,subprocess.SubprocessError):pass
            if time.monotonic()>=deadline:raise ValueError('Android return timed out. Keep USB and power connected; retain the backup folder.')
            time.sleep(.5)
    def _roundtrip(self,write=False):
        attempted=False
        try:
            self.publish('ENTERING_RECOVERY','Rebooting only the selected cooler into userspace fastbootd.');attempted=True
            self.transport.adb(['reboot','fastboot']);self._fastboot_ready()
            if write:
                require(sha_file(self.prepared['folder']/'install-product.img')==self.prepared['targetHash'],'The installation image changed while entering recovery')
                self.publish('WRITING','Writing the verified logical product. Do not close Studio or disconnect power/USB.',canCancel=False)
                result=self.transport.fastboot(['flash','product',str(self.prepared['folder']/'install-product.img')],timeout=180)
                require('OKAY' in result and 'FAILED' not in result,'Fastboot did not confirm the product write')
            self.publish('RETURNING','Returning the selected cooler to Android.');self.transport.fastboot(['reboot']);attempted=False;self._wait_android()
        finally:
            if attempted:
                # A normal reboot is the only automatic recovery action. Never
                # retry a write, unlock a bootloader or change verification.
                try:self._fastboot_identity();self.transport.fastboot(['reboot'],timeout=10);self._wait_android()
                except (OSError,ValueError,subprocess.SubprocessError):pass
    def _recovery(self):
        self._verify_files();require(self._probe()==self.prepared['before'],'Device changed since backup; prepare again')
        self._roundtrip();require(self._probe()==self.prepared['before'],'Recovery round trip changed the device baseline')
        self.prepared.update(recoveryTested=True,testedAt=time.monotonic())
        self.publish('READY','Recovery round trip passed. Review the target and type its serial to install.',canInstall=True)
    def _install(self):
        self._verify_files();require(self._probe()==self.prepared['before'],'Device changed since recovery test; prepare again')
        same=self.prepared['targetHash']==self.prepared['before'][PRODUCT]
        if not same:self._roundtrip(write=True)
        self.publish('VERIFYING','Verifying complete product readback, protected partitions, full super and both metadata slots.')
        actual=self._probe();expected=dict(self.prepared['before']);expected.update({PRODUCT:self.prepared['targetHash'],SUPER:self.prepared['expectedSuper']})
        require(actual==expected,'Firmware readback or protected partition verification failed; keep the backup folder')
        readback=self.prepared['folder']/'readback-product.img'
        copied=self.transport.dump(PRODUCT,self.release.image_bytes,readback)
        require(copied==self.prepared['targetHash']==sha_file(readback),'Independent product readback differs')
        self.prepared['recoveryTested']=False
        self.publish('COMPLETE','Already installed; full verification passed.' if same else 'Installation and independent readback verified. Studio will reconnect with the saved layout and brightness.',canInstall=False,readbackVerified=True,alreadyInstalled=same)
    def _report(self):
        if not self.prepared:return False
        folder=self.prepared['folder'];report=folder/'transaction.json';temporary=folder/'transaction.pending'
        value={k:str(v) if isinstance(v,Path) else v for k,v in self.prepared.items() if k!='testedAt'}
        value.update(updatedUtc=utc(),serial=self.serial,status=self.snapshot())
        try:
            if report.is_symlink() or temporary.is_symlink():return False
            with temporary.open('x',encoding='utf-8') as stream:json.dump(value,stream,indent=2);stream.write('\n');stream.flush();os.fsync(stream.fileno())
            os.replace(temporary,report)
            return True
        except OSError:return False
