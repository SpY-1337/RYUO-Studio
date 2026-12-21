"""Managed, user-imported PC videos. Uploads are never playable before validation."""
import base64
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import threading
import time
from .backgrounds import _digest
from .media_budget import MediaBudget,publication

MAX_BYTES=536870912


class MediaLibrary:
    def __init__(self,root,quota=None):
        self.root=Path(root);self.lock=threading.RLock();self.job=None;self.process=None;self.worker=None;self.quota=quota if quota is not None else MediaBudget([self.root])
        if self.root.is_symlink() or self.root.exists() and getattr(self.root,'is_junction',lambda:False)():raise ValueError('Linked media library')
        self.root.mkdir(parents=True,exist_ok=True)
        self.leases={}
    def leased(self):
        with self.lock:
            self.leases={sha:at for sha,at in self.leases.items() if time.monotonic()-at<120};return set(self.leases)

    def list(self):
        clips=[]
        for path in sorted(self.root.glob('*.json'))[:128]:
            try:
                if path.is_symlink() or path.stat().st_size>8192:continue
                c=json.loads(path.read_text(encoding='utf-8'));sha=c['sha256'];movie=self.root/(sha+'.webm')
                if not re.fullmatch(r'[a-f0-9]{64}',sha) or path.name!=sha+'.json' or c['width']!=2240 or c['height']!=1080 or c['fps']!=30 or not 1<=c['durationSeconds']<=600 or type(c['bytes']) is not int or not 1<=c['bytes']<=MAX_BYTES or movie.is_symlink() or not movie.is_file() or movie.stat().st_size!=c['bytes']:continue
                clips.append({k:c[k] for k in ('name','sha256','bytes','width','height','fps','durationSeconds')})
            except (OSError,ValueError,TypeError,KeyError):continue
        return clips

    def status(self):
        with self.lock:return copy.deepcopy(self.job or dict(state='IDLE'))

    def _selected(self,data):
        if type(data) is not dict or self.job is None or data.get('id')!=self.job['id']:raise ValueError('Import has expired')
        return self.job

    def start(self,data):
        if type(data) is not dict or set(data)!={'name','bytes','start','duration','fit'}:raise ValueError('Invalid video import')
        name=data['name']
        if not isinstance(name,str) or not 1<=len(name)<=120 or any(ord(c)<32 or c in '/\\:' for c in name) or Path(name).suffix.lower() not in ('.mp4','.mov','.webm','.mkv'):raise ValueError('Choose a local MP4, MOV, WebM or MKV video')
        if type(data['bytes']) is not int or not 1<=data['bytes']<=MAX_BYTES:raise ValueError('Video must be at most512 MiB')
        for key,lo,hi in (('start',0,86400),('duration',1,600)):
            if key=='duration' and data[key] is None:continue
            if type(data[key]) not in (int,float) or not math.isfinite(data[key]) or not lo<=data[key]<=hi:raise ValueError('Choose a valid start and duration (1–600 seconds), or full video')
        if data['fit'] not in ('fit','crop'):raise ValueError('Choose fit or crop')
        return self._begin(data)

    def _begin(self,data):
        with self.lock:
            if self.worker is not None and self.worker.is_alive():raise ValueError('The previous import is still closing; retry in a moment')
            if self.job and self.job['state'] in ('UPLOADING','CONVERTING'):raise ValueError('Finish or cancel the current import first')
            used=self.quota() if self.quota else sum(p.stat().st_size for p in self.root.iterdir() if p.is_file() and p.suffix in ('.webm','.jpg'))
            if len(self.list())>=128 or used+data['bytes']>4294967296:raise ValueError('Media library is full (128 items /4 GiB)')
            identity=secrets.token_hex(16);(self.root/(identity+'.upload')).touch(exist_ok=False)
            self.job=dict(id=identity,state='UPLOADING',received=0,**data)
            return self.status()

    def chunk(self,data):
        if type(data) is not dict or set(data)!={'id','offset','data'} or not isinstance(data['data'],str) or len(data['data'])>350000:raise ValueError('Invalid video chunk')
        try:raw=base64.b64decode(data['data'],validate=True)
        except ValueError:raise ValueError('Invalid video chunk encoding') from None
        with self.lock:
            job=self._selected(data)
            if job['state']!='UPLOADING' or type(data['offset']) is not int or data['offset']!=job['received'] or not 0<len(raw)<=262144 or job['received']+len(raw)>job['bytes']:raise ValueError('Video chunk is out of order or exceeds the declared size')
            source=self.root/(job['id']+'.upload')
            if source.is_symlink():raise ValueError('Linked media input')
            with source.open('ab') as stream:stream.write(raw)
            job['received']+=len(raw);return self.status()

    def finish(self,data):
        with self.lock:
            job=self._selected(data)
            if job['state']!='UPLOADING' or job['received']!=job['bytes']:raise ValueError('Upload is not complete')
            job['state']='CONVERTING';self.worker=threading.Thread(target=self._convert,args=(copy.deepcopy(job),),daemon=True);self.worker.start();return self.status()

    def close(self):
        with self.lock:
            if self.job and self.job['state'] in ('UPLOADING','CONVERTING'):self.cancel({'id':self.job['id']})
            worker=self.worker
        if worker is not None:worker.join(timeout=3)

    def cancel(self,data):
        with self.lock:
            job=self._selected(data)
            if job['state'] not in ('UPLOADING','CONVERTING'):return self.status()
            previous=job['state'];job['state']='CANCELLED'
            if self.process is not None:
                try:self.process.terminate()
                except OSError:pass
            if previous=='UPLOADING':(self.root/(job['id']+'.upload')).unlink(missing_ok=True)
            return self.status()

    def _convert(self,job):
        source=self.root/(job['id']+'.upload');target=self.root/(job['id']+'.pending.webm');log=self.root/(job['id']+'.log')
        try:
            if source.is_symlink() or target.is_symlink() or log.is_symlink():raise ValueError('Linked media input')
            ffmpeg=shutil.which('ffmpeg');ffprobe=shutil.which('ffprobe')
            if not ffmpeg or not ffprobe:raise ValueError('FFmpeg and FFprobe are required for video import. Install FFmpeg, then restart Studio.')
            flags=dict(creationflags=subprocess.CREATE_NO_WINDOW) if os.name=='nt' else {}
            probe=json.loads(subprocess.check_output([ffprobe,'-v','error','-protocol_whitelist','file,pipe','-show_entries','stream=codec_type,width,height:format=duration,format_name','-of','json',str(source)],timeout=20,stderr=subprocess.DEVNULL,**flags))
            streams=probe.get('streams',[]);video=next((s for s in streams if s.get('codec_type')=='video'),None)
            duration=float(probe['format']['duration'])
            if not video or not math.isfinite(duration) or duration<=job['start'] or not 1<=video.get('width',0)<=8192 or not 1<=video.get('height',0)<=8192:raise ValueError('No supported video frames at the selected start time')
            remaining=duration-job['start']
            if job['duration'] is None and remaining>600:raise ValueError('Full videos may be at most10 minutes; select a shorter section')
            seconds=remaining if job['duration'] is None else min(job['duration'],remaining)
            if seconds<1:raise ValueError('Choose at least one second of video')
            scale='scale=2240:1080:force_original_aspect_ratio='+('increase,crop=2240:1080' if job['fit']=='crop' else 'decrease,pad=2240:1080:(ow-iw)/2:(oh-ih)/2:color=black')
            cmd=[ffmpeg,'-nostdin','-y','-hide_banner','-loglevel','error','-xerror','-err_detect','explode','-protocol_whitelist','file,pipe','-ss',str(job['start']),'-i',str(source),'-t',str(seconds),'-map','0:v:0','-an','-sn','-dn','-vf',scale+',fps=30,setsar=1','-c:v','libvpx-vp9','-deadline','realtime','-cpu-used','6','-row-mt','1','-threads','4','-crf','32','-b:v','0','-g','60','-pix_fmt','yuv420p',str(target)]
            with log.open('wb') as output:
                with self.lock:
                    if self.job['id']!=job['id'] or self.job['state']=='CANCELLED':return
                    process=subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=output,**flags);self.process=process
                try:code=process.wait(timeout=600)
                except subprocess.TimeoutExpired:process.kill();process.wait();raise ValueError('Video conversion exceeded ten minutes') from None
            if code!=0:raise ValueError('Video conversion failed; use a different video or shorter selection')
            if not 1<=target.stat().st_size<=MAX_BYTES:raise ValueError('Converted clip exceeds512 MiB')
            output_probe=json.loads(subprocess.check_output([ffprobe,'-v','error','-show_streams','-show_format','-of','json',str(target)],timeout=20,stderr=subprocess.DEVNULL,**flags))
            actual=float(output_probe['format']['duration']);out_streams=output_probe.get('streams',[])
            if len(out_streams)!=1 or out_streams[0].get('codec_name')!='vp9' or (out_streams[0].get('width'),out_streams[0].get('height'))!=(2240,1080) or not 1<=actual<=600 or abs(actual-seconds)>.15:raise ValueError('Video is incomplete or its decoded duration does not match the selection')
            with target.open('rb') as stream:sha=_digest(stream)
            clip=dict(name=job['name'],sha256=sha,bytes=target.stat().st_size,width=2240,height=1080,fps=30,durationSeconds=actual)
            with self.lock:
                if self.job['id']!=job['id'] or self.job['state']=='CANCELLED':return
                destination=self.root/(sha+'.webm');metadata=self.root/(sha+'.json')
                if destination.is_symlink() or metadata.is_symlink():raise ValueError('Linked media target')
                temporary=self.root/(job['id']+'.pending.json')
                if temporary.is_symlink():raise ValueError('Linked media metadata')
                temporary.write_text(json.dumps(clip,allow_nan=False),encoding='utf-8')
                with publication(self.quota,[(target,destination),(temporary,metadata)]):os.replace(target,destination);os.replace(temporary,metadata)
                self.job.update(state='READY',clip=clip)
        except Exception as error:
            with self.lock:
                if self.job and self.job['id']==job['id'] and self.job['state']!='CANCELLED':self.job.update(state='ERROR',error=str(error)[:240])
        finally:
            with self.lock:
                if self.job and self.job['id']==job['id']:self.process=None
            for path in (source,target,log,self.root/(job['id']+'.pending.json')):
                try:path.unlink(missing_ok=True)
                except OSError:pass

    def clip(self,sha,scene):
        c=next((c for c in self.list() if c['sha256']==sha),None)
        if c:
            with self.lock:self.leases[sha]=time.monotonic()
        return dict(c,scene=scene,url='/api/backgrounds/'+sha+'.webm') if c else None

    def open(self,path):
        match=re.fullmatch(r'/api/backgrounds/([a-f0-9]{64})\.webm',path)
        c=self.clip(match[1],'orbit') if match else None
        if c is None:raise ValueError('Unknown managed media')
        stream=(self.root/(c['sha256']+'.webm')).open('rb')
        if _digest(stream)!=c['sha256']:stream.close();raise ValueError('Media hash changed')
        stream.seek(0);return stream,c


class PersonalBackgrounds:
    """Overlay one selected user clip without changing the bundled catalog."""
    def __init__(self,bundled,managed):self.bundled=bundled;self.managed=managed;self.slots=bundled.slots
    def manifest(self,runtime=None):
        result=self.bundled.manifest(runtime);active=runtime.get('active') if isinstance(runtime,dict) and runtime.get('status') in ('ACTIVE','HOLDING','MANUAL') else None
        if isinstance(active,dict) and active.get('media'):
            clip=self.managed.clip(active['media'],active.get('scene','orbit'))
            if clip:result['clips']=[c for c in result['clips'] if c['scene']!=clip['scene']]+[clip]
        return result
    def open(self,path):
        try:return self.bundled.open(path)
        except (ValueError,OSError):return self.managed.open(path)
