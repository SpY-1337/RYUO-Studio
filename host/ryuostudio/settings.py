"""Versioned user settings, validated before atomic publication."""
import copy
import hashlib
import json
import math
import os
import re
from pathlib import Path
import tempfile
import threading
from .layout import default_layout, validate_layout

DEFAULTS = dict(scene='orbit', view='folded', accent='mint', contrast=76, motion=35,
                paused=False, side='storage', front=66, bend=8, angle=40, pitch=5, fold='right',
                guides=False, calibrationConfirmed=False, brightness=85,
                weather=dict(location=None,units='celsius',effects=True),
                widgets=dict(pins=True, gpu=True, cpu=True, board=True, side=True), layout=default_layout())
ENUMS = dict(scene={'orbit','rain','race','crimson','weather','valve-half-life','valve-half-life2','valve-counter-strike','valve-portal','valve-team-fortress','valve-left4dead','valve-day-of-defeat','valve-dota','valve-alien-swarm','valve-ricochet','valve-deathmatch'}, view={'folded','flat','front'},
             accent={'mint','blue','amber'}, side={'storage','weather','ambient'}, fold={'right','left'})
RANGES = dict(contrast=(35,95), motion=(0,100), front=(52,76), bend=(4,24), angle=(0,75), pitch=(0,45))
GEOMETRY = ('front','bend','angle','pitch','fold')

class RevisionConflict(ValueError):
    pass

def validate_location(location):
    fields={'name','region','country','latitude','longitude','timezone'}
    if not isinstance(location,dict) or set(location)!=fields:raise ValueError('Invalid weather location')
    for key in ('name','region','country','timezone'):
        value=location[key]
        if not isinstance(value,str) or len(value)>100 or any(ord(c)<32 for c in value):raise ValueError('Invalid location '+key)
    if not location['name'].strip() or not re.fullmatch(r'[A-Za-z_+\-]+(?:/[A-Za-z0-9_+\-]+){0,2}',location['timezone']):raise ValueError('Invalid location name or timezone')
    for key,low,high in (('latitude',-90,90),('longitude',-180,180)):
        value=location[key]
        if type(value) not in (int,float) or not math.isfinite(value) or not low<=value<=high:raise ValueError('Invalid location '+key)
    return copy.deepcopy(location)


def validate(settings):
    if not isinstance(settings, dict) or set(settings) != set(DEFAULTS):
        raise ValueError('Settings fields do not match version 1')
    for key, choices in ENUMS.items():
        if not isinstance(settings[key], str) or settings[key] not in choices:
            raise ValueError('Invalid '+key)
    for key, (low, high) in RANGES.items():
        value = settings[key]
        if type(value) not in (int,float) or not math.isfinite(value) or not low <= value <= high:
            raise ValueError('Out of range '+key)
    for key in ('paused','guides','calibrationConfirmed'):
        if type(settings[key]) is not bool:
            raise ValueError('Invalid '+key)
    if type(settings['brightness']) is not int or not 5<=settings['brightness']<=100:
        raise ValueError('Brightness must be a whole percent from 5 to 100')
    weather=settings['weather']
    if not isinstance(weather,dict) or set(weather)!={'location','units','effects'}:raise ValueError('Invalid weather settings')
    if not isinstance(weather['units'],str) or weather['units'] not in ('celsius','fahrenheit') or type(weather['effects']) is not bool:raise ValueError('Invalid weather units or effects')
    if weather['location'] is not None:validate_location(weather['location'])
    if settings['front']+settings['bend']>88:
        raise ValueError('Keep at least 12 percent for the side')
    widgets=settings['widgets']
    if not isinstance(widgets,dict) or set(widgets)!=set(DEFAULTS['widgets']) or any(type(v) is not bool for v in widgets.values()):
        raise ValueError('Invalid widget visibility')
    validate_layout(settings['layout'])
    return copy.deepcopy(settings)

def read_disk_settings(settings):
    # Only the exact earlier settings shape is a supported migration. API writes
    # remain strict, and reading a legacy file never replaces its original bytes.
    if isinstance(settings,dict) and 'layout' not in settings:
        previous=set(DEFAULTS)-{'layout'}
        if set(settings) in (previous,previous-{'weather'},previous-{'brightness','weather'},previous-{'pitch','brightness','weather'}):
            settings=dict(settings,layout=default_layout())
    if isinstance(settings,dict) and set(settings)==set(DEFAULTS)-{'weather'}:
        settings=validate(dict(settings,weather=copy.deepcopy(DEFAULTS['weather'])))
    elif isinstance(settings,dict) and set(settings)==set(DEFAULTS)-{'brightness','weather'}:
        settings=validate(dict(settings,brightness=85,weather=copy.deepcopy(DEFAULTS['weather'])))
    elif isinstance(settings,dict) and set(settings)==set(DEFAULTS)-{'pitch','brightness','weather'}:
        settings=validate(dict(settings,pitch=5,brightness=85,weather=copy.deepcopy(DEFAULTS['weather'])))
        if settings['bend']>12 or settings['angle']>55:
            raise ValueError('Out of range legacy geometry')
        settings['calibrationConfirmed']=False
    return validate(settings)

