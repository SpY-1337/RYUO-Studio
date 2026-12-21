import json
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))


class LinuxSourceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def write(self,name,value):
        p=self.root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(value,encoding='utf-8')
    def backend(self,**kwargs):
        from ryuostudio.linux_sources import LinuxSources
        kwargs.setdefault('fans',SimpleNamespace(read=lambda bus:[]))
        return LinuxSources(root=self.root,**kwargs)
    def test_hwmon_labels_units_and_zero_fans_are_preserved(self):
        for name,value in {'sys/class/hwmon/hwmon0/name':'coretemp','sys/class/hwmon/hwmon0/temp1_label':'Package id 0','sys/class/hwmon/hwmon0/temp1_input':'61000','sys/class/hwmon/hwmon1/name':'nct6798','sys/class/hwmon/hwmon1/temp1_label':'SYSTIN','sys/class/hwmon/hwmon1/temp1_input':'28000','sys/class/hwmon/hwmon1/fan1_label':'Water Pump+ 1','sys/class/hwmon/hwmon1/fan1_input':'3150','sys/class/hwmon/hwmon1/fan2_input':'0'}.items():self.write(name,value)
        r=self.backend().read_system();self.assertEqual(r['status'],'LIVE');self.assertEqual(r['cpu']['packageTemperatureC'],61);self.assertEqual(r['motherboard']['temperatureC'],28);self.assertTrue(any('Water Pump+ 1' in f['name'] and f['rpm']==3150 for f in r['fans']));self.assertTrue(any(f['rpm']==0 for f in r['fans']))
    def test_unlabelled_board_temperatures_are_not_guessed(self):
        self.write('sys/class/hwmon/hwmon0/name','nct6798');self.write('sys/class/hwmon/hwmon0/temp1_input','42000')
        r=self.backend().read_system();self.assertIsNone(r['motherboard']['temperatureC']);self.assertEqual(r['channels'][0]['value'],42)
    def test_cpu_and_memory_use_real_counters_and_invalid_values_are_unavailable(self):
        b=self.backend();self.write('proc/stat','cpu 10 0 0 90 0 0 0 0\n');self.write('proc/meminfo','MemTotal: 1000 kB\nMemAvailable: 600 kB\n');a=b.read_system();self.assertIsNone(a['cpu']['loadPercent']);self.assertEqual(a['memory']['loadPercent'],40)
        self.write('proc/stat','cpu 30 0 0 170 0 0 0 0\n');self.assertEqual(b.read_system()['cpu']['loadPercent'],20)
        self.write('proc/meminfo','MemTotal: 1000 kB\nMemAvailable: 1500 kB\n');self.assertIsNone(b.read_system()['memory']['loadPercent'])
    def test_physical_mount_capacity_deduplicates_and_decodes_spaces(self):
        self.write('proc/self/mountinfo','31 25 259:1 / / rw - ext4 /dev/nvme0n1p2 rw\n32 25 259:1 / /mnt/duplicate rw - ext4 /dev/nvme0n1p2 rw\n33 25 0:32 / /proc rw - proc proc rw\n34 25 8:1 / /media/My\\040Disk rw - exfat /dev/sdb1 rw\n')
        r=self.backend(disk_usage=lambda p:SimpleNamespace(total=1000,used=400,free=600)).read_storage();self.assertEqual([d['id'] for d in r],['/','/media/My Disk']);self.assertEqual(r[0]['freeBytes'],600)
    def test_gpu_query_has_no_pin_estimates_or_invented_rpm(self):
        calls=[]
        def run(args,**kwargs):calls.append(args);return SimpleNamespace(returncode=0,stdout='NVIDIA GeForce RTX 5090, 55, 123.4, 25, 0, 00000000:01:00.0\n')
        r=self.backend(smi='/usr/bin/nvidia-smi',runner=run).read_gpu();self.assertEqual(r['status'],'LIVE');self.assertEqual(r['gpu']['temperatureC'],55);self.assertEqual(r['gpu']['powerW'],123.4);self.assertNotIn('pins',r);self.assertIsNone(r['gpu']['fans'][0]['rpm']);self.assertIsNone(r['gpu']['fans'][0]['percent']);self.assertIn('--id=0',calls[0])
    def test_missing_tools_and_bad_gpu_values_fail_without_fake_readings(self):
        r=self.backend(smi='',runner=lambda *a,**k:None).read_gpu();self.assertEqual(r['status'],'UNAVAILABLE')
        run=lambda *a,**k:SimpleNamespace(returncode=0,stdout='GPU, N/A, nan, 200, N/A, 00000000:01:00.0\n')
        r=self.backend(smi='nvidia-smi',runner=run).read_gpu();self.assertEqual(r['status'],'UNAVAILABLE')


if __name__=='__main__':unittest.main()
