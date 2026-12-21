"""Exact process detection and appearance-only game profiles on Windows/Linux."""
import copy
import ctypes as ct
import json
import os
from pathlib import Path
import re
import tempfile
import threading
import time

from .layout import validate_layout
from .settings import ENUMS, RevisionConflict, validate
from .source_games import SHARED_ENGINES, source_game_folders

DEFAULT_GAMES = {'enabled':False, 'profiles':[]}


def validate_games(value):
    if type(value) is not dict or set(value)!={'enabled','profiles'} or type(value['enabled']) is not bool or type(value['profiles']) is not list or len(value['profiles'])>128:
        raise ValueError('Invalid game profile settings')
    ids=set()
    for p in value['profiles']:
        fields={'id','name','processes','enabled','scene','accent','layout'}
        if type(p) is not dict or not fields<=set(p) or set(p)-fields-{'sourceGames','media'}:
            raise ValueError('Invalid game profile fields')
        if 'media' in p and (not isinstance(p['media'],str) or re.fullmatch(r'[a-f0-9]{64}',p['media']) is None):raise ValueError('Choose an imported video from the media library')
        folders=p.get('sourceGames',[])
        if type(folders) is not list or len(folders)>8 or any(not isinstance(v,str) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,39}',v) for v in folders) or len(set(folders))!=len(folders):
            raise ValueError('Use up to eight different shared-engine game folders')
        if not isinstance(p['id'],str) or not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,59}',p['id']) or p['id'] in ids or p['id'] in ('auto','default'):
            raise ValueError('Invalid or duplicate game profile ID')
        ids.add(p['id'])
        if not isinstance(p['name'],str) or not 1<=len(p['name'].strip())<=60 or any(ord(c)<32 or ord(c)==127 for c in p['name']):
            raise ValueError('Enter a game name of 1–60 characters')
        if type(p['enabled']) is not bool or p['scene'] not in ENUMS['scene'] or p['accent'] not in ENUMS['accent']:
            raise ValueError('Invalid game appearance')
        if type(p['processes']) is not list or len(p['processes'])>4 or len(set(p['processes']))!=len(p['processes']):
            raise ValueError('Use up to four different process names')
        for name in p['processes']:
            if not isinstance(name,str) or not 1<=len(name)<=120 or name!=name.strip() or name in ('.','..') or any(ord(c)<32 or ord(c)==127 or c in '/\\:*?"<>|' for c in name):
                raise ValueError('Use exact process basenames, without paths or wildcards')
        if p['layout'] is not None:validate_layout(p['layout'])
    return copy.deepcopy(value)


class GameStore:
    def __init__(self,path):
        self.path=Path(path);self.lock=threading.RLock();self.revision=0;self.settings=copy.deepcopy(DEFAULT_GAMES);self.error=None
        try:
            if self.path.is_symlink():raise ValueError('Linked game profile file')
            if self.path.exists():
                if not self.path.is_file() or self.path.stat().st_size>262144:raise ValueError('Invalid game profile file')
                value=json.loads(self.path.read_text(encoding='utf-8'))
                if type(value) is not dict or set(value)!={'format','version','revision','settings'} or value['format']!='ryuo-game-profiles' or type(value['version']) is not int or value['version']!=1 or type(value['revision']) is not int or value['revision']<0:
                    raise ValueError('Unsupported game profile record')
                self.settings=validate_games(value['settings']);self.revision=value['revision']
        except (OSError,ValueError,TypeError,KeyError) as error:
            self.error='Game profiles could not be read; original file retained. '+str(error)
    def snapshot(self):
        with self.lock:
            return dict(format='ryuo-game-profiles',version=1,revision=self.revision,settings=copy.deepcopy(self.settings),error=self.error)
    def save(self,revision,settings):
        candidate=validate_games(settings)
        with self.lock:
            if self.error:raise ValueError(self.error)
            if type(revision) is not int or revision!=self.revision:raise RevisionConflict('Game profiles changed; reload before saving')
            if self.path.is_symlink():raise ValueError('Linked game profile file')
            record=dict(format='ryuo-game-profiles',version=1,revision=revision+1,settings=candidate)
            encoded=json.dumps(record,allow_nan=False,indent=2)+'\n'
            if len(encoded.encode('utf-8'))>262144:raise ValueError('Game profile store exceeds256 KiB; use fewer captured layouts')
            self.path.parent.mkdir(parents=True,exist_ok=True)
            fd,temporary=tempfile.mkstemp(prefix='.games-',suffix='.tmp',dir=self.path.parent)
            try:
                with os.fdopen(fd,'w',encoding='utf-8',newline='\n') as stream:
                    stream.write(encoded);stream.flush();os.fsync(stream.fileno())
                os.replace(temporary,self.path)
            finally:
                if os.path.exists(temporary):os.unlink(temporary)
            self.revision+=1;self.settings=candidate
            return self.snapshot()


