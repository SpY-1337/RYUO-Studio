"""Allowlisted loopback app surface; only validated user settings can be written."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
from contextlib import ExitStack
import secrets
from urllib.parse import urlsplit, parse_qs
from .settings import RevisionConflict
from .backgrounds import BackgroundLibrary,byte_range
from .background_routes import preview_media_state

ASSETS={'index.html','studio.css','window-layout.css','studio.js','renderer.js','widgets.js','live-model.js','display-model.js','weather-model.js','weather-effects.js','weather-ui.js','weather.css','editor-session.js','favicon.svg','app.mjs','layout-model.mjs','fold-renderer.mjs','legacy-painter.mjs','studio-client.mjs','settings-controls.mjs','companion-painter.mjs','game-profiles.mjs','game-profiles.css','valve-scenes.mjs','valve-scenes.json','video-backgrounds.mjs'}

ASSETS.add('widget-painter.mjs')
ASSETS.update({'pin-styles.mjs','pin-group-model.mjs','pin-group-painter.mjs','gauge-motion.mjs'})
ASSETS.add('sensor-catalog.mjs')
ASSETS.update({'background-library.mjs','background-library.css','show-model.mjs'})
ASSETS.add('game-statistics.mjs')
ASSETS.update({'firmware-controls.mjs','firmware.css','compatibility-report.mjs'})
ASSETS.update({'personal-profiles.mjs','personal-profiles.css','standalone.mjs'})

def create_server(sampler,settings,assets,port=0,read_only=False,display=None,weather=None,preview_only=False,games=None,device_link=None,backgrounds=None,statistics=None,startup=None,standalone=None,media=None,shows=None,photos=None,presets=None,firmware=None,device_config=None,device_options=None):
    token=None if read_only else secrets.token_urlsafe(32); assets=Path(assets).resolve()
    if backgrounds is None:backgrounds=BackgroundLibrary(assets/'backgrounds')
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup(); self.connection.settimeout(3)
        @property
        def origin(self): return 'http://127.0.0.1:'+str(self.server.server_port)
        def trusted(self): return self.headers.get('Host')=='127.0.0.1:'+str(self.server.server_port)
        def drain_request(self):
            try:
                length=int(self.headers.get('Content-Length','0'))
                if length>0:self.rfile.read(min(length,400001))
            except (ValueError,OSError,TimeoutError):pass
        def respond(self,status,payload,kind='application/json; charset=utf-8',attachment=False):
            if not isinstance(payload,bytes): payload=json.dumps(payload,allow_nan=False).encode('utf-8')
            self.send_response(status); self.send_header('Content-Type',kind); self.send_header('Content-Length',str(len(payload)))
            self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            if attachment: self.send_header('Content-Disposition','attachment; filename="ryuo-studio-settings.json"')
            self.end_headers()
            try: self.wfile.write(payload)
            except (OSError,TimeoutError): pass
        def do_GET(self):
            if not self.trusted(): return self.respond(403,{'error':'Untrusted Host'})
            if self.path=='/api/standalone/device' and standalone is not None:
                packet=standalone.device_snapshot()
                catalog=getattr(backgrounds,'lookup',backgrounds.manifest)(dict(status='MANUAL',active=dict(id='steam-620',scene='valve-portal')))
                mascot=next((c for c in catalog['clips'] if c['scene']=='valve-portal' and c.get('appId')==620 and c['bytes']<=8388608),None)
                if mascot:packet['mascot']={k:mascot[k] for k in ('url','sha256','bytes')}
                return self.respond(200,packet)
            if self.path=='/api/backgrounds':return self.respond(200,backgrounds.manifest(games.snapshot() if games is not None else None))
            if urlsplit(self.path).path=='/api/backgrounds/preview':
                if read_only:return self.respond(404,{'error':'Not found'})
                try:
                    query=parse_qs(urlsplit(self.path).query,strict_parsing=True,max_num_fields=3)
                    if not {'profile','scene'}<=set(query) or set(query)-{'profile','scene','media'} or any(len(v)!=1 for v in query.values()):raise ValueError('Choose one preview profile and scene')
                    runtime=preview_media_state(query['profile'][0],query['scene'][0])
                    if 'media' in query:
                        import re
                        sha=query['media'][0]
                        if re.fullmatch(r'[a-f0-9]{64}',sha) is None:raise ValueError('Invalid preview media')
                        runtime['active']['media']=sha
                    elif games is not None:
                        profile=next((p for p in games.store.snapshot()['settings']['profiles'] if p['id']==query['profile'][0]),None)
                        if profile and profile.get('media'):runtime['active']['media']=profile['media']
                    return self.respond(200,getattr(backgrounds,'lookup',backgrounds.manifest)(runtime))
                except ValueError as error:return self.respond(400,{'error':str(error)})
            if self.path.startswith('/api/backgrounds/'):return self.media()
            if read_only and self.path not in ('/api/snapshot','/api/export'):
                return self.respond(404,{'error':'Not found'})
            path=urlsplit(self.path).path
            if path=='/api/snapshot':
                payload=sampler.snapshot()
                if not read_only and display is not None:payload={**payload,'display':display.snapshot()}
                if not read_only and device_link is not None:payload={**payload,'deviceLink':device_link.snapshot()}
                if weather is not None:payload={**payload,'weather':weather.snapshot()}
                if games is not None:payload={**payload,'gameProfile':games.snapshot()}
                if statistics is not None:payload={**payload,'gameStatistics':statistics.snapshot()}
                return self.respond(200,payload)
            if path=='/api/export': return self.respond(200,games.effective(settings.snapshot()) if read_only and games is not None else settings.snapshot(),attachment=True)
            if read_only: return self.respond(404,{'error':'Not found'})
            if path in ('/api/firmware','/api/firmware/devices'):
                if not secrets.compare_digest(self.headers.get('X-Ryuo-Session',''),token):return self.respond(403,{'error':'Untrusted firmware request'})
                if path=='/api/firmware/devices':
                    return self.respond(200,{'devices':device_config.devices((device_options or {}).get('adb')) if device_config else [],'configuration':device_options or {}})
                return self.respond(200,firmware.snapshot() if firmware else dict(state='UNAVAILABLE',busy=False,enabled=False,message='Firmware installation is unavailable in this preview.'))
            if path=='/api/shows/preview':
                try:
                    query=parse_qs(urlsplit(self.path).query,strict_parsing=True,max_num_fields=2)
                    if set(query) not in ({'scene','program'},{'scene','preset'}) or any(len(v)!=1 for v in query.values()):raise ValueError('Choose one show or preset preview')
                    from .settings import ENUMS
                    scene=query['scene'][0]
                    if scene not in ENUMS['scene'] or not hasattr(backgrounds,'preview'):raise ValueError('Preview is unavailable')
                    return self.respond(200,backgrounds.preview(scene,program=query.get('program',[None])[0],preset=query.get('preset',[None])[0]))
                except (ValueError,OSError) as error:return self.respond(400,{'error':str(error)})
            if path.startswith('/api/preset-posters/'):
                try:
                    if presets is None:raise ValueError('Presets unavailable')
                    return self.respond(200,presets.poster(path),'image/jpeg')
                except (ValueError,OSError):return self.respond(404,{'error':'Poster unavailable'})
            if path.startswith('/api/photos/'):
                if not secrets.compare_digest(self.headers.get('X-Ryuo-Session',''),token):return self.respond(403,{'error':'Untrusted picture request'})
                try:
                    if photos is None:raise ValueError('Picture library unavailable')
                    stream,row=photos.open(path)
                    with stream:return self.respond(200,stream.read(33554433),'image/jpeg')
                except (ValueError,OSError):return self.respond(404,{'error':'Picture unavailable'})
            if path=='/api/shows':
                if not secrets.compare_digest(self.headers.get('X-Ryuo-Session',''),token):return self.respond(403,{'error':'Untrusted background request'})
                if shows is None:return self.respond(503,{'error':'Background Library is unavailable'})
                quota=media.quota if media else None
                archive=dict(supported=bool(getattr(quota,'archive_root',None)),latest=quota.latest_archive() if hasattr(quota,'latest_archive') else None)
                return self.respond(200,{**shows.store.snapshot(),'preparation':shows.status(),'videos':media.list() if media else [],'photos':photos.list() if photos else [],'photoImport':photos.status() if photos else {'state':'UNAVAILABLE'},'presets':presets.list() if presets else [],'archive':archive})
            if path=='/api/bootstrap': return self.respond(200,{**settings.snapshot(),'sessionToken':token,'previewOnly':preview_only})
            if path in ('/api/standalone','/api/media','/api/media/status'):
                if not secrets.compare_digest(self.headers.get('X-Ryuo-Session',''),token):return self.respond(403,{'error':'Untrusted preferences request'})
                if path=='/api/standalone':return self.respond(200,standalone.snapshot()) if standalone is not None else self.respond(503,{'error':'Standalone preferences unavailable'})
                if media is None:return self.respond(503,{'error':'Media library unavailable'})
                return self.respond(200,{'clips':media.list()} if path=='/api/media' else media.status())
            if path=='/api/startup':
                if not secrets.compare_digest(self.headers.get('X-Ryuo-Session',''),token):return self.respond(403,{'error':'Untrusted startup request'})
                return self.respond(200,startup.snapshot()) if startup is not None else self.respond(200,{'supported':False,'enabled':False,'status':'UNSUPPORTED','message':'Login startup is available in the native Windows app.'})
            if path=='/api/games':
                if games is None:return self.respond(503,{'error':'Game profiles are unavailable'})
                return self.respond(200,{**games.store.snapshot(),'runtime':games.snapshot()})
            if path=='/api/game-statistics':
                return self.respond(200,statistics.setup()) if statistics is not None else self.respond(503,{'error':'Game statistics are unavailable in this preview'})
            if path=='/api/games/processes':
                if not secrets.compare_digest(self.headers.get('X-Ryuo-Session',''),token):return self.respond(403,{'error':'Untrusted process request'})
                if games is None:return self.respond(503,{'error':'Game detection is unavailable'})
                try:return self.respond(200,{'processes':games.detector()[:512]})
                except (OSError,RuntimeError) as error:return self.respond(503,{'error':str(error)})
            if path=='/api/weather/locations':
                if not secrets.compare_digest(self.headers.get('X-Ryuo-Session',''),token):return self.respond(403,{'error':'Untrusted location request'})
                if weather is None:return self.respond(503,{'error':'Weather service unavailable'})
                try:
                    query=parse_qs(urlsplit(self.path).query,strict_parsing=True,max_num_fields=1)
                    if set(query)!={'q'} or len(query['q'])!=1:raise ValueError('Enter one location query')
                    return self.respond(200,{'locations':weather.search(query['q'][0])})
                except ValueError as error:return self.respond(400,{'error':str(error)})
            name='index.html' if path=='/' else path[1:]
            if name not in ASSETS: return self.respond(404,{'error':'Not found'})
            target=assets/name
            try:
                if target.is_symlink() or target.resolve().parent!=assets: raise OSError('Invalid asset')
                payload=target.read_bytes()
            except OSError: return self.respond(404,{'error':'Asset unavailable'})
            kind='text/javascript' if name.endswith(('.js','.mjs')) else mimetypes.guess_type(name)[0] or 'application/octet-stream'
            self.respond(200,payload,kind+'; charset=utf-8')
        def do_HEAD(self):
            if not self.trusted():return self.respond(403,{'error':'Untrusted Host'})
            if self.path.startswith('/api/backgrounds/'):return self.media(head=True)
            return self.respond(405,{'error':'HEAD is supported for media only'})
        def media(self,head=False):
            if not backgrounds.slots.acquire(blocking=False):return self.respond(503,{'error':'Background stream limit reached'})
            try:
                try:stream,clip=backgrounds.open(self.path)
                except (OSError,ValueError):return self.respond(404,{'error':'Background unavailable'})
                with stream:
                    size=clip['bytes']
                    try:start,end,partial=byte_range(self.headers.get('Range'),size)
                    except ValueError:
                        self.send_response(416);self.send_header('Content-Range',f'bytes */{size}');self.send_header('Content-Length','0');self.end_headers();return
                    self.send_response(206 if partial else 200);self.send_header('Content-Type','video/webm');self.send_header('Content-Length',str(end-start+1))
                    self.send_header('Accept-Ranges','bytes');self.send_header('ETag','"'+clip['sha256']+'"');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
                    if partial:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
                    self.end_headers()
                    if head:return
                    stream.seek(start);left=end-start+1
                    while left:
                        block=stream.read(min(65536,left))
                        if not block:break
                        self.wfile.write(block);left-=len(block)
            except (OSError,TimeoutError):pass
            finally:backgrounds.slots.release()
        def do_POST(self):
            if read_only:
                self.drain_request()
                return self.respond(405,{'error':'Read-only device endpoint'})
            if not self.trusted() or self.headers.get('Origin')!=self.origin or not secrets.compare_digest(self.headers.get('X-Ryuo-Session',''),token):
                self.drain_request()
                return self.respond(403,{'error':'Untrusted settings request'})
            if self.path not in ('/api/firmware','/api/device','/api/settings','/api/recovery','/api/weather/refresh','/api/games','/api/games/mode','/api/game-statistics','/api/startup','/api/standalone','/api/media/start','/api/media/chunk','/api/media/finish','/api/media/cancel','/api/media/archive-unused','/api/media/restore','/api/shows','/api/shows/prepare','/api/shows/apply','/api/shows/cancel','/api/photos/start','/api/photos/chunk','/api/photos/finish','/api/photos/cancel'):
                self.drain_request()
                return self.respond(405,{'error':'Only settings may be written'})
            try:
                length=int(self.headers.get('Content-Length','0'))
                limit=400000 if self.path in ('/api/media/chunk','/api/photos/chunk') else 1048576 if self.path=='/api/shows' else 262144 if self.path in ('/api/games','/api/media/archive-unused') else 65536
                if not 0<length<=limit:
                    # Drain only a bounded amount so a just-oversized request gets
                    # its HTTP error rather than a Windows reset on unread bytes.
                    self.drain_request()
                    return self.respond(413,{'error':'Settings body too large or empty'})
                if self.headers.get('Content-Type','').split(';')[0].strip()!='application/json' or self.headers.get('Transfer-Encoding'):
                    self.drain_request()
                    return self.respond(415,{'error':'JSON body required'})
                data=json.loads(self.rfile.read(length))
                if self.path=='/api/firmware':
                    if firmware is None:raise ValueError('Firmware installation is unavailable')
                    return self.respond(200,firmware.action(data))
                if self.path=='/api/device':
                    if preview_only or device_config is None:raise ValueError('Device selection is unavailable in this preview')
                    if firmware is not None and firmware.snapshot()['busy']:raise ValueError('Wait for the firmware operation to finish')
                    return self.respond(200,dict(configuration=device_config.save(data),restartRequired=True))
                if self.path in ('/api/media/archive-unused','/api/media/restore'):
                    if media is None or not hasattr(media.quota,'archive_unused'):raise ValueError('Media archive unavailable')
                    quota=media.quota
                    if self.path=='/api/media/restore':
                        if type(data) is not dict or set(data)!={'id'}:raise ValueError('Choose an archive to restore')
                        return self.respond(200,quota.restore(data['id']))
                    if type(data) is not dict or set(data)!={'protected'} or type(data['protected']) is not list or len(data['protected'])>2048:raise ValueError('Invalid media references')
                    from .shows import digest_id
                    if any(not digest_id(sha) for sha in data['protected']):raise ValueError('Invalid media references')
                    if shows is not None:shows.prune()
                    with ExitStack() as locks:
                        for store in ([games.store] if games else [])+([shows.store] if shows else [])+[media]+([photos] if photos else []):locks.enter_context(store.lock)
                        protected=set(data['protected'])|media.leased()|(photos.leased() if photos else set())
                        if shows:
                            protected.update(item['source'] for row in shows.store.snapshot()['settings']['shows'] for item in row['items'] if item['kind']!='preset')
                        if games:protected.update(row.get('media') for row in games.store.snapshot()['settings']['profiles'] if row.get('media'))
                        result=quota.archive_unused(protected)
                    return self.respond(200,result)
                if self.path.startswith('/api/photos/'):
                    if photos is None:raise ValueError('Picture library unavailable')
                    return self.respond(200,getattr(photos,self.path.rsplit('/',1)[-1])(data))
                if self.path=='/api/shows' or self.path.startswith('/api/shows/'):
                    if shows is None:raise ValueError('Background Library is unavailable')
                    if self.path=='/api/shows':
                        if type(data) is not dict or set(data)!={'revision','settings'}:raise ValueError('Invalid background show request')
                        result=shows.store.save(data['revision'],data['settings'])
                    elif self.path=='/api/shows/prepare':
                        if type(data) is not dict or set(data) not in ({'showId'},{'showId','seed'}):raise ValueError('Choose one show to prepare')
                        result=shows.prepare(data['showId'],data.get('seed'))
                    elif self.path=='/api/shows/apply':
                        if type(data) is not dict or set(data)!={'id','revision'}:raise ValueError('Choose a prepared show to apply')
                        result=shows.apply(data['id'],data['revision'])
                    else:
                        if type(data) is not dict or set(data)!={'id'}:raise ValueError('Choose one preparation to cancel')
                        result=shows.cancel(data['id'])
                    return self.respond(200,result)
                if self.path.startswith('/api/media/'):
                    if media is None:raise ValueError('Media library unavailable')
                    return self.respond(200,getattr(media,self.path.rsplit('/',1)[-1])(data))
                if self.path=='/api/standalone':
                    if standalone is None:raise ValueError('Standalone preferences unavailable')
                    if type(data) is not dict or set(data)!={'revision','settings'}:raise ValueError('Invalid standalone request')
                    return self.respond(200,standalone.save(data['revision'],data['settings']))
                if self.path=='/api/startup':
                    if startup is None:raise ValueError('Login startup is unavailable in this preview')
                    return self.respond(200,startup.action(data))
                if self.path=='/api/game-statistics':
                    if statistics is None:raise ValueError('Game statistics are unavailable in this preview')
                    return self.respond(200,statistics.action(data))
                if self.path in ('/api/games','/api/games/mode'):
                    if games is None:raise ValueError('Game profiles are unavailable')
                    if self.path=='/api/games/mode':
                        if type(data) is not dict or set(data)!={'mode'} or not isinstance(data['mode'],str):raise ValueError('Invalid game mode request')
                        return self.respond(200,games.set_mode(data['mode']))
                    if type(data) is not dict or set(data)!={'revision','settings'}:raise ValueError('Invalid game profile request')
                    record=games.store.save(data['revision'],data['settings'])
                    return self.respond(200,{**record,'runtime':games.snapshot()})
                if self.path=='/api/weather/refresh':
                    if data!={} or weather is None:raise ValueError('Weather refresh is unavailable')
                    weather.refresh();return self.respond(200,{'refreshing':True})
                expected={'revision','action'} if self.path=='/api/recovery' else {'revision','settings'}
                if not isinstance(data,dict) or set(data)!=expected: raise ValueError('Invalid request shape')
                record=settings.recover(data['action'],data['revision']) if self.path=='/api/recovery' else settings.save(data['revision'],data['settings'])
                self.respond(200,record)
            except RevisionConflict as error: self.respond(409,{'error':str(error)})
            except (ValueError,TypeError,KeyError) as error: self.respond(400,{'error':str(error)})
            except (OSError,TimeoutError) as error: self.respond(503,{'error':'Settings were not saved: '+str(error)})
        def do_DELETE(self): self.respond(405,{'error':'Method not allowed'})
        do_PUT=do_PATCH=do_DELETE
        def log_message(self,*_args): pass
    return ThreadingHTTPServer(('127.0.0.1',port),Handler)
