"""Normalize personal pictures on the PC; only prepared movies reach the cooler."""
import copy,hashlib,json,os,re,shutil,subprocess,time
from pathlib import Path
from .media_library import MediaLibrary
from .backgrounds import _digest
from .shows import linked,digest_id
from .media_budget import publication

class PhotoLibrary(MediaLibrary):
    def start(self,data):
        if type(data) is not dict or set(data)!={'name','bytes'}:raise ValueError('Choose a JPEG, PNG or WebP picture')
        name=data['name']
        if not isinstance(name,str) or not 1<=len(name)<=120 or any(ord(c)<32 or c in '/\\:' for c in name) or Path(name).suffix.lower() not in ('.jpg','.jpeg','.png','.webp'):raise ValueError('Choose a local JPEG, PNG or WebP picture')
        if type(data['bytes']) is not int or not 1<=data['bytes']<=33554432:raise ValueError('Pictures may be at most32 MiB')
        return self._begin(data)
    def list(self):
        rows=[]
        for path in sorted(self.root.glob('*.json'))[:128]:
            try:
                if linked(path) or path.stat().st_size>8192:continue
                c=json.loads(path.read_text(encoding='utf-8'));sha=c['sha256'];image=self.root/(sha+'.jpg')
                if not digest_id(sha) or path.name!=sha+'.json' or linked(image) or not image.is_file() or type(c['bytes']) is not int or not 1<=c['bytes']<=33554432 or image.stat().st_size!=c['bytes'] or type(c['width']) is not int or type(c['height']) is not int or not 1<=c['width']<=2240 or not 1<=c['height']<=1080:continue
                rows.append({k:c[k] for k in ('name','sha256','bytes','width','height')})
            except (OSError,ValueError,TypeError,KeyError):continue
        return rows
    def resolve(self,sha):
        row=next((r for r in self.list() if r['sha256']==sha),None)
        if row is None:raise ValueError('Picture is missing; import it again')
        path=self.root/(sha+'.jpg')
        with path.open('rb') as file:
            if _digest(file)!=sha:raise ValueError('Picture has changed; import it again')
        with self.lock:self.leases[sha]=time.monotonic()
        return path
    def open(self,path):
        match=re.fullmatch(r'/api/photos/([a-f0-9]{64})(-thumb)?\.jpg',path)
        if match is None:raise ValueError('Unknown picture')
        if match[2]:
            sha=match[1]
            if not any(r['sha256']==sha for r in self.list()):raise ValueError('Unknown picture')
            c=json.loads((self.root/(sha+'.json')).read_text(encoding='utf-8'));target=self.root/(sha+'.thumb.jpg')
            if linked(target) or not target.is_file() or not digest_id(c.get('thumbnailSha256')) or target.stat().st_size>262144:raise ValueError('Picture thumbnail unavailable')
            stream=target.open('rb')
            if _digest(stream)!=c['thumbnailSha256']:stream.close();raise ValueError('Picture thumbnail changed')
            stream.seek(0);return stream,dict(bytes=target.stat().st_size,width=c['thumbnailWidth'],height=c['thumbnailHeight'])
        file=self.resolve(match[1]);row=next(r for r in self.list() if r['sha256']==match[1])
        return file.open('rb'),row
    def _convert(self,job):
        source=self.root/(job['id']+'.upload');target=self.root/(job['id']+'.pending.jpg');thumb=self.root/(job['id']+'.thumb.jpg')
        try:
            if linked(source) or linked(target):raise ValueError('Linked picture input')
            raw=source.read_bytes()
            if raw.startswith(b'\xff\xd8') and not raw.rstrip().endswith(b'\xff\xd9') or raw.startswith(b'\x89PNG\r\n\x1a\n') and not raw.endswith(b'\x00\x00\x00\x00IEND\xaeB`\x82') or raw.startswith(b'RIFF') and (len(raw)<12 or raw[8:12]!=b'WEBP' or int.from_bytes(raw[4:8],'little')+8!=len(raw)):raise ValueError('Picture is incomplete; choose the original complete file')
            del raw
            ffmpeg=shutil.which('ffmpeg');ffprobe=shutil.which('ffprobe')
            if not ffmpeg or not ffprobe:raise ValueError('FFmpeg and FFprobe are required for picture import. Install FFmpeg, then restart Studio.')
            flags=dict(creationflags=subprocess.CREATE_NO_WINDOW) if os.name=='nt' else {}
            probe=json.loads(subprocess.check_output([ffprobe,'-v','error','-protocol_whitelist','file,pipe','-show_entries','stream=codec_type,width,height:format=format_name','-of','json',str(source)],stderr=subprocess.DEVNULL,timeout=15,**flags))
            streams=probe.get('streams',[]);video=next((s for s in streams if s.get('codec_type')=='video'),None)
            if not video or probe.get('format',{}).get('format_name') not in ('image2','jpeg_pipe','png_pipe','webp_pipe') or not 1<=video.get('width',0)<=8192 or not 1<=video.get('height',0)<=8192:raise ValueError('Choose a supported picture of at most8192 pixels per side')
            cmd=[ffmpeg,'-nostdin','-y','-v','error','-xerror','-err_detect','explode','-protocol_whitelist','file,pipe','-i',str(source),'-frames:v','1','-an','-sn','-dn','-map_metadata','-1','-vf','scale=2240:1080:force_original_aspect_ratio=decrease,setsar=1','-c:v','mjpeg','-q:v','2','-threads','2',str(target)]
            with self.lock:
                if self.job['state']=='CANCELLED':return
                process=subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,**flags);self.process=process
            try:code=process.wait(timeout=40)
            except subprocess.TimeoutExpired:process.kill();process.wait();raise ValueError('Picture preparation timed out') from None
            if code or not target.is_file() or not 1<=target.stat().st_size<=33554432:raise ValueError('Picture could not be prepared; choose a different file')
            normalized=json.loads(subprocess.check_output([ffprobe,'-v','error','-show_entries','stream=width,height','-of','json',str(target)],timeout=10,**flags))['streams'][0]
            if linked(thumb):raise ValueError('Linked picture thumbnail')
            subprocess.run([ffmpeg,'-nostdin','-y','-v','error','-i',str(target),'-frames:v','1','-map_metadata','-1','-vf','scale=448:216:force_original_aspect_ratio=decrease','-c:v','mjpeg','-q:v','5','-threads','1',str(thumb)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=20,**flags)
            thumbinfo=json.loads(subprocess.check_output([ffprobe,'-v','error','-show_entries','stream=width,height','-of','json',str(thumb)],timeout=10,**flags))['streams'][0]
            if thumb.stat().st_size>262144:raise ValueError('Picture thumbnail is too large')
            with target.open('rb') as file:sha=_digest(file)
            row=dict(name=job['name'],sha256=sha,bytes=target.stat().st_size,width=normalized['width'],height=normalized['height'],thumbnailSha256=hashlib.sha256(thumb.read_bytes()).hexdigest(),thumbnailWidth=thumbinfo['width'],thumbnailHeight=thumbinfo['height'])
            with self.lock:
                if self.job['state']=='CANCELLED':return
                destination=self.root/(sha+'.jpg');metadata=self.root/(sha+'.json');temporary=self.root/(job['id']+'.pending.json')
                thumbtarget=self.root/(sha+'.thumb.jpg')
                if any(linked(p) for p in (destination,metadata,temporary,thumbtarget)):raise ValueError('Linked picture target')
                temporary.write_text(json.dumps(row),encoding='utf-8')
                with publication(self.quota,[(thumb,thumbtarget),(target,destination),(temporary,metadata)]):
                    os.replace(thumb,thumbtarget);os.replace(target,destination);os.replace(temporary,metadata)
                self.job.update(state='READY',clip=row)
        except Exception as error:
            with self.lock:
                if self.job and self.job['id']==job['id'] and self.job['state']!='CANCELLED':self.job.update(state='ERROR',error=str(error)[:240])
        finally:
            with self.lock:self.process=None
            for path in (source,target,thumb,self.root/(job['id']+'.pending.json')):
                try:path.unlink(missing_ok=True)
                except OSError:pass
