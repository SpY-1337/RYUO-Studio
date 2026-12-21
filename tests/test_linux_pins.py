import ctypes as ct
import errno
import os
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'host'))
from pinmon.nvapi import AcquisitionError

RAW = bytes.fromhex('30000064300100c83002012c30030190300401f430050258')


@unittest.skipUnless(os.name == 'posix', 'Linux sysfs paths require a POSIX filesystem')
class LinuxPinTests(unittest.TestCase):
    def setUp(self):
        from pinmon import linux
        self.subject = linux
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.pci = self.root/'sys/bus/pci/devices/0000:01:00.0'
        for name, value in dict(vendor='0x10de', device='0x2b85', subsystem_vendor='0x1043', subsystem_device='0x89e3', **{'class':'0x030000'}).items():
            self.write(self.pci/name, value)
    def tearDown(self): self.tmp.cleanup()
    def write(self, path, value):
        path.parent.mkdir(parents=True, exist_ok=True); path.write_text(value, encoding='utf-8')
    def hwmon(self, directory=None):
        directory = directory or self.pci/'i2c-8/8-002b/hwmon/hwmon3'
        self.write(directory/'name', 'astral12vhpwr')
        for i in range(1, 7):
            for stem, label, value in [(f'in{i-1}', 'Voltage', str(12000+i)), (f'curr{i}', 'Current', str(i*100))]:
                self.write(directory/(stem+'_label'), f'12VHPWR Pin{i} {label}')
                self.write(directory/(stem+'_input'), value)
        return directory
    def reader(self, **kwargs):
        return self.subject.LinuxAstralReader(root=self.root, gpu_id='0000:01:00.0', **kwargs)
    def test_hwmon_six_labels_are_pins_not_assumed_channel_indexes(self):
        h = self.hwmon(); (h/'curr1_input').rename(h/'curr9_input'); (h/'curr1_label').rename(h/'curr9_label')
        with self.reader() as reader: sample = reader.read()
        self.assertEqual([p['pin'] for p in sample['pins']], list(range(1,7)))
        self.assertEqual([p['currentA'] for p in sample['pins']], [.1,.2,.3,.4,.5,.6])
        self.assertEqual(sample['pins'][5]['voltageV'],12.006)
        self.assertEqual(sample['gpu']['pciBusId'],'0000:01:00.0')
        self.assertIn('hwmon',sample['source'])
    def test_wrong_board_is_rejected_before_transport(self):
        self.write(self.pci/'subsystem_device','0x0000')
        with self.assertRaisesRegex(AcquisitionError,'supported Astral'): self.reader()
    def test_missing_or_duplicate_hwmon_channel_never_falls_back_to_raw(self):
        h=self.hwmon(); (h/'curr6_input').unlink(); calls=[]
        with self.assertRaises(AcquisitionError): self.reader(transport_factory=lambda *a,**k:calls.append(a))
        self.assertEqual(calls,[])
        self.write(h/'curr6_input','600'); self.write(h/'curr7_label','12VHPWR Pin1 Current'); self.write(h/'curr7_input','100')
        with self.assertRaisesRegex(AcquisitionError,'Duplicate'): self.reader()
    def test_bad_hwmon_frame_is_all_unavailable_and_unplug_is_not_reused(self):
        h=self.hwmon(); reader=self.reader(); self.write(h/'curr3_input','nan')
        with self.assertRaises(AcquisitionError): reader.read()
        self.write(h/'curr3_input','300'); self.assertEqual(len(reader.read()['pins']),6)
        (self.pci/'vendor').unlink()
        with self.assertRaises(AcquisitionError): reader.read()
        reader.close()
    def test_incoherent_hwmon_cache_is_rejected(self):
        self.hwmon(); reader=self.reader()
        with patch.object(reader,'_hwmon_values',side_effect=[tuple([12000,100]*6),tuple([12000,200]*6),tuple([12000,300]*6)]):
            with self.assertRaisesRegex(AcquisitionError,'coherent'): reader.read()
    def test_adapter_must_be_port_one_under_selected_pci_gpu(self):
        self.write(self.pci/'i2c-8/name','NVIDIA i2c adapter 2 at 1:00.0')
        with self.assertRaisesRegex(AcquisitionError,'adapter 1'): self.reader()
        self.write(self.pci/'i2c-8/name','NVIDIA i2c adapter 1 at 1:00.0'); self.write(self.pci/'i2c-8/dev','89:8')
        calls=[]
        class Fake:
            def read(self):return RAW
            def close(self):calls.append('closed')
        def transport(path, **kwargs):calls.append((path,kwargs)); return Fake()
        reader=self.reader(transport_factory=transport); sample=reader.read(); reader.close()
        self.assertEqual(calls[0],(self.root/'dev/i2c-8',{'expected_rdev':(89,8)}))
        self.assertEqual([p['currentA'] for p in sample['pins']],[.6,.5,.4,.3,.2,.1]); self.assertEqual(calls[-1],'closed')
    def test_gpu_index_resolves_exactly_one_bdf_without_shell(self):
        calls=[]
        def run(args,**kwargs):calls.append((args,kwargs));return SimpleNamespace(returncode=0,stdout='00000000:01:00.0\n')
        self.hwmon(); reader=self.subject.LinuxAstralReader(root=self.root,gpu_id='GPU-abc',runner=run,smi='nvidia-smi')
        self.assertEqual(reader.read()['gpu']['pciBusId'],'0000:01:00.0')
        self.assertIn('--id=GPU-abc',calls[0][0]); self.assertEqual(calls[0][1]['timeout'],1)
        with self.assertRaises(AcquisitionError):self.subject.resolve_bdf('0',runner=lambda *a,**k:SimpleNamespace(returncode=0,stdout='0000:01:00.0\n0000:02:00.0'),smi='smi')
    def test_bound_sensor_without_supported_hwmon_is_not_forced(self):
        self.write(self.pci/'i2c-8/name','NVIDIA i2c adapter 1 at 1:00.0'); self.write(self.pci/'i2c-8/dev','89:8'); (self.pci/'i2c-8/8-002b/driver').mkdir(parents=True)
        with self.assertRaisesRegex(AcquisitionError,'bound'):self.reader()

    def test_symlinked_hwmon_value_outside_selected_device_is_rejected(self):
        h=self.hwmon();outside=self.root/'other-current';outside.write_text('300')
        (h/'curr3_input').unlink();(h/'curr3_input').symlink_to(outside)
        with self.assertRaisesRegex(AcquisitionError,'escapes'):self.reader()

    def test_unrelated_gpu_and_adapter_ten_are_never_used(self):
        other=self.root/'sys/bus/pci/devices/0000:02:00.0'
        self.hwmon(other/'i2c-5/5-002b/hwmon/hwmon8')
        self.write(self.pci/'i2c-8/name','NVIDIA i2c adapter 10 at 1:00.0')
        with self.assertRaisesRegex(AcquisitionError,'adapter 1'):self.reader()


