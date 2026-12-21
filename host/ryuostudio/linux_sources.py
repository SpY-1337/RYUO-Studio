"""Read-only Linux host and conventional GPU sensors; pins use a separate collector."""
import csv
import io
import math
from pathlib import Path
import re
import shutil
import subprocess


def numeric(value, low=0, high=1e15):
    try:
        result=float(value)
        return result if math.isfinite(result) and low<=result<=high else None
    except (ValueError,TypeError):return None


class LinuxSources:
    def __init__(self,root=Path('/'),runner=subprocess.run,smi=None,disk_usage=shutil.disk_usage,gpu_id='0',fans=None):
        self.root=Path(root);self.runner=runner;self.smi=shutil.which('nvidia-smi') if smi is None else smi
        self.disk_usage=disk_usage;self.previous_cpu=None
        if not isinstance(gpu_id,str) or not re.fullmatch(r'[A-Za-z0-9:._-]{1,100}',gpu_id):raise ValueError('Invalid NVIDIA device identifier')
        self.gpu_id=gpu_id
        from .linux_nvml import LinuxFans
        self.fans=LinuxFans() if fans is None else fans

    def text(self,relative,limit=4096):
        try:
            with (self.root/relative).open('r',encoding='utf-8',errors='replace') as stream:return stream.read(limit).strip()
        except OSError:return ''

    def read_system(self):
        from .sources import empty_system
        result=empty_system();result['source']='Linux hwmon/procfs';result['channels']=[]
        temperatures=[]
        for directory in sorted((self.root/'sys/class/hwmon').glob('hwmon*'))[:32]:
            chip=self.text(directory.relative_to(self.root)/'name',100) or directory.name
            for source in sorted(directory.glob('temp*_input'))[:32]:
                label=self.text(source.with_name(source.name.replace('_input','_label')).relative_to(self.root),100)
                raw=numeric(self.text(source.relative_to(self.root),64),-100000,150000)
                if raw is None:continue
                value=raw/1000;name=label or source.stem
                if len(result['channels'])<256:result['channels'].append(dict(chip=chip,channel=source.stem,label=name,unit='°C',value=value))
                temperatures.append((chip,label,value))
            for source in sorted(directory.glob('fan*_input'))[:16]:
                value=numeric(self.text(source.relative_to(self.root),64),0,50000)
                if value is None:continue
                label=self.text(source.with_name(source.name.replace('_input','_label')).relative_to(self.root),100) or source.stem
                name=' '.join((chip+' / '+label).split())[:80]
                if len(result['fans'])<64:result['fans'].append(dict(name=name,rpm=value))
        for chip,label,value in temperatures:
            if chip in ('coretemp','k10temp','zenpower') and re.search(r'package|^tdie$|^tctl$',label,re.I) and value>=0 and result['cpu']['packageTemperatureC'] is None:
                result['cpu']['packageTemperatureC']=value;result['cpu']['temperatureC']=value
            if re.fullmatch(r'SYSTIN|system|motherboard|board',label,re.I) and value>=0 and result['motherboard']['temperatureC'] is None:
                result['motherboard']['temperatureC']=value
        row=self.text('proc/stat',16384).splitlines()
        try:
            counters=[int(v) for v in row[0].split()[1:9]] if row and row[0].startswith('cpu ') else []
            if len(counters)>=4 and min(counters)>=0:
                current=(sum(counters),counters[3]+(counters[4] if len(counters)>4 else 0))
                if self.previous_cpu:
                    total,idle=current[0]-self.previous_cpu[0],current[1]-self.previous_cpu[1]
                    if total>0 and 0<=idle<=total:result['cpu']['loadPercent']=round((total-idle)/total*100,2)
                self.previous_cpu=current
        except (ValueError,IndexError):self.previous_cpu=None
        memory={}
        for line in self.text('proc/meminfo',16384).splitlines():
            parts=line.split()
            if len(parts)>=2 and parts[0] in ('MemTotal:','MemAvailable:'):memory[parts[0]]=numeric(parts[1])
        total,available=memory.get('MemTotal:'),memory.get('MemAvailable:')
        if total and available is not None and available<=total:result['memory']['loadPercent']=round((total-available)/total*100,2)
        usable=any(v is not None for key in ('cpu','motherboard','memory') for v in result[key].values()) or bool(result['fans'])
        result.update(status='LIVE' if usable else 'UNAVAILABLE',sourceAgeMs=0 if usable else None,error=None if usable else 'No labelled Linux system sensors are available')
        return result

    def read_storage(self):
        types={'ext2','ext3','ext4','btrfs','xfs','f2fs','vfat','exfat','ntfs','ntfs3','fuseblk','zfs'}
        seen=set();result=[]
        for line in self.text('proc/self/mountinfo',262144).splitlines():
            if ' - ' not in line:continue
            before,after=line.split(' - ',1);fields,extra=before.split(),after.split()
            if len(fields)<6 or len(extra)<2 or extra[0] not in types:continue
            identity=(fields[2],extra[1])
            if identity in seen:continue
            mount=re.sub(r'\\([0-7]{3})',lambda m:chr(int(m.group(1),8)),fields[4])
            if not mount.startswith('/') or len(mount)>128 or any(ord(c)<32 for c in mount):continue
            try:
                usage=self.disk_usage(mount)
                if not 0<=usage.free<=usage.total or not 0<=usage.used<=usage.total or usage.total<=0:continue
                result.append(dict(id=mount,path=mount,totalBytes=usage.total,usedBytes=usage.used,freeBytes=usage.free));seen.add(identity)
            except OSError:continue
            if len(result)>=32:break
        return result

    def read_gpu(self):
        empty=lambda message:dict(status='UNAVAILABLE',source='nvidia-smi',sourceAgeMs=None,gpu=None,error=message)
        if not self.smi:return empty('NVIDIA tooling is unavailable')
        try:
            command=[str(self.smi),'--id='+self.gpu_id,'--query-gpu=name,temperature.gpu,power.draw,utilization.gpu,fan.speed,pci.bus_id','--format=csv,noheader,nounits']
            r=self.runner(command,capture_output=True,text=True,timeout=1.2)
            if r.returncode or len(r.stdout)>16384:return empty('NVIDIA query unavailable')
            rows=list(csv.reader(io.StringIO(r.stdout),skipinitialspace=True))
            if len(rows)!=1 or len(rows[0])!=6:return empty('Unexpected NVIDIA response')
            name,temp,power,load,fan,bus=rows[0]
            from pinmon.linux import normalize_bdf
            pci=normalize_bdf(bus.strip());selected=normalize_bdf(self.gpu_id)
            if pci is None or selected is not None and selected!=pci:return empty('Selected NVIDIA GPU identity changed')
            gpu=dict(name=' '.join(name.split())[:120],temperatureC=numeric(temp,0,150),memoryTemperatureC=None,hotspotTemperatureC=None,powerW=numeric(power,0,3000),utilizationPercent=numeric(load,0,100),fanPercent=numeric(fan,0,100),fans=[dict(fan=i,rpm=None,percent=None) for i in (1,2)])
            gpu['pciBusId']=pci
            measured_fans=self.fans.read(bus.strip())
            if measured_fans:gpu['fans']=measured_fans;gpu['fanRpmSource']='NVML intended fan speed'
            if not any(gpu[key] is not None for key in ('temperatureC','powerW','utilizationPercent','fanPercent')):return empty('No conventional NVIDIA metrics are available')
            return dict(status='LIVE',source='nvidia-smi',sourceAgeMs=0,gpu=gpu,error=None)
        except (OSError,subprocess.SubprocessError,UnicodeError,csv.Error,ValueError):return empty('NVIDIA query unavailable')

    def close(self):
        if hasattr(self.fans,'close'):self.fans.close()
