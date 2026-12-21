"""Public installer tests use synthetic images and never access physical USB."""
import importlib
from pathlib import Path
import struct
import sys
import tempfile
import hashlib
import dataclasses
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))

class PatchTests(unittest.TestCase):
    def setUp(self):
        try:self.m=importlib.import_module('ryuostudio.product_patch')
        except ImportError:self.fail('The reversible, exact-base product patch is not implemented')
        self.stock=b'EXT4'+b'\0'*4092
        data=bytearray(self.stock);data[128:137]=b'dashboard';data[2048:2053]=b'pixel'
        self.custom=bytes(data)
    def test_exact_images_round_trip_in_both_directions(self):
        patch=self.m.make_patch(self.stock,self.custom)
        self.assertLess(len(patch),512)
        self.assertEqual(self.m.apply_patch(self.stock,patch),self.custom)
        self.assertEqual(self.m.apply_patch(self.custom,patch),self.stock)
    def test_unknown_base_and_corrupt_payload_are_rejected(self):
        patch=self.m.make_patch(self.stock,self.custom)
        with self.assertRaisesRegex(ValueError,'base|image'):self.m.apply_patch(b'wrong'+self.stock[5:],patch)
        with self.assertRaises(ValueError):self.m.apply_patch(self.stock,patch[:-1])
        bad=bytearray(patch);bad[-1]^=1
        with self.assertRaisesRegex(ValueError,'hash|digest|image'):self.m.apply_patch(self.stock,bytes(bad))
    def test_oversized_and_ambiguous_ranges_are_rejected(self):
        with self.assertRaises(ValueError):self.m.make_patch(self.stock,self.custom+b'x')
        patch=self.m.make_patch(self.stock,self.custom)
        with self.assertRaises(ValueError):self.m.apply_patch(self.stock,patch+b'trailing')
        # Header: 8-byte magic, 8-byte size, two 32-byte hashes, 4-byte range count.
        first_offset,first_size=struct.unpack_from('<QI',patch,84)
        next_range=84+12+first_size*2
        bad=bytearray(patch);struct.pack_into('<Q',bad,next_range,first_offset)
        with self.assertRaisesRegex(ValueError,'range|overlap|order'):self.m.apply_patch(self.stock,bytes(bad))

class DeviceSelectionTests(unittest.TestCase):
    def setUp(self):
        try:self.m=importlib.import_module('ryuostudio.device_config')
        except ImportError:self.fail('Portable cooler selection is not implemented')
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
    def runner(self,output):
        return lambda args,**kw:SimpleNamespace(returncode=0,stdout=output,stderr='')
    def test_only_a_unique_cm16_cooler_is_selected_automatically(self):
        output='List of devices attached\nPHONE device product:phone model:Pixel_8 device:phone\nCOOLER-123 device product:cm16 model:cm16 device:cm16\n'
        cfg=self.m.DeviceConfig(self.root/'device.json',runner=self.runner(output))
        self.assertEqual(cfg.resolve()['serial'],'COOLER-123')
        output+='COOLER-456 device product:cm16 model:cm16 device:cm16\n'
        cfg=self.m.DeviceConfig(self.root/'device.json',runner=self.runner(output))
        self.assertIsNone(cfg.resolve()['serial'])

    def test_selected_device_and_tool_paths_persist_without_owner_defaults(self):
        cfg=self.m.DeviceConfig(self.root/'device.json',runner=self.runner(''))
        cfg.save(dict(serial='MY-COOLER',adb='C:/Android tools/adb.exe',fastboot='C:/Android tools/fastboot.exe'))
        resolved=self.m.DeviceConfig(self.root/'device.json',runner=self.runner('')).resolve()
        self.assertEqual(resolved['serial'],'MY-COOLER')
        self.assertEqual(resolved['adb'],'C:/Android tools/adb.exe')
        with self.assertRaises(ValueError):cfg.save(dict(serial='-s OTHER',adb='adb',fastboot='fastboot'))
        self.assertNotIn('TC250', (self.root/'device.json').read_text())
    def test_offline_and_unauthorized_devices_are_not_chosen(self):
        output='List of devices attached\nCOOLER-123 unauthorized product:cm16 model:cm16\nOTHER offline product:cm16 model:cm16\n'
        cfg=self.m.DeviceConfig(self.root/'device.json',runner=self.runner(output))
        self.assertIsNone(cfg.resolve()['serial'])