def basename(value):return re.split(r'[/\\]',value)[-1]


def matches_process(configured,running,platform):
    return configured.casefold()==running.casefold() if platform=='windows' or configured.lower().endswith('.exe') else configured==running


def linux_process_names(proc=Path('/proc')):
    names=set();count=0
    for entry in Path(proc).iterdir():
        if not entry.name.isdigit():continue
        count+=1
        if count>16384:raise RuntimeError('Process list exceeds the bounded scan limit')
        try:
            if entry.stat().st_uid!=os.getuid():continue
            # argv0 is needed for Proton/Wine; no arguments or command matching.
            with (entry/'cmdline').open('rb') as stream:raw=stream.read(4096)
            if b'\0' in raw:
                name=basename(raw.split(b'\0',1)[0].decode('utf-8','replace'))
                if name and len(name)<=120:names.add(name)
            try:
                name=(entry/'exe').readlink().name.removesuffix(' (deleted)')
                if name and len(name)<=120:names.add(name)
            except OSError:pass
        except (OSError,ProcessLookupError):continue  # Exiting/inaccessible processes are normal.
    return sorted(names)


class _WindowsProcessEntry(ct.Structure):
    # ctypes retains POINTER(T) types. Recreating this structure per scan kept
    # every old structure/pointer type alive for the lifetime of the bridge.
    _fields_=[('dwSize',ct.c_uint32),('cntUsage',ct.c_uint32),('th32ProcessID',ct.c_uint32),
              ('th32DefaultHeapID',ct.c_size_t),('th32ModuleID',ct.c_uint32),('cntThreads',ct.c_uint32),
              ('th32ParentProcessID',ct.c_uint32),('pcPriClassBase',ct.c_int32),('dwFlags',ct.c_uint32),('szExeFile',ct.c_wchar*260)]


def windows_process_names():
    kernel=ct.WinDLL('kernel32',use_last_error=True)
    kernel.CreateToolhelp32Snapshot.argtypes=[ct.c_uint32,ct.c_uint32];kernel.CreateToolhelp32Snapshot.restype=ct.c_void_p
    for name in ('Process32FirstW','Process32NextW'):
        fn=getattr(kernel,name);fn.argtypes=[ct.c_void_p,ct.POINTER(_WindowsProcessEntry)];fn.restype=ct.c_int
    kernel.CloseHandle.argtypes=[ct.c_void_p];kernel.CloseHandle.restype=ct.c_int
    handle=kernel.CreateToolhelp32Snapshot(2,0)
    if handle in (None,ct.c_void_p(-1).value):raise OSError(ct.get_last_error(),'Cannot enumerate running processes')
    names=set()
    try:
        entry=_WindowsProcessEntry();entry.dwSize=ct.sizeof(entry);ok=kernel.Process32FirstW(handle,ct.byref(entry));count=0
        while ok:
            count+=1
            if count>16384:raise RuntimeError('Process list exceeds the bounded scan limit')
            if entry.szExeFile and len(entry.szExeFile)<=120:names.add(entry.szExeFile)
            ok=kernel.Process32NextW(handle,ct.byref(entry))
        if ct.get_last_error()!=18:raise OSError(ct.get_last_error(),'Process enumeration did not complete')
    finally:kernel.CloseHandle(handle)
    return sorted(names,key=str.casefold)


def process_names():return windows_process_names() if os.name=='nt' else linux_process_names()


def matching_signature(settings):
    return (settings['enabled'],tuple((p['id'],tuple(p['processes']),tuple(p.get('sourceGames',[]))) for p in settings['profiles'] if p['enabled'] and p['processes']))


