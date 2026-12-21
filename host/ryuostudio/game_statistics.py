"""Small local-player HUD from Valve's HTTP Game State Integration."""
import copy
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
import re
import secrets
import socket
import tempfile
import threading
import time

SUPPORTED={730:dict(name='Counter-Strike 2',folder='Counter-Strike Global Offensive',cfg='game/csgo/cfg',fields=('provider','map','round','player_id','player_state','player_match_stats','player_weapons')),
           570:dict(name='Dota 2',folder='dota 2 beta',cfg='game/dota/cfg/gamestate_integration',fields=('provider','map','player','hero'))}
MARKER='// RYUO Studio Game State Integration v1\n'

def bounded_number(value,low=0,high=100000):
    return value if type(value) in (float,int) and low<=value<=high and math.isfinite(value) else None

def obj(value):return value if type(value) is dict else {}
def label(value):return value[:40] if isinstance(value,str) and re.fullmatch(r'[A-Za-z0-9_ /.-]{1,80}',value) else ''
def reject_constant(_):raise ValueError('Nonfinite JSON number')

def atomic_json(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    if path.is_symlink():raise OSError('Private configuration is a symlink')
    fd,tmp=tempfile.mkstemp(prefix='.ryuo-',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as stream:
            json.dump(value,stream,allow_nan=False);stream.write('\n');stream.flush();os.fsync(stream.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def steam_games():
    roots=[]
    if os.name=='nt':
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam') as key:roots.append(Path(winreg.QueryValueEx(key,'SteamPath')[0]))
        except OSError:pass
    else:roots.extend([Path.home()/'.local/share/Steam',Path.home()/'.steam/steam',Path.home()/'.var/app/com.valvesoftware.Steam/.local/share/Steam'])
    libraries=list(roots)
    for root in roots:
        try:
            raw=(root/'steamapps/libraryfolders.vdf').read_bytes()
            if len(raw)>1048576:continue
            libraries.extend(Path(value.replace('\\\\','\\')) for value in re.findall(r'"path"\s*"([^"\r\n]{1,1024})"',raw.decode('utf-8')))
        except (OSError,UnicodeError):pass
    found={}
    for library in libraries:
        for app,info in SUPPORTED.items():
            try:
                manifest=(library/f'steamapps/appmanifest_{app}.acf').read_bytes()
                if len(manifest)>65536:continue
                text=manifest.decode('utf-8');appid=re.search(r'"appid"\s*"(\d+)"',text);install=re.search(r'"installdir"\s*"([^"\r\n]+)"',text)
                if not appid or int(appid[1])!=app or not install or install[1] in ('.','..') or '/' in install[1] or '\\' in install[1]:continue
                game=library/'steamapps/common'/install[1]
                if game.is_dir() and (game/info['cfg']).parent.is_dir():found[app]=game
            except (OSError,UnicodeError,ValueError):pass
    return found

def config_text(app,port,token):
    if app not in SUPPORTED or type(port) is not int or not 1024<=port<=65535 or not re.fullmatch(r'[A-Za-z0-9_-]{1,128}',token):raise ValueError('Invalid integration configuration')
    fields='\n'.join('        "'+field+'" "1"' for field in SUPPORTED[app]['fields'])
    return MARKER+f'"RYUO Studio"\n{{\n    "uri" "http://127.0.0.1:{port}/gsi"\n    "timeout" "2.0"\n    "buffer" "0.1"\n    "throttle" "0.5"\n    "heartbeat" "1.0"\n    "auth" {{ "token" "{token}" }}\n    "data"\n    {{\n{fields}\n    }}\n}}\n'

def install_config(root,app,port,token,backups):
    root=Path(root).resolve();target=root/SUPPORTED[app]['cfg']/'gamestate_integration_ryuo_studio.cfg'
    if not target.resolve().is_relative_to(root) or target.is_symlink():raise ValueError('Game configuration must remain inside its installation')
    content=config_text(app,port,token).encode('utf-8')
    if target.exists():
        with target.open('rb') as stream:old=stream.read(8193)
        if old==content:return target
        if len(old)>8192 or not old.startswith(MARKER.encode()):raise ValueError('An unrecognized integration file was preserved')
        backups=Path(backups);backups.mkdir(parents=True,exist_ok=True)
        (backups/f'{app}-{time.time_ns()}.cfg').write_bytes(old)
    target.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.ryuo-',dir=target.parent)
    try:
        with os.fdopen(fd,'wb') as stream:stream.write(content);stream.flush();os.fsync(stream.fileno())
        os.replace(tmp,target)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return target

class Receiver(ThreadingHTTPServer):
    daemon_threads=True
    allow_reuse_address=os.name!='nt'
    def __init__(self,*args,**kwargs):self.slots=threading.BoundedSemaphore(8);super().__init__(*args,**kwargs)
    def server_bind(self):
        if os.name=='nt':self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        super().server_bind()
    def process_request(self,request,address):
        if not self.slots.acquire(blocking=False):self.shutdown_request(request);return
        try:super().process_request(request,address)
        except BaseException:self.slots.release();raise
    def process_request_thread(self,request,address):
        try:super().process_request_thread(request,address)
        finally:self.slots.release()

class GameStatistics:
    def __init__(self,data_dir,games,clock=time.monotonic,wall=time.time,port=26770,token=None):
        self.path=Path(data_dir)/'game-statistics.json';self.games=games;self.clock=clock;self.wall=wall
        self.port=port;self.token=token or secrets.token_urlsafe(32);self.enabled=True;self.error=None
        self.frames={};self.lock=threading.Lock();self.server=None;self.worker=None;self.url=None
        try:
            if self.path.is_symlink() or self.path.stat().st_size>2048:raise ValueError('Invalid private integration settings')
            saved=json.loads(self.path.read_text(encoding='utf-8'))
            if saved.get('version')!=1 or type(saved.get('enabled')) is not bool or type(saved.get('port')) is not int or not 1024<=saved['port']<=65535 or not isinstance(saved.get('token'),str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,128}',saved['token']):raise ValueError('Invalid private integration settings')
            self.enabled=saved['enabled'];self.port=saved['port'];self.token=saved['token']
        except FileNotFoundError:pass
        except (OSError,ValueError,TypeError,AttributeError):self.error='Integration settings were invalid; setup is required'

    def save(self):atomic_json(self.path,dict(version=1,enabled=self.enabled,port=self.port,token=self.token))
    def start(self):
        source=self
        class Handler(BaseHTTPRequestHandler):
            def setup(self):super().setup();self.connection.settimeout(2)
            def respond(self,status):
                self.close_connection=True;self.send_response(status);self.send_header('Content-Length','0');self.end_headers()
            def do_POST(self):
                if self.path!='/gsi':return self.respond(404)
                if self.headers.get('Host')!=f'127.0.0.1:{source.port}' or self.headers.get('Origin') or self.headers.get('Transfer-Encoding'):return self.respond(403)
                try:
                    length=int(self.headers.get('Content-Length','0'))
                    if not 0<length<=65536:return self.respond(413)
                    if self.headers.get('Content-Type','').split(';')[0].strip()!='application/json':return self.respond(415)
                    raw=self.rfile.read(length)
                    if len(raw)!=length:return self.respond(400)
                    source.receive(json.loads(raw,parse_constant=reject_constant));self.respond(200)
                except PermissionError:self.respond(403)
                except (ValueError,TypeError,RecursionError):self.respond(400)
                except (OSError,TimeoutError):pass
            def do_GET(self):self.respond(405)
            def log_message(self,*args):pass
        try:
            self.server=Receiver(('127.0.0.1',self.port),Handler);self.port=self.server.server_port
            self.url=f'http://127.0.0.1:{self.port}/gsi';self.save();self.error=None
            self.worker=threading.Thread(target=self.server.serve_forever,kwargs={'poll_interval':.2},daemon=True);self.worker.start()
        except OSError:
            if self.server is not None:self.server.server_close();self.server=None
            self.error='Game integration receiver unavailable; existing listeners were preserved'
        return self

    def receive(self,data):
        if type(data) is not dict:raise ValueError('JSON object required')
        token=obj(data.get('auth')).get('token')
        if not isinstance(token,str) or not secrets.compare_digest(token,self.token):raise PermissionError('Invalid integration token')
        provider=obj(data.get('provider'));app=provider.get('appid');stamp=provider.get('timestamp')
        if type(app) is not int or app not in SUPPORTED or type(stamp) is not int or not 946684800<=stamp<=4102444800 or abs(self.wall()-stamp)>30:raise ValueError('Invalid provider or source time')
        rows=[];player=obj(data.get('player'));subtitle=''
        def row(title,value,unit='',high=100000):
            value=bounded_number(value,high=high)
            if value is not None:rows.append(dict(label=title,value=str(round(value)),unit=unit))
        if app==730:
            local=provider.get('steamid')
            if isinstance(local,str) and local and player.get('steamid')==local:
                state=obj(player.get('state'));stats=obj(player.get('match_stats'))
                row('HEALTH',state.get('health'),'HP',100);row('ARMOUR',state.get('armor'),'AP',100)
                kda=[bounded_number(stats.get(key),high=1000) for key in ('kills','deaths','assists')]
                if all(v is not None for v in kda):rows.append(dict(label='K / D / A',value=' / '.join(str(round(v)) for v in kda),unit=''))
                weapons=obj(player.get('weapons'))
                for weapon in list(weapons.values())[:16]:
                    if obj(weapon).get('state')=='active':row('AMMO',weapon.get('ammo_clip'),'CLIP',1000);break
            subtitle=label(obj(data.get('map')).get('name'))
        else:
            hero=obj(data.get('hero'));row('HEALTH',hero.get('health'),'HP');row('MANA',hero.get('mana'),'MP');row('LEVEL',hero.get('level'),'',100)
            kda=[bounded_number(player.get(key),high=1000) for key in ('kills','deaths','assists')]
            if all(v is not None for v in kda):rows.append(dict(label='K / D / A',value=' / '.join(str(round(v)) for v in kda),unit=''))
            row('GOLD',player.get('gold'),'',10000000);row('LAST HITS',player.get('last_hits'))
            name=hero.get('name')
            if isinstance(name,str) and re.fullmatch(r'npc_dota_hero_[a-z0-9_]{1,40}',name):subtitle=name[14:].replace('_',' ').title()
        now=self.clock();source_time=now-max(0,self.wall()-stamp)
        with self.lock:
            if not self.enabled:return
            previous=self.frames.get(app)
            if previous:
                if stamp<previous['stamp']:raise ValueError('Out-of-order game state')
                if stamp==previous['stamp']:source_time=min(source_time,previous['at'])
            self.frames[app]=dict(stamp=stamp,at=source_time,rows=rows[:6],subtitle=subtitle)

    def snapshot(self):
        runtime=self.games.snapshot();active=runtime.get('active');matched=runtime.get('matchedProcess')
        matched=matched.casefold() if isinstance(matched,str) and runtime.get('platform','windows')=='windows' else matched
        app={'cs2.exe':730,'cs2':730,'dota2.exe':570,'dota2':570}.get(matched) if active else None
        result=dict(schemaVersion=1,appId=app,game=SUPPORTED.get(app,{}).get('name',''),subtitle='',enabled=self.enabled,status='INACTIVE',sourceAgeMs=None,rows=[])
        with self.lock:
            if not self.enabled:result['status']='DISABLED'
            elif not active:pass
            elif app not in SUPPORTED:result['status']='UNSUPPORTED'
            elif self.error:result['status']='UNAVAILABLE'
            elif runtime.get('mode')!='auto' or runtime.get('status')!='ACTIVE':result['status']='WAITING'
            else:
                frame=self.frames.get(app)
                result['status']='WAITING'
                if frame:
                    age=max(0,round((self.clock()-frame['at'])*1000));result['sourceAgeMs']=age
                    result['status']='STALE' if age>3000 else 'LIVE' if frame['rows'] else 'WAITING'
                    if result['status']=='LIVE':result.update(rows=copy.deepcopy(frame['rows']),subtitle=frame['subtitle'])
        return result

    def set_enabled(self,enabled):
        if type(enabled) is not bool:raise ValueError('Choose enabled or disabled')
        with self.lock:
            previous=self.enabled;self.enabled=enabled
            try:self.save()
            except OSError:self.enabled=previous;raise
            self.frames.clear()

    def setup(self):
        installed=steam_games();providers=[]
        for app,info in SUPPORTED.items():
            ready=False;root=installed.get(app)
            if root:
                path=root/info['cfg']/'gamestate_integration_ryuo_studio.cfg'
                try:ready=not path.is_symlink() and path.stat().st_size<=8192 and path.read_text(encoding='utf-8')==config_text(app,self.port,self.token)
                except (OSError,UnicodeError):pass
            providers.append(dict(appId=app,name=info['name'],installed=root is not None,configured=ready,launchOption='-gamestateintegration' if app==570 else '',restartRequired=True))
        return dict(enabled=self.enabled,receiverReady=self.server is not None,error=self.error,providers=providers)

    def action(self,data):
        if type(data) is not dict:raise ValueError('Invalid statistics request')
        if set(data)=={'enabled'}:self.set_enabled(data['enabled'])
        elif set(data)=={'install'} and type(data['install']) is int and data['install'] in SUPPORTED:
            app=data['install'];root=steam_games().get(app)
            if root is None or self.server is None:raise ValueError('Start the receiver and install the game first')
            install_config(root,app,self.port,self.token,self.path.parent/'gsi-backups')
        else:raise ValueError('Invalid statistics action')
        return self.setup()

    def close(self):
        if self.server is not None:
            if self.worker is not None and self.worker.is_alive():self.server.shutdown();self.worker.join(timeout=3)
            self.server.server_close();self.server=None
