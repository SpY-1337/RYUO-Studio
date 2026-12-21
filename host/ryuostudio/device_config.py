"""Local device selection; portable builds contain no owner's device identifier."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

def valid_serial(value):return isinstance(value,str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,127}',value) is not None

def tool_path(name,explicit=None):
    if explicit:return explicit
    installed=shutil.which(name)
    if installed:return installed
    local=Path.home()/'platform-tools'/(name+('.exe' if os.name=='nt' else ''))
    return str(local) if local.is_file() else name

class DeviceConfig:
    def __init__(self,path,runner=subprocess.run):self.path=Path(path);self.runner=runner
    def load(self):
        if not self.path.exists():return {}
        if self.path.is_symlink() or self.path.stat().st_size>8192:raise ValueError('Invalid device preferences file')
        value=json.loads(self.path.read_text(encoding='utf-8'))
        if type(value) is not dict or value.get('format')!='ryuo-device' or value.get('version')!=1:raise ValueError('Unsupported device preferences')
        return self.validate({k:value[k] for k in ('serial','adb','fastboot')})
    @staticmethod
    def validate(value):
        if type(value) is not dict or set(value)!={'serial','adb','fastboot'}:raise ValueError('Choose a cooler serial and platform tools')
        if value['serial'] is not None and not valid_serial(value['serial']):raise ValueError('Invalid cooler serial')
        for key in ('adb','fastboot'):
            path=value[key]
            if not isinstance(path,str) or not path or len(path)>4096 or any(ord(c)<32 for c in path) or path.startswith('-'):raise ValueError('Invalid platform-tools path')
        return value
    def save(self,value):
        value=self.validate(value)
        if self.path.is_symlink() or self.path.parent.is_symlink():raise ValueError('Linked device preferences are not supported')
        self.path.parent.mkdir(parents=True,exist_ok=True);temporary=self.path.with_suffix('.pending')
        with temporary.open('x',encoding='utf-8') as stream:
            json.dump(dict(format='ryuo-device',version=1,**value),stream,indent=2);stream.write('\n');stream.flush();os.fsync(stream.fileno())
        os.replace(temporary,self.path)
        return value
    def devices(self,adb=None):
        try:
            result=self.runner([tool_path('adb',adb),'devices','-l'],capture_output=True,text=True,timeout=4,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
            if result.returncode or len(result.stdout)>65536:return []
        except (OSError,subprocess.SubprocessError):return []
        found=[]
        for line in result.stdout.splitlines():
            fields=line.split()
            if len(fields)<2 or not valid_serial(fields[0]):continue
            metadata=dict(f.split(':',1) for f in fields[2:] if ':' in f)
            if metadata.get('model')=='cm16' and metadata.get('product')=='cm16':found.append(dict(serial=fields[0],state=fields[1],model='cm16'))
        return found
    def resolve(self,serial=None,adb=None):
        value=self.load();selected=serial or value.get('serial');adb=tool_path('adb',adb or value.get('adb'))
        if selected is not None and not valid_serial(selected):raise ValueError('Invalid cooler serial')
        if selected is None:
            candidates=[v for v in self.devices(adb) if v['state']=='device']
            if len(candidates)==1:selected=candidates[0]['serial']
        fastboot=value.get('fastboot')
        if not fastboot:
            sibling=Path(adb).with_name('fastboot.exe' if os.name=='nt' else 'fastboot')
            fastboot=str(sibling) if sibling.is_file() else tool_path('fastboot')
        return dict(serial=selected,adb=adb,fastboot=fastboot)
