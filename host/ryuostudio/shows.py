"""Independent background shows; applied programs survive edits and failed renders."""
import copy,json,math,os,random,re,tempfile,threading
from pathlib import Path
from .settings import RevisionConflict

MAX_PROGRAM_SECONDS=3600
MAX_PROGRAM_BYTES=1073741824
def linked(path):return path.is_symlink() or getattr(path,'is_junction',lambda:False)()
def number(value,lo,hi):return type(value) in (int,float) and math.isfinite(value) and lo<=value<=hi
def identifier(value):return isinstance(value,str) and re.fullmatch(r'[a-z0-9][a-z0-9-]{0,59}',value) is not None
def digest_id(value):return isinstance(value,str) and re.fullmatch(r'[a-f0-9]{64}',value) is not None
def label(value):return isinstance(value,str) and 1<=len(value.strip())<=80 and not any(ord(c)<32 for c in value)

def validate_show(value):
    keys={'id','name','items','shuffle','repeat','transition','transitionSeconds','fit','panZoom','dim'}
    if type(value) is not dict or set(value)!=keys or not identifier(value['id']) or not label(value['name']):raise ValueError('Choose a valid show name and identifier')
    if any(type(value[k]) is not bool for k in ('shuffle','repeat','panZoom')):raise ValueError('Invalid playback options')
    if value['transition'] not in ('cut','dissolve','slide') or value['fit'] not in ('fit','crop') or not number(value['transitionSeconds'],0,2) or not number(value['dim'],0,75):raise ValueError('Invalid transition or background dimming')
    items=value['items']
    if type(items) is not list or not 1<=len(items)<=32:raise ValueError('Choose1–32 items per show')
    duration=0
    for item in items:
        if type(item) is not dict or set(item)!={'kind','source','duration'} or item['kind'] not in ('preset','video','photo'):raise ValueError('Invalid show item')
        if not (identifier(item['source']) if item['kind']=='preset' else digest_id(item['source'])):raise ValueError('Choose an imported picture, video or preset')
        if not number(item['duration'],2 if item['kind']=='photo' else 1,60 if item['kind']=='photo' else 600):raise ValueError('Invalid item duration')
        duration+=item['duration']
    if duration>MAX_PROGRAM_SECONDS:raise ValueError('A prepared show can be at most one hour')
    return copy.deepcopy(value)

def shuffle_order(values,seed=None,last=None):
    result=list(values);random.Random(seed).shuffle(result)
    if len(result)>1 and result[0]==last:result[0],result[1]=result[1],result[0]
    return result

def validate_program(value):
    if value is None:return None
    if type(value) is not dict or set(value)!={'showId','sha256','bytes','durationSeconds','repeat','name'} or not identifier(value['showId']) or not digest_id(value['sha256']) or not label(value['name']) or type(value['repeat']) is not bool or type(value['bytes']) is not int or not 1<=value['bytes']<=MAX_PROGRAM_BYTES or not number(value['durationSeconds'],1,MAX_PROGRAM_SECONDS):raise ValueError('Invalid prepared background show')
    return copy.deepcopy(value)

def validate_settings(value):
    if type(value) is not dict or set(value)!={'selected','shows'} or type(value['shows']) is not list or len(value['shows'])>64:raise ValueError('Choose at most64 background shows')
    rows=[validate_show(row) for row in value['shows']];ids=[row['id'] for row in rows]
    if len(set(ids))!=len(ids) or value['selected'] is not None and value['selected'] not in ids:raise ValueError('Invalid selected show or duplicate show identifier')
    return dict(selected=value['selected'],shows=rows)

class ShowStore:
    def __init__(self,path):
        self.path=Path(path);self.lock=threading.RLock();self.revision=0;self.settings=dict(selected=None,shows=[]);self.active=None;self.error=None;self._load()
    def _load(self):
        try:
            if linked(self.path) or linked(self.path.parent):raise ValueError('Linked background store')
            if not self.path.exists():return
            if self.path.stat().st_size>1048576:raise ValueError('Background store is too large')
            value=json.loads(self.path.read_text(encoding='utf-8'))
            if type(value) is not dict or set(value)!={'format','version','revision','settings','active'} or value['format']!='ryuo-background-shows' or value['version']!=1 or type(value['revision']) is not int or value['revision']<0:raise ValueError('Unsupported background store')
            settings=validate_settings(value['settings']);active=validate_program(value['active'])
            if (active['showId'] if active else None)!=settings['selected']:raise ValueError('Applied background does not match selected show')
            self.settings=settings;self.active=active;self.revision=value['revision'];self.error=None
        except (OSError,ValueError,TypeError,KeyError):self.error='Background shows could not be loaded; original file retained'
    def snapshot(self):
        with self.lock:return dict(format='ryuo-background-shows',version=1,revision=self.revision,settings=copy.deepcopy(self.settings),active=copy.deepcopy(self.active),error=self.error)
    def _publish(self,revision,settings,active):
        if self.error:raise ValueError(self.error)
        self._load()
        if self.error:raise ValueError(self.error)
        if type(revision) is not int or revision!=self.revision:raise RevisionConflict('Background shows changed; reload before saving')
        record=dict(format='ryuo-background-shows',version=1,revision=revision+1,settings=settings,active=active)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        if linked(self.path) or linked(self.path.parent):raise ValueError('Linked background store')
        fd,name=tempfile.mkstemp(prefix='.shows-',suffix='.tmp',dir=self.path.parent)
        try:
            with os.fdopen(fd,'w',encoding='utf-8',newline='\n') as stream:json.dump(record,stream,indent=2,allow_nan=False);stream.write('\n');stream.flush();os.fsync(stream.fileno())
            os.replace(name,self.path)
        finally:
            if os.path.exists(name):os.unlink(name)
        self.settings=settings;self.active=active;self.revision=revision+1
        return self.snapshot()
    def save(self,revision,settings):
        candidate=validate_settings(settings)
        with self.lock:
            active=copy.deepcopy(self.active)
            if candidate['selected'] is None:active=None
            elif active is None or active['showId']!=candidate['selected']:raise ValueError('Prepare and apply a show before selecting it')
            return self._publish(revision,candidate,active)
    def activate(self,revision,program):
        program=validate_program(program)
        if program is None:raise ValueError('Choose a prepared show')
        with self.lock:
            candidate=copy.deepcopy(self.settings);candidate['selected']=program['showId'];candidate=validate_settings(candidate)
            return self._publish(revision,candidate,program)