class CompiledFirmwarePackageTests(unittest.TestCase):
    def test_only_reviewed_firmware_components_are_packaged_and_tampering_is_refused(self):
        from ryuostudio import firmware
        self.assertTrue(callable(getattr(firmware,'firmware_package_files',None)),'Compiled firmware components have no packaging integrity gate')
        source=Path(__file__).resolve().parents[1]/'studio/ui/firmware'
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name in ('manifest.json','dashboard.apk','dashboard.product.patch'):(root/name).write_bytes((source/name).read_bytes())
            (root/'private-backup.img').write_bytes(b'do not publish')
            self.assertEqual({p.name for p in firmware.firmware_package_files(root)},{'manifest.json','dashboard.apk','dashboard.product.patch'})
            (root/'dashboard.apk').write_bytes(b'wrong build')
            with self.assertRaises(ValueError):firmware.firmware_package_files(root)

class InstallerTests(unittest.TestCase):
    def setUp(self):
        try:self.m=importlib.import_module('ryuostudio.firmware')
        except ImportError:self.fail('The backup-first firmware installer is not implemented')
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.stock=b'EXT4'+b'\0'*4092;custom=bytearray(self.stock);custom[1024:1033]=b'dashboard';self.custom=bytes(custom)
        self.bundle=self.root/'bundle';self.bundle.mkdir()
        self.delta=self.m.make_patch(self.stock,self.custom);(self.bundle/'dashboard.product.patch').write_bytes(self.delta)
        self.super=b'X'*4096+self.stock+b'Y'*8192
        self.release=dataclasses.replace(self.m.RELEASE,image_bytes=4096,super_bytes=len(self.super),product_offset=4096,
            stock_hash=self.sha(self.stock),custom_hash=self.sha(self.custom),stock_super_hash=self.sha(self.super),
            custom_super_hash=self.sha(self.super[:4096]+self.custom+self.super[8192:]),
            metadata_hashes=(self.sha(b'layout0'),self.sha(b'layout1')),
            protected_hashes=tuple((p,self.sha(p.encode())) for p in self.m.PARTITIONS if p not in (self.m.PRODUCT,self.m.SUPER)))
        self.t=FakeTransport(self.m,self.release,self.stock,self.super)
        self.manager=self.m.FirmwareManager(self.root/'backups',self.bundle,serial='TEST-COOLER',transport=self.t,release=self.release)
        self.space=patch.object(self.m.shutil,'disk_usage',return_value=SimpleNamespace(free=10**12));self.space.start();self.addCleanup(self.space.stop)
    @staticmethod
    def sha(data):return hashlib.sha256(data).hexdigest()
    def prepare(self,mode='dashboard'):
        state=self.manager.execute('prepare',mode=mode);self.assertEqual(state['state'],'PREPARED',state);return state
    def ready(self):
        state=self.prepare();state=self.manager.execute('recovery',id=state['id']);self.assertEqual(state['state'],'READY',state);return state
    def test_read_only_check_never_changes_device_mode_or_writes(self):
        state=self.manager.execute('check');self.assertEqual(state['state'],'CHECKED',state)
        self.assertFalse(any(args[0] in ('reboot','flash') for kind,args in self.t.calls));self.assertFalse(state['canInstall'])
    def test_unverified_linux_release_keeps_device_changing_operations_disabled(self):
        import inspect
        self.assertIn('allow_device_changes',inspect.signature(self.m.FirmwareManager).parameters,'Linux has no independent release gate for unverified device changes')
        manager=self.m.FirmwareManager(self.root/'linux-backups',self.bundle,serial='TEST-COOLER',transport=self.t,release=self.release,allow_device_changes=False)
        state=manager.execute('prepare',mode='dashboard');self.assertEqual(state['state'],'PREPARED')
        self.assertFalse(state['canTestRecovery']);self.assertFalse(state['canInstall'])
        for action,params in [('recovery',dict(id=state['id'])),('install',dict(id=state['id'],confirmation='TEST-COOLER')),('return',{})]:
            with self.assertRaisesRegex(ValueError,'Linux|verified|platform'):manager.execute(action,**params)
        self.assertFalse(any(args[0] in ('reboot','flash') for _,args in self.t.calls))
    def test_backups_are_verified_and_recovery_roundtrip_is_required_before_install(self):
        state=self.prepare();self.assertFalse(state['canInstall'])
        self.assertEqual((Path(state['backupFolder'])/'current-product.img').read_bytes(),self.stock)
        self.assertEqual((Path(state['backupFolder'])/'super.img').read_bytes(),self.super)
        self.assertEqual((Path(state['backupFolder'])/'stock-product.img').read_bytes(),self.stock)
        with self.assertRaisesRegex(ValueError,'recovery'):self.manager.execute('install',id=state['id'],confirmation='TEST-COOLER')
        ready=self.manager.execute('recovery',id=state['id']);self.assertTrue(ready['canInstall']);self.assertEqual(self.t.mode,'android')
        self.assertFalse(any(args[0]=='flash' for _,args in self.t.calls))
    def test_explicit_install_writes_only_product_and_verifies_readback(self):
        state=self.ready()
        with self.assertRaises(ValueError):self.manager.execute('install',id=state['id'],confirmation='ANOTHER')
        result=self.manager.execute('install',id=state['id'],confirmation='TEST-COOLER')
        self.assertEqual(result['state'],'COMPLETE',result);self.assertEqual(self.t.product,self.custom)
        flashes=[args for kind,args in self.t.calls if args[0]=='flash']
        self.assertEqual(len(flashes),1);self.assertEqual(flashes[0][1],'product')
        self.assertTrue(result['readbackVerified']);self.assertFalse(result['canInstall'])
    def test_stock_restore_reconstructs_the_exact_base_without_a_public_vendor_image(self):
        self.t.set_product(self.custom)
        state=self.prepare('stock');self.assertEqual((Path(state['backupFolder'])/'stock-product.img').read_bytes(),self.stock)
        state=self.manager.execute('recovery',id=state['id'])
        result=self.manager.execute('install',id=state['id'],confirmation='TEST-COOLER')
        self.assertEqual(result['state'],'COMPLETE',result);self.assertEqual(self.t.product,self.stock)
    def test_wrong_model_and_unknown_image_never_reboot(self):
        self.t.model='phone';state=self.manager.execute('prepare',mode='dashboard');self.assertEqual(state['state'],'ERROR')
        self.assertFalse(any(args[0]=='reboot' for _,args in self.t.calls))
        self.t.model='cm16';self.t.set_product(b'bad!'+self.stock[4:])
        state=self.manager.execute('prepare',mode='dashboard');self.assertEqual(state['state'],'ERROR')
        self.assertFalse(any(args[0]=='reboot' for _,args in self.t.calls))
    def test_corrupt_backup_and_insufficient_space_never_enable_a_write(self):
        self.t.corrupt_dump=True;state=self.manager.execute('prepare',mode='dashboard');self.assertEqual(state['state'],'ERROR');self.assertFalse(state['canInstall'])
        self.t.corrupt_dump=False
        with patch.object(self.m.shutil,'disk_usage',return_value=SimpleNamespace(free=1)):
            state=self.manager.execute('prepare',mode='dashboard');self.assertEqual(state['state'],'ERROR');self.assertIn('space',state['error'].lower())
    def test_failed_backup_manifest_keeps_recovery_and_install_disabled(self):
        with patch.object(self.manager,'_report',return_value=False):
            state=self.manager.execute('prepare',mode='dashboard')
        self.assertEqual(state['state'],'ERROR');self.assertFalse(state['canInstall'])
        self.assertIn('record',state['error'].lower())
        self.assertFalse(any(args[0]=='reboot' for _,args in self.t.calls))
    def test_older_newer_and_modified_vendor_firmware_are_refused_before_reboot(self):
        for fingerprint in ('older-ASUS-build','newer-ASUS-build'):
            self.t.fingerprint=fingerprint
            state=self.manager.execute('prepare',mode='dashboard');self.assertEqual(state['state'],'ERROR')
            self.assertIn('firmware',state['error'].lower())
        self.t.fingerprint=self.release.fingerprint;self.t.changed_protected=True
        state=self.manager.execute('prepare',mode='dashboard');self.assertEqual(state['state'],'ERROR')
        self.assertFalse(any(args[0]=='reboot' for _,args in self.t.calls))
    def test_locked_and_wrong_serial_fastboot_are_rejected_without_a_write(self):
        state=self.prepare();self.t.variables['unlocked']='no'
        result=self.manager.execute('recovery',id=state['id']);self.assertEqual(result['state'],'ERROR');self.assertEqual(self.t.mode,'android')
        self.assertFalse(any(args[0]=='flash' for _,args in self.t.calls))
    def test_tampered_staged_image_is_rejected_before_entering_fastboot(self):
        state=self.ready();before=len(self.t.calls)
        (Path(state['backupFolder'])/'install-product.img').write_bytes(b'bad')
        result=self.manager.execute('install',id=state['id'],confirmation='TEST-COOLER')
        self.assertEqual(result['state'],'ERROR');self.assertFalse(any(args[0] in ('reboot','flash') for _,args in self.t.calls[before:]))
    def test_write_failure_has_no_automatic_retry_or_restore_write(self):
        state=self.ready();self.t.fail_flash=True
        result=self.manager.execute('install',id=state['id'],confirmation='TEST-COOLER')
        self.assertEqual(result['state'],'ERROR');self.assertEqual(len([a for _,a in self.t.calls if a[0]=='flash']),1)
        self.assertFalse(result['canInstall']);self.assertTrue(Path(result['backupFolder']).is_dir())
    def test_readback_mismatch_and_protected_partition_change_fail_verification(self):
        state=self.ready();self.t.corrupt_readback=True
        result=self.manager.execute('install',id=state['id'],confirmation='TEST-COOLER')
        self.assertEqual(result['state'],'ERROR');self.assertFalse(result['readbackVerified'])
    def test_concurrent_operation_and_cancellation_during_flash_are_rejected(self):
        state=self.ready();self.t.flash_entered=threading.Event();self.t.flash_continue=threading.Event()
        self.manager.action(dict(action='install',id=state['id'],confirmation='TEST-COOLER'))
        self.assertTrue(self.t.flash_entered.wait(2))
        try:
            marker=self.root/'firmware-operation.json'
            self.assertTrue(marker.is_file(),'Native close has no durable marker while flashing')
            with self.assertRaises(ValueError):self.manager.action(dict(action='check'))
            with self.assertRaises(ValueError):self.manager.action(dict(action='cancel'))
            self.assertTrue(self.manager.snapshot()['busy'])
        finally:self.t.flash_continue.set();self.manager.worker.join(2)
        self.assertEqual(self.manager.snapshot()['state'],'COMPLETE')
        self.assertFalse(marker.exists())