class SmbusTests(unittest.TestCase):
    def subject(self):
        from pinmon import linux_i2c
        return linux_i2c
    def test_smbus_abi_layout_and_read_only_fixed_transaction(self):
        m=self.subject(); calls=[]
        def ioctl(fd,op,arg):
            calls.append(op)
            if op==m.I2C_FUNCS: ct.cast(arg,ct.POINTER(ct.c_ulong))[0]=m.I2C_FUNC_SMBUS_READ_I2C_BLOCK
            if op==m.I2C_SLAVE:self.assertEqual(arg,0x2b)
            if op==m.I2C_SMBUS:
                request=ct.cast(arg,ct.POINTER(m.SmbusIoctl)).contents
                self.assertEqual((request.read_write,request.command,request.size),(1,0x80,8))
                data=request.data.contents; self.assertEqual(data.block[0],24)
                for i,b in enumerate(RAW,1):data.block[i]=b
                data.block[0]=24
            return 0
        with patch.object(m.os,'open',return_value=42),patch.object(m.os,'fstat',return_value=SimpleNamespace(st_mode=0o020600,st_rdev=0)),patch.object(m.os,'close') as close:
            reader=m.SmbusBlockReader(Path('/dev/i2c-8'),ioctl=ioctl); self.assertEqual(reader.read(),RAW); reader.close(); reader.close(); close.assert_called_once_with(42)
        self.assertEqual(calls,[m.I2C_FUNCS,m.I2C_SLAVE,m.I2C_SMBUS]); self.assertEqual(m.SmbusIoctl.data.offset,8); self.assertEqual(ct.sizeof(m.SmbusIoctl),16)
    def test_short_read_busy_and_permission_fail_closed(self):
        m=self.subject()
        def ioctl(fd,op,arg):
            if op==m.I2C_FUNCS:ct.cast(arg,ct.POINTER(ct.c_ulong))[0]=m.I2C_FUNC_SMBUS_READ_I2C_BLOCK
            if op==m.I2C_SMBUS:ct.cast(arg,ct.POINTER(m.SmbusIoctl)).contents.data.contents.block[0]=23
            return 0
        with patch.object(m.os,'open',return_value=42),patch.object(m.os,'fstat',return_value=SimpleNamespace(st_mode=0o020600,st_rdev=0)),patch.object(m.os,'close'):
            reader=m.SmbusBlockReader(Path('/dev/i2c-8'),ioctl=ioctl)
            with self.assertRaisesRegex(AcquisitionError,'24'):reader.read()
        for error in (PermissionError(errno.EACCES,'denied'),OSError(errno.EBUSY,'bound')):
            with patch.object(m.os,'open',side_effect=error):
                with self.assertRaises(AcquisitionError):m.SmbusBlockReader(Path('/dev/i2c-8'))
    def test_no_adapter_functionality_means_no_slave_read(self):
        m=self.subject(); calls=[]
        with patch.object(m.os,'open',return_value=42),patch.object(m.os,'fstat',return_value=SimpleNamespace(st_mode=0o020600,st_rdev=0)),patch.object(m.os,'close') as close:
            with self.assertRaisesRegex(AcquisitionError,'SMBus'):m.SmbusBlockReader(Path('/dev/i2c-8'),ioctl=lambda fd,op,arg:calls.append(op) or 0)
            close.assert_called_once_with(42)
        self.assertEqual(calls,[m.I2C_FUNCS])

if __name__=='__main__': unittest.main()
