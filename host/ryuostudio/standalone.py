"""Independent standby preferences and app-local clock synchronization.

The host clock is the source, not a claim that an internet time service is enabled.
No online layout, hardware controls or private game-state setup is exported here.
"""
import copy
import json
import os
from pathlib import Path
import re
import tempfile
import threading
import time
from .settings import RevisionConflict

TIMEZONES=('Europe/London','UTC','Europe/Paris','Europe/Berlin','America/New_York',
           'America/Chicago','America/Denver','America/Los_Angeles','Asia/Tokyo',
           'Asia/Kolkata','Asia/Shanghai','Australia/Sydney','Pacific/Auckland')
DEFAULT_STANDALONE=dict(style='digital',brightness=30,clock24=True,timezone='Europe/London',
    mascot=True,showDate=True,showSeconds=False,graceSeconds=15,timeSource='computer',timeOffsetMs=0,
    night=dict(enabled=False,start='23:00',end='07:00'))


def validate_standalone(value):
    if type(value) is not dict or set(value) not in (set(DEFAULT_STANDALONE),set(DEFAULT_STANDALONE)-{'showSeconds'}):raise ValueError('Invalid standalone preferences')
    value=copy.deepcopy(value);value.setdefault('showSeconds',False)
    if value['style'] not in ('digital','analog','off') or value['timezone'] not in TIMEZONES:raise ValueError('Choose a supported clock style and time zone')
    for key in ('clock24','mascot','showDate','showSeconds'):
        if type(value[key]) is not bool:raise ValueError('Invalid '+key)
    for key,lo,hi in (('brightness',5,100),('graceSeconds',5,120),('timeOffsetMs',-315576000000,315576000000)):
        if type(value[key]) is not int or not lo<=value[key]<=hi:raise ValueError('Invalid '+key)
    if value['timeSource'] not in ('computer','manual') or value['timeSource']=='computer' and value['timeOffsetMs']!=0:raise ValueError('Invalid clock source')
    night=value['night']
    if type(night) is not dict or set(night)!={'enabled','start','end'} or type(night['enabled']) is not bool:raise ValueError('Invalid night schedule')
    for key in ('start','end'):
        if not isinstance(night[key],str) or re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]',night[key]) is None:raise ValueError('Use HH:MM for night times')
    if night['enabled'] and night['start']==night['end']:raise ValueError('Choose different night start and end times')
    return copy.deepcopy(value)


class StandaloneStore:
    def __init__(self,path,clock=time.time):
        self.path=Path(path);self.clock=clock;self.lock=threading.RLock();self.revision=0;self.settings=copy.deepcopy(DEFAULT_STANDALONE);self.error=None
        try:
            if self.path.is_symlink():raise ValueError('Linked standalone file')
            if self.path.exists():
                if not self.path.is_file() or self.path.stat().st_size>16384:raise ValueError('Invalid standalone file')
                record=json.loads(self.path.read_text(encoding='utf-8'))
                if type(record) is not dict or set(record)!={'format','version','revision','settings'} or record['format']!='ryuo-standalone' or type(record['version']) is not int or record['version']!=1 or type(record['revision']) is not int or record['revision']<0:raise ValueError('Unsupported standalone record')
                self.settings=validate_standalone(record['settings']);self.revision=record['revision']
        except (OSError,ValueError,TypeError,KeyError) as error:self.error='Standalone preferences could not be read; original retained. '+str(error)

    def snapshot(self):
        with self.lock:return dict(format='ryuo-standalone',version=1,revision=self.revision,settings=copy.deepcopy(self.settings),error=self.error)

    def device_snapshot(self):
        record=self.snapshot();record['hostUtcMs']=round(self.clock()*1000)
        record['utcMs']=record['hostUtcMs']+record['settings']['timeOffsetMs']
        return record

    def save(self,revision,settings):
        candidate=validate_standalone(settings)
        with self.lock:
            if self.error:raise ValueError(self.error)
            if type(revision) is not int or revision!=self.revision:raise RevisionConflict('Standalone preferences changed; reload before saving')
            if self.path.is_symlink():raise ValueError('Linked standalone file')
            record=dict(format='ryuo-standalone',version=1,revision=revision+1,settings=candidate)
            self.path.parent.mkdir(parents=True,exist_ok=True)
            fd,temporary=tempfile.mkstemp(prefix='.standalone-',suffix='.tmp',dir=self.path.parent)
            try:
                with os.fdopen(fd,'w',encoding='utf-8',newline='\n') as stream:
                    json.dump(record,stream,allow_nan=False,indent=2);stream.write('\n');stream.flush();os.fsync(stream.fileno())
                os.replace(temporary,self.path)
            finally:
                if os.path.exists(temporary):os.unlink(temporary)
            self.settings=candidate;self.revision+=1
            return self.snapshot()