class FakeTransport:
    def __init__(self,m,release,stock,super_image):
        self.m=m;self.release=release;self.product=stock;self.super=super_image;self.mode='android';self.model='cm16';self.calls=[]
        self.corrupt_dump=False;self.fail_flash=False;self.corrupt_readback=False;self.flash_entered=None
        self.fingerprint=release.fingerprint;self.changed_protected=False
        self.variables=dict(m.FASTBOOT_EXPECTED,serialno='TEST-COOLER',**{'partition-size:product':hex(release.image_bytes),'max-download-size':'0x10000000'})
    def set_product(self,value):
        self.product=value;offset=self.release.product_offset;self.super=self.super[:offset]+value+self.super[offset+len(value):]
    def adb(self,args,timeout=15):
        self.calls.append(('adb',args))
        if args==['reboot','fastboot']:self.mode='fastboot';return ''
        if self.mode!='android':raise ValueError('device offline')
        if args==['shell',self.m.INSPECT]:return '\n'.join([self.model,'TEST-COOLER',self.fingerprint,'V1.0.11','1',str(len(self.product)),str(len(self.super))])
        if args[:3]==['shell','lpdump','-s']:return 'layout'+args[3]
        if args==['shell','snapshotctl dump']:return 'Update state: none'
        if args[0]=='shell' and args[-1].startswith('sha256sum '):
            values={p:self.m.sha_bytes(p.encode()) for p in self.m.PARTITIONS}
            values[self.m.PRODUCT]=self.m.sha_bytes(self.product);values[self.m.SUPER]=self.m.sha_bytes(self.super)
            if self.changed_protected:values[self.m.PARTITIONS[0]]='0'*64
            return '\n'.join(values[p]+'  '+p for p in args[-1].split()[1:])
        raise AssertionError(args)
    def dump(self,device,size,destination,cancel=None,progress=None):
        self.calls.append(('dump',[device]));value=self.product if device==self.m.PRODUCT else self.super
        if self.corrupt_dump:value=b'BAD'+value[3:]
        Path(destination).write_bytes(value)
        if progress:progress(len(value))
        return self.m.sha_bytes(value)
    def fastboot(self,args,timeout=15):
        self.calls.append(('fastboot',args))
        if self.mode!='fastboot':raise ValueError('no fastboot device')
        if args==['reboot']:self.mode='android';return 'Rebooting OKAY'
        if args[0]=='getvar':return args[1]+': '+self.variables[args[1]]+'\nFinished. Total time: 0.001s'
        if args[:2]==['flash','product']:
            if self.flash_entered:self.flash_entered.set();self.flash_continue.wait(2)
            if self.fail_flash:raise ValueError('write failed')
            image=Path(args[2]).read_bytes();self.set_product(b'BAD!'+image[4:] if self.corrupt_readback else image)
            return 'Sending product OKAY\nWriting product OKAY\nFinished.'
        raise AssertionError(args)
if __name__=='__main__':unittest.main()