class GameEngine:
    def __init__(self,store,clock=time.monotonic,platform=None,detector=process_names,source_resolver=source_game_folders):
        self.store=store;self.clock=clock;self.platform=platform or ('windows' if os.name=='nt' else 'linux');self.detector=detector
        self.lock=threading.RLock();self.mode='auto';self.active=None;self.candidate=None;self.candidate_since=None;self.missing_since=None
        self.scanned=None;self.error=None;self.config_revision=None;self.config_signature=None;self.matched=None
        self.source_resolver=source_resolver
        self.active_source=None;self.candidate_source=None
    def _clear(self):
        self.active=None;self.candidate=None;self.candidate_since=None;self.missing_since=None;self.matched=None
        self.active_source=None;self.candidate_source=None
    def set_mode(self,mode):
        record=self.store.snapshot()
        if record['error']:raise ValueError(record['error'])
        if mode not in ('auto','default') and not any(p['id']==mode and p['enabled'] for p in record['settings']['profiles']):raise ValueError('Choose an enabled saved game profile')
        with self.lock:self.mode=mode;self._clear()
        return self.snapshot()
    def step(self,names,error=None,source_games=None):
        record=self.store.snapshot();cfg=record['settings'];now=self.clock()
        def matches(profile,name):
            if not any(matches_process(alias,name,self.platform) for alias in profile['processes']):return False
            folders=profile.get('sourceGames',[])
            return not folders or name.casefold() not in SHARED_ENGINES or bool(set(folders).intersection((source_games or {}).get(name.casefold(),set())))
        with self.lock:
            signature=matching_signature(cfg)
            if signature!=self.config_signature or self.scanned is not None and now-self.scanned>3:
                self._clear()
            self.config_revision=record['revision'];self.config_signature=signature
            self.scanned=now;self.error=error
            if error or record['error'] or self.mode!='auto' or not cfg['enabled']:
                self._clear();return
            selected=next((p for p in cfg['profiles'] if p['enabled'] and any(matches(p,b) for b in (names or []))),None)
            if selected:
                self.missing_since=None
                matching=[b for b in names if matches(selected,b)]
                matched=matching[0] if matching else None
                folders=set()
                for name in matching:
                    if name.casefold() in SHARED_ENGINES:
                        folders.update(set(selected.get('sourceGames',[])).intersection((source_games or {}).get(name.casefold(),set())))
                source=next(iter(folders)) if len(folders)==1 else None
                if selected['id']==self.active and source==self.active_source:self.candidate=None;self.candidate_since=None;self.candidate_source=None
                else:
                    if self.candidate!=selected['id'] or self.candidate_source!=source:self.candidate=selected['id'];self.candidate_source=source;self.candidate_since=now
                    if now-self.candidate_since>=2:self.active=selected['id'];self.active_source=source;self.candidate=None;self.candidate_since=None;self.candidate_source=None
                self.matched=matched if self.active==selected['id'] else None
            else:
                self.candidate=None;self.candidate_since=None;self.candidate_source=None;self.matched=None
                if self.active is not None:
                    if self.missing_since is None:self.missing_since=now
                    if now-self.missing_since>=5:self._clear()
    def snapshot(self):
        record=self.store.snapshot();cfg=record['settings']
        with self.lock:
            age=None if self.scanned is None else max(0,round((self.clock()-self.scanned)*1000))
            status='WAITING';active=None
            available={p['id']:p for p in cfg['profiles'] if p['enabled']}
            if record['error']:status='UNAVAILABLE'
            elif self.mode=='default':status='DEFAULT'
            elif self.mode!='auto':
                active=available.get(self.mode);status='MANUAL' if active else 'DEFAULT'
            elif not cfg['enabled']:status='DISABLED'
            elif self.error:status='UNAVAILABLE'
            elif age is not None and age>5000:status='STALE'
            elif self.config_signature==matching_signature(cfg):
                active=available.get(self.active);status='HOLDING' if active and self.missing_since is not None else 'ACTIVE' if active else 'DETECTING' if self.candidate else 'DEFAULT'
            return dict(mode=self.mode,status=status,active=copy.deepcopy(active),candidate=self.candidate,
                        matchedProcess=self.matched if active else None,matchedSourceGame=self.active_source if active and self.mode=='auto' else None,scanAgeMs=age,error=record['error'] or self.error,
                        platform=self.platform,statistics='Counter-Strike 2 / Dota 2 Game State Integration')
    def effective(self,record):
        result=copy.deepcopy(record);runtime=self.snapshot();active=runtime['active']
        if active and not result.get('settingsError'):
            candidate=copy.deepcopy(result['settings']);candidate.update(scene=active['scene'],accent=active['accent'])
            if active['layout'] is not None:candidate['layout']=copy.deepcopy(active['layout'])
            result['settings']=validate(candidate)
        result['gameProfile']={k:runtime[k] for k in ('mode','status','scanAgeMs')}
        result['gameProfile']['name']=active['name'] if active else None
        return result
    def run(self,stop):
        while not stop.is_set():
            try:
                names=self.detector();record=self.store.snapshot();cfg=record['settings'];folders=None
                shared=[name for name in names if name.casefold() in SHARED_ENGINES]
                needs_folders=(not record['error'] and cfg['enabled'] and self.mode=='auto' and
                    any(p['enabled'] and p.get('sourceGames') and
                        any(matches_process(alias,name,self.platform) for alias in p['processes'] for name in shared)
                        for p in cfg['profiles']))
                if needs_folders:
                    try:folders=self.source_resolver(shared)
                    except Exception:folders={}  # Dedicated and legacy exact matches remain usable.
                self.step(names,source_games=folders)
            except Exception as error:self.step(None,error=f'Game detection unavailable: {error}')
            stop.wait(1)