class SettingsStore:
    def __init__(self, path):
        self.path=Path(path); self._lock=threading.RLock(); self._revision=0
        self._settings=copy.deepcopy(DEFAULTS); self._error=None;self._corrupt_bytes=None;self._recovery=None;self._settings_unreadable=False
        try:
            if self.path.exists():
                if self.path.is_symlink() or self.path.stat().st_size>65536:
                    raise ValueError('Settings file is a link or too large')
                self._corrupt_bytes=self.path.read_bytes()
                record=json.loads(self._corrupt_bytes.decode('utf-8'))
                if not isinstance(record,dict) or record.get('format')!='ryuo-studio' or type(record.get('version')) is not int or record['version']!=1 or type(record.get('revision')) is not int or record['revision']<0:
                    raise ValueError('Unsupported settings record')
                self._settings=read_disk_settings(record['settings']); self._revision=record['revision']
                self._corrupt_bytes=None
        except (OSError,ValueError,KeyError,TypeError) as error:
            self._settings_unreadable=True
            self._error='Stored settings could not be read; original file retained. '+str(error)
        self.recovery_path=self.path.with_name('close-draft.json')
        try:
            if self.recovery_path.exists():
                if self.recovery_path.is_symlink() or self.recovery_path.stat().st_size>65536:raise ValueError('Invalid recovery file')
                draft=json.loads(self.recovery_path.read_text(encoding='utf-8'))
                if not isinstance(draft,dict) or draft.get('format')!='ryuo-studio-draft' or draft.get('version')!=1 or type(draft.get('pending')) is not bool:raise ValueError('Invalid recovery record')
                if draft['pending']:
                    if type(draft.get('revision')) is not int or draft['revision']<0:raise ValueError('Invalid recovery revision')
                    draft['settings']=read_disk_settings(draft['settings']);self._recovery=draft
        except (OSError,ValueError,KeyError,TypeError) as error:
            self._error=(self._error or '')+' Recovery file retained but unreadable: '+str(error)

    def _record(self):
        return dict(format='ryuo-studio',version=1,revision=self._revision,
                    settings=copy.deepcopy(self._settings),settingsError=self._error,recoveryDraft=copy.deepcopy(self._recovery))

    def snapshot(self):
        with self._lock: return self._record()

    def save(self, revision, settings):
        candidate=validate(settings)
        with self._lock:
            if type(revision) is not int or revision!=self._revision:
                raise RevisionConflict('Settings changed in another window; reload before saving')
            if any(candidate[k]!=self._settings[k] for k in GEOMETRY):
                candidate['calibrationConfirmed']=False
            record=dict(format='ryuo-studio',version=1,revision=revision+1,settings=candidate)
            self.path.parent.mkdir(parents=True,exist_ok=True)
            if self._settings_unreadable and self.path.exists():
                if self._corrupt_bytes is None:raise ValueError('Original settings could not be preserved; repair the file before saving')
                backup=self.path.with_name('settings.corrupt-'+hashlib.sha256(self._corrupt_bytes).hexdigest()[:16]+'.json')
                if backup.exists():
                    if backup.is_symlink() or backup.read_bytes()!=self._corrupt_bytes:raise ValueError('Existing recovery backup does not match')
                    with backup.open('rb') as stream:os.fsync(stream.fileno())
                else:
                    with backup.open('xb') as stream:stream.write(self._corrupt_bytes);stream.flush();os.fsync(stream.fileno())
            self._write_record(self.path,record)
            self._settings=candidate; self._revision=revision+1; self._error=None
            self._corrupt_bytes=None
            self._settings_unreadable=False
            return self._record()

    def _write_record(self,path,record):
        fd,temporary=tempfile.mkstemp(prefix='.settings-',suffix='.tmp',dir=path.parent)
        try:
            with os.fdopen(fd,'w',encoding='utf-8') as stream:
                json.dump(record,stream,allow_nan=False,indent=2);stream.write('\n');stream.flush();os.fsync(stream.fileno())
            os.replace(temporary,path)
        finally:
            if os.path.exists(temporary):os.unlink(temporary)

    def recover(self,action,revision):
        with self._lock:
            if type(revision) is not int or revision!=self._revision:raise RevisionConflict('Reload settings before recovering the draft')
            if action not in ('restore','replace','discard') or self._recovery is None:raise ValueError('No pending recovery for this action')
            if action=='restore' and self._recovery['revision']!=self._revision:
                raise RevisionConflict('Newer saved settings exist; explicitly confirm replacement or discard the recovered draft')
            if action in ('restore','replace'):self.save(revision,self._recovery['settings'])
            self._write_record(self.recovery_path,{**self._recovery,'pending':False})
            self._recovery=None
            return self._record()
