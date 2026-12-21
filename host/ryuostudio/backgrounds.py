"""Immutable PC media library. Nothing here downloads or writes device media."""
import hashlib,json,math,os,re,threading,time
from pathlib import Path
from .background_routes import active_media_identity
from .settings import ENUMS

def _linked(path):return path.is_symlink() or getattr(path,'is_junction',lambda:False)()
def _stamp(st):return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns
def _settled(st):
    # Some Linux/filesystem clocks coalesce rapid writes into one timestamp.
    # Never use stat-only verification caching inside that recent-write window.
    return time.time_ns()-max(st.st_mtime_ns,st.st_ctime_ns)>2000000000
def _digest(stream):
    digest=hashlib.sha256()
    for block in iter(lambda:stream.read(1048576),b''):digest.update(block)
    return digest.hexdigest()
def byte_range(value,size):
    if value is None:return 0,size-1,False
    if len(value)>80:raise ValueError('Range too long')
    match=re.fullmatch(r'bytes=(\d*)-(\d*)',value)
    if not match or not any(match.groups()):raise ValueError('Single byte range required')
    a,b=match.groups()
    if not a:
        count=int(b)
        if count<=0:raise ValueError('Empty suffix')
        return max(0,size-count),size-1,True
    start=int(a);end=min(int(b),size-1) if b else size-1
    if not 0<=start<=end<size:raise ValueError('Unsatisfiable range')
    return start,end,True

class BackgroundLibrary:
    def __init__(self,root):
        self.root=Path(root).absolute();self.clips=[];self.records={};self.families={};self.apps={};self.slots=threading.BoundedSemaphore(4)
        try:
            if _linked(self.root) or _linked(self.root/'manifest.json'):raise ValueError('Linked library')
            with (self.root/'manifest.json').open('rb') as manifest:raw=manifest.read(65537)
            if len(raw)>65536:raise ValueError('Catalog too large')
            catalog=json.loads(raw)
            if not isinstance(catalog,dict) or catalog.get('format')!='ryuo-background-library' or catalog.get('version')!=1 or not isinstance(catalog.get('clips'),list) or len(catalog['clips'])>32:raise ValueError('Invalid catalog')
            scenes=set()
            for entry in catalog['clips']:
                if not isinstance(entry,dict):raise ValueError('Invalid clip')
                scene=entry.get('scene');digest=entry.get('sha256');size=entry.get('bytes')
                if not isinstance(scene,str) or not re.fullmatch(r'valve-[a-z0-9-]{1,40}',scene) or scene in scenes:raise ValueError('Invalid scene')
                if entry.get('file')!=scene+'.webm' or not isinstance(digest,str) or not re.fullmatch('[a-f0-9]{64}',digest):raise ValueError('Invalid media path/hash')
                if type(size) is not int or not 1<=size<=268435456:raise ValueError('Invalid media size')
                for key,lo,hi in [('width',2240,2240),('height',1080,1080),('fps',1,60),('durationSeconds',1,120)]:
                    v=entry.get(key)
                    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:raise ValueError('Invalid media dimensions/rate/duration')
                path=self.root/entry['file']
                if _linked(path) or path.resolve().parent!=self.root.resolve():raise ValueError('Linked media')
                with path.open('rb') as stream:
                    stamp=_stamp(os.fstat(stream.fileno()))
                    if stamp[2]!=size or _digest(stream)!=digest or _stamp(os.fstat(stream.fileno()))!=stamp:raise ValueError('Media integrity failed')
                public={k:entry[k] for k in ('scene','sha256','bytes','width','height','fps','durationSeconds')};public['url']='/api/backgrounds/'+digest+'.webm'
                family=scene
                if 'appId' in entry or 'familyScene' in entry:
                    app=entry.get('appId');family=entry.get('familyScene')
                    if type(app) is not int or not 1<=app<=2147483647 or app in self.apps or not isinstance(family,str) or family not in ENUMS['scene'] or not family.startswith('valve-'):raise ValueError('Invalid title variant metadata')
                    public['appId']=app;self.apps[app]=(family,public)
                self.families.setdefault(family,public)
                self.clips.append(public);self.records[public['url']]=(path,stamp,public);scenes.add(scene)
        except (OSError,ValueError,TypeError,KeyError,RecursionError):self.clips=[];self.records={};self.families={};self.apps={}
    def manifest(self,runtime=None):
        chosen=dict(self.families);identity=active_media_identity(runtime)
        if identity is not None:
            app,family=identity;variant=self.apps.get(app)
            if variant is not None and variant[0]==family:chosen[family]=variant[1]
        return dict(format='ryuo-background-library',version=1,storage='pc',clips=[{**clip,'scene':family} for family,clip in chosen.items()])
    def open(self,url):
        record=self.records.get(url)
        if record is None or _linked(self.root):raise FileNotFoundError('Unknown background')
        path,stamp,public=record
        if _linked(path) or path.resolve().parent!=self.root.resolve():raise FileNotFoundError('Linked background')
        fd=os.open(path,os.O_RDONLY|getattr(os,'O_BINARY',0)|getattr(os,'O_NOFOLLOW',0))
        stream=os.fdopen(fd,'rb')
        # Linux can retain identical inode/size/timestamps across rapid same-size
        # writes. Verify content too, without loading the movie into Python RAM.
        if _stamp(os.fstat(fd))!=stamp or _digest(stream)!=public['sha256'] or _stamp(os.fstat(fd))!=stamp:
            stream.close();raise FileNotFoundError('Background changed; restart Studio to reload the library')
        stream.seek(0)
        return stream,dict(public)

def package_files(root):
    """Exact validated library inputs for either desktop package builder."""
    root=Path(root)
    if not root.exists():return []
    library=BackgroundLibrary(root)
    if not library.clips:raise ValueError('Background library is present but invalid or empty')
    return [root/'manifest.json',*[root/(c['scene']+'.webm') for c in library.clips]]
