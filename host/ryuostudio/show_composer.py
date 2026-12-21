"""Prepare immutable background programs on the PC, independently of telemetry."""
import copy,hashlib,json,os,secrets,shutil,subprocess,threading,time
from pathlib import Path
from .shows import linked,digest_id,validate_show,validate_program,shuffle_order,MAX_PROGRAM_BYTES,MAX_PROGRAM_SECONDS
from .backgrounds import _settled
from .media_budget import MediaBudget,publication

def definition(show):return hashlib.sha256(json.dumps(show,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def empty_catalog():return dict(format='ryuo-background-library',version=1,storage='pc',clips=[])

class ShowComposer:
    def __init__(self,root,store,resolver,clock=time.monotonic,quota=None):
        self.root=Path(root)
        if linked(self.root) or linked(self.root.parent):raise ValueError('Linked background program directory')
        self.root.mkdir(parents=True,exist_ok=True);self.store=store;self.resolver=resolver;self.clock=clock;self.quota=quota if quota is not None else MediaBudget([self.root])
        self.lock=threading.RLock();self.job=None;self.worker=None;self.process=None;self.closed=False
        self.active_sha=None;self.elapsed=0;self.last=clock();self.paused=False;self.verified={};self.playback_id=secrets.token_hex(16)
        self.successful_orders={};self.preview_leases={};self.ready_sha=None
    def status(self):
        with self.lock:return copy.deepcopy(self.job or dict(state='IDLE'))
    def prepare(self,show_id,seed=None):
        with self.lock:
            if self.closed:raise ValueError('Background preparation is closed')
            if self.worker is not None and self.worker.is_alive():raise ValueError('Finish or cancel the current preparation first')
            record=self.store.snapshot()
            if record['error']:raise ValueError(record['error'])
            show=next((s for s in record['settings']['shows'] if s['id']==show_id),None)
            if show is None:raise ValueError('Save the show before preparing it')
            if seed is not None and (type(seed) is not int or not 0<=seed<=2147483647):raise ValueError('Invalid shuffle seed')
            seed=secrets.randbelow(2147483647) if seed is None else seed
            previous=self.successful_orders.get(show_id,[None])[-1]
            order=shuffle_order(range(len(show['items'])),seed,previous) if show['shuffle'] else list(range(len(show['items'])))
            job=dict(id=secrets.token_hex(16),state='PREPARING',showId=show_id,show=copy.deepcopy(show),progress=0,label='Checking media',order=order,seed=seed,definition=definition(show))
            self.job=job;self.worker=threading.Thread(target=self._compose,args=(copy.deepcopy(show),copy.deepcopy(job)),daemon=True);self.worker.start()
            return self.status()
    def _run(self,command,log,timeout=1200):
        flags=dict(creationflags=subprocess.CREATE_NO_WINDOW) if os.name=='nt' else {}
        with log.open('ab') as errors:
            with self.lock:
                if self.job['state']=='CANCELLED':raise ValueError('Preparation cancelled')
                process=subprocess.Popen(command,stdout=subprocess.DEVNULL,stderr=errors,**flags);self.process=process
            try:
                try:code=process.wait(timeout=timeout)
                except subprocess.TimeoutExpired:process.kill();process.wait();raise ValueError('Show preparation timed out; try fewer or shorter items') from None
                if code:raise ValueError('Show preparation failed; check the media and FFmpeg installation')
            finally:
                with self.lock:self.process=None
    def _compose(self,show,job):
        identity=job['id'];temporary=self.root/(identity+'.partial.webm');log=self.root/(identity+'.prepare.log');segments=[]
        try:
            resolved=[];missing=[]
            for index,item in enumerate(show['items']):
                try:
                    source=Path(self.resolver(item['kind'],item['source']))
                    if linked(source) or not source.is_file():raise ValueError('Unavailable show input')
                    resolved.append(source)
                except (ValueError,OSError):
                    resolved.append(None);missing.append(dict(index=index,kind=item['kind'],source=item['source']))
            if missing:
                with self.lock:self.job['missingMedia']=missing
                raise ValueError('Show media is missing or unreadable. Use Repair beside the affected queue items, then prepare again.')
            ffmpeg=shutil.which('ffmpeg');ffprobe=shutil.which('ffprobe')
            if not ffmpeg or not ffprobe:raise ValueError('FFmpeg and FFprobe are required to prepare shows. Install FFmpeg, then restart Studio.')
            self.prune()
            if self.quota and self.quota()>=4294967296:raise ValueError('Managed media is full (4 GiB); remove unused shows before preparing another')
            ordered=[show['items'][i] for i in job['order']]
            encoder=['-an','-sn','-dn','-map_metadata','-1','-c:v','libvpx-vp9','-deadline','realtime','-cpu-used','6','-row-mt','1','-threads','4','-crf','29','-b:v','0','-g','60','-pix_fmt','yuv420p','-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709']
            for index,item in enumerate(ordered):
                source=resolved[job['order'][index]]
                if linked(source) or not source.is_file():raise ValueError('A show item is missing; import it again')
                segment=self.root/(identity+f'.part-{index}.webm');segments.append(segment)
                command=[ffmpeg,'-nostdin','-y','-hide_banner','-loglevel','error','-xerror','-protocol_whitelist','file,pipe','-threads','1']
                command+=['-loop','1','-framerate','30'] if item['kind']=='photo' else ['-stream_loop','-1']
                command+=['-i',str(source),'-t',str(item['duration']),'-map','0:v:0']
                scale='scale=2240:1080:out_range=tv:out_color_matrix=bt709:force_original_aspect_ratio='+('increase,crop=2240:1080' if show['fit']=='crop' else 'decrease,pad=2240:1080:(ow-iw)/2:(oh-ih)/2:color=black')
                filters=scale+',fps=30,setsar=1'
                if item['kind']=='photo' and show['panZoom']:filters+=",zoompan=z='min(max(zoom,pzoom)+0.00025,1.06)':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s=2240x1080:fps=30"
                gain=1-show['dim']/100;filters+=f',colorchannelmixer=rr={gain}:gg={gain}:bb={gain},setparams=range=limited:colorspace=bt709:color_primaries=bt709:color_trc=bt709'
                self._run(command+['-vf',filters]+encoder+[str(segment)],log)
                with self.lock:self.job.update(progress=round((index+1)/len(ordered)*65),label=f'Prepared item{index+1} of{len(ordered)}')
            duration=sum(i['duration'] for i in ordered)
            if show['transition']=='cut' or show['transitionSeconds']==0 or len(ordered)==1:
                concat=self.root/(identity+'.concat.txt')
                concat.write_text(''.join("file '"+s.name+"'\n" for s in segments),encoding='utf-8')
                try:self._run([ffmpeg,'-nostdin','-y','-v','error','-f','concat','-safe','1','-i',str(concat),'-c','copy',str(temporary)],log)
                finally:concat.unlink(missing_ok=True)
            else:
                inputs=list(segments);durations=[i['duration'] for i in ordered]
                # Append the first item and trim the leading overlap: the loop seam
                # now contains the same transition as every interior boundary.
                if show['repeat']:inputs.append(segments[0]);durations.append(durations[0])
                command=[ffmpeg,'-nostdin','-y','-hide_banner','-loglevel','error','-filter_complex_threads','2']
                for path in inputs:command+=['-threads','1','-i',str(path)]
                graph=[f'[{i}:v]settb=AVTB,setpts=PTS-STARTPTS,format=yuv420p[v{i}]' for i in range(len(inputs))]
                current='v0';offset=durations[0];fades=[]
                for i in range(1,len(inputs)):
                    fade=min(show['transitionSeconds'],durations[i-1]/2,durations[i]/2);fades.append(fade);offset-=fade
                    name=f'x{i}';effect='fade' if show['transition']=='dissolve' else 'smoothleft'
                    graph.append(f'[{current}][v{i}]xfade=transition={effect}:duration={fade}:offset={offset}[{name}]');current=name;offset+=durations[i]
                if show['repeat']:
                    lead=fades[-1];duration=sum(i['duration'] for i in ordered)-sum(fades)
                    graph.append(f'[{current}]trim=start={lead}:duration={duration},setpts=PTS-STARTPTS[out]');current='out'
                else:duration-=sum(fades)
                self._run(command+['-filter_complex',';'.join(graph),'-map',f'[{current}]']+encoder+[str(temporary)],log)
            flags=dict(creationflags=subprocess.CREATE_NO_WINDOW) if os.name=='nt' else {}
            probe=json.loads(subprocess.check_output([ffprobe,'-v','error','-show_streams','-show_format','-of','json',str(temporary)],timeout=20,**flags))
            streams=probe.get('streams',[]);actual=float(probe['format']['duration'])
            if len(streams)!=1 or streams[0].get('codec_name')!='vp9' or (streams[0].get('width'),streams[0].get('height'))!=(2240,1080) or not 1<=actual<=MAX_PROGRAM_SECONDS or not 1<=temporary.stat().st_size<=MAX_PROGRAM_BYTES:raise ValueError('Prepared output does not meet display limits')
            with temporary.open('rb') as stream:sha=hashlib.file_digest(stream,'sha256').hexdigest() if hasattr(hashlib,'file_digest') else self._hash(stream)
            program=dict(showId=show['id'],sha256=sha,bytes=temporary.stat().st_size,durationSeconds=actual,repeat=show['repeat'],name=show['name'])
            destination=self.root/(sha+'.webm');metadata=self.root/(sha+'.json')
            if linked(destination) or linked(metadata):raise ValueError('Linked program target')
            with self.lock:
                if self.job['state']=='CANCELLED':return
                meta=self.root/(identity+'.partial.json');meta.write_text(json.dumps(program),encoding='utf-8')
                with publication(self.quota,[(temporary,destination),(meta,metadata)]):os.replace(temporary,destination);os.replace(meta,metadata)
                self.successful_orders[show['id']]=list(job['order']);self.ready_sha=sha
                self.job.update(state='READY',progress=100,label='Ready to preview or apply',program=program)
            self.prune()
        except Exception as error:
            with self.lock:
                if self.job and self.job['id']==identity and self.job['state']!='CANCELLED':self.job.update(state='ERROR',error=str(error)[:240],label='Previous show retained')
        finally:
            for path in segments+[temporary,self.root/(identity+'.partial.json')]:
                try:path.unlink(missing_ok=True)
                except OSError:pass
            if log.exists() and self.job.get('state')=='READY':log.unlink(missing_ok=True)
    @staticmethod
    def _hash(stream):
        h=hashlib.sha256()
        for block in iter(lambda:stream.read(1048576),b''):h.update(block)
        return h.hexdigest()
    def _program(self,sha):
        if not digest_id(sha):raise ValueError('Unknown prepared show')
        path=self.root/(sha+'.webm');metadata=self.root/(sha+'.json')
        if linked(path) or linked(metadata) or not path.is_file() or metadata.stat().st_size>8192:raise ValueError('Prepared show is unavailable')
        program=validate_program(json.loads(metadata.read_text(encoding='utf-8')))
        if program['sha256']!=sha or path.stat().st_size!=program['bytes']:raise ValueError('Prepared show changed')
        return path,program
    def open(self,path):
        import re
        match=re.fullmatch(r'/api/backgrounds/([a-f0-9]{64})\.webm',path)
        if match is None:raise ValueError('Unknown prepared show')
        file,program=self._program(match[1]);stream=file.open('rb')
        def stamp():
            st=os.fstat(stream.fileno());return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns
        before=stamp()
        with self.lock:verified=self.verified.get(program['sha256'])
        if verified!=before or not _settled(os.fstat(stream.fileno())):
            if self._hash(stream)!=program['sha256'] or stamp()!=before:stream.close();raise ValueError('Prepared show changed')
            with self.lock:
                if len(self.verified)>128:self.verified.clear()
                self.verified[program['sha256']]=before
        stream.seek(0);return stream,program
    def apply(self,job_id,revision):
        with self.lock:
            job=self.status()
            if job.get('id')!=job_id or job.get('state')!='READY':raise ValueError('Prepare the show before applying it')
            current=next((s for s in self.store.snapshot()['settings']['shows'] if s['id']==job['showId']),None)
            if current is None or definition(current)!=job['definition']:raise ValueError('The show changed; prepare it again before applying')
            stream,_=self.open('/api/backgrounds/'+job['program']['sha256']+'.webm')
            with stream:result=self.store.activate(revision,job['program'])
            self.active_sha=job['program']['sha256'];self.elapsed=0;self.last=self.clock();self.paused=False;self.playback_id=secrets.token_hex(16)
            return result
    def catalog(self,scene,runtime=None,preview=None):
        result=empty_catalog()
        with self.lock:
            active=self.store.snapshot()['active'] if preview is None else self._program(preview)[1]
            if active is None:return result
            self._program(active['sha256'])
            if preview is None:
                now=self.clock()
                if self.active_sha!=active['sha256']:self.active_sha=active['sha256'];self.elapsed=0;self.last=now;self.paused=False;self.playback_id=secrets.token_hex(16)
                if not self.paused:self.elapsed+=max(0,now-self.last)
                self.last=now;self.paused=bool(runtime and runtime.get('active') and runtime.get('status') in ('ACTIVE','HOLDING','MANUAL'))
                if self.paused:return result
                position=self.elapsed%active['durationSeconds'] if active['repeat'] else min(self.elapsed,max(0,active['durationSeconds']-.04))
            else:position=0;self.preview_leases[preview]=self.clock()
            result['clips']=[dict(scene=scene,url='/api/backgrounds/'+active['sha256']+'.webm',sha256=active['sha256'],bytes=active['bytes'],width=2240,height=1080,fps=30,durationSeconds=active['durationSeconds'],loop=active['repeat'],startSeconds=round(position,3),program=True)]
            if preview is None:result['clips'][0]['playbackId']=self.playback_id
        return result
    def prune(self):
        with self.lock:
            active=self.store.snapshot()['active'];protected={active['sha256']} if active else set()
            if self.ready_sha:protected.add(self.ready_sha)
            if self.job and self.job.get('state')=='READY':protected.add(self.job['program']['sha256'])
            self.preview_leases={sha:at for sha,at in self.preview_leases.items() if self.clock()-at<120};protected.update(self.preview_leases)
            for metadata in self.root.glob('*.json'):
                sha=metadata.stem
                if not digest_id(sha) or sha in protected:continue
                try:
                    path,_=self._program(sha)
                    lock=getattr(self.quota,'lock',self.lock)
                    with lock:path.unlink();metadata.unlink();self.verified.pop(sha,None)
                except (OSError,ValueError):continue
    def cancel(self,job_id):
        with self.lock:
            if not self.job or self.job['id']!=job_id:raise ValueError('Preparation expired')
            if self.job['state']=='PREPARING':
                self.job.update(state='CANCELLED',label='Preparation cancelled; previous show retained')
                if self.process is not None:
                    try:self.process.terminate()
                    except OSError:pass
            return self.status()
    def close(self):
        with self.lock:
            self.closed=True
            if self.job and self.job['state']=='PREPARING':self.cancel(self.job['id'])
            worker=self.worker
        if worker:worker.join(timeout=6)
