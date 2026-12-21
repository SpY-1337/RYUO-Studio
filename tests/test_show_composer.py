import copy,hashlib,json,shutil,subprocess,sys,tempfile,time,unittest
from pathlib import Path
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/'host'),str(Path(__file__).resolve().parent)]
from test_shows import show
try:from ryuostudio.show_composer import ShowComposer
except ImportError:ShowComposer=None
from ryuostudio.shows import ShowStore
from unittest.mock import patch

class ComposerTests(unittest.TestCase):
    def test_stream_ranges_reuse_a_verified_hash_and_detect_file_changes(self):
        self.assertIsNotNone(ShowComposer,'PC background show preparation is missing')
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);composer=ShowComposer(root/'programs',ShowStore(root/'shows.json'),lambda k,s:None)
            raw=b'controlled-immutable-stream';sha=hashlib.sha256(raw).hexdigest();movie=composer.root/(sha+'.webm');movie.write_bytes(raw)
            program=dict(showId='test',sha256=sha,bytes=len(raw),durationSeconds=10,repeat=True,name='Test')
            (composer.root/(sha+'.json')).write_text(json.dumps(program));url='/api/backgrounds/'+sha+'.webm'
            try:
                # A settled file can reuse its verified hash; a newly written
                # file must be rechecked even on a coarse filesystem clock.
                with patch('ryuostudio.backgrounds.time.time_ns',return_value=time.time_ns()+3000000000),patch.object(composer,'_hash',wraps=composer._hash) as hashed:
                    for _ in range(3):
                        stream,_=composer.open(url)
                        with stream:self.assertEqual(stream.read(),raw)
                    self.assertEqual(hashed.call_count,1,'Each native byte-range request must not rehash a large unchanged video')
                movie.write_bytes(b'X'+raw[1:])
                with self.assertRaises(ValueError):composer.open(url)
            finally:composer.close()
    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg tools unavailable')
    def test_single_short_video_can_repeat_without_becoming_too_short(self):
        self.assertIsNotNone(ShowComposer,'PC background show preparation is missing')
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);video=root/'source.webm'
            subprocess.run([shutil.which('ffmpeg'),'-y','-v','error','-f','lavfi','-i','color=blue:s=160x90:r=30','-t','1','-c:v','libvpx-vp9',str(video)],check=True,timeout=15)
            store=ShowStore(root/'shows.json');store.save(0,dict(selected=None,shows=[show(items=[dict(kind='video',source='a'*64,duration=1)],repeat=True)]))
            composer=ShowComposer(root/'programs',store,lambda k,s:video)
            try:
                composer.prepare('space-evening');deadline=time.monotonic()+20
                while composer.status()['state']=='PREPARING' and time.monotonic()<deadline:time.sleep(.05)
                self.assertEqual(composer.status()['state'],'READY',composer.status())
                self.assertGreaterEqual(composer.status()['program']['durationSeconds'],1)
            finally:composer.close()
    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg tools unavailable')
    def test_actual_photo_video_show_previews_without_apply_and_failed_replacement_preserves_active(self):
        self.assertIsNotNone(ShowComposer,'PC background show preparation is missing')
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);video=root/'video.webm';photo=root/'photo.jpg'
            flags=dict(creationflags=subprocess.CREATE_NO_WINDOW) if sys.platform=='win32' else {}
            for color,path,extra in [('green',video,['-t','1','-c:v','libvpx-vp9']),('red',photo,['-frames:v','1'])]:
                subprocess.run([shutil.which('ffmpeg'),'-y','-v','error','-f','lavfi','-i','color='+color+':s=320x180:r=30',*extra,str(path)],check=True,timeout=15,**flags)
            store=ShowStore(root/'shows.json');row=show(items=[dict(kind='video',source='a'*64,duration=1),dict(kind='photo',source='b'*64,duration=2)],repeat=False,transitionSeconds=.2,panZoom=False,dim=0)
            store.save(0,dict(selected=None,shows=[row]));clock=[0.]
            def resolve(kind,source):return video if kind=='video' else photo
            composer=ShowComposer(root/'programs',store,resolve,clock=lambda:clock[0])
            try:
                job=composer.prepare('space-evening');deadline=time.monotonic()+40
                while composer.status()['state']=='PREPARING' and time.monotonic()<deadline:time.sleep(.05)
                prepared=composer.status();self.assertEqual(prepared['state'],'READY',prepared)
                self.assertIsNone(store.snapshot()['active']);program=prepared['program']
                self.assertAlmostEqual(program['durationSeconds'],2.8,delta=.07)
                self.assertFalse(program['repeat'])
                stream,clip=composer.open('/api/backgrounds/'+program['sha256']+'.webm')
                with stream:self.assertEqual(hashlib.sha256(stream.read()).hexdigest(),program['sha256'])
                decoded=json.loads(subprocess.check_output([shutil.which('ffprobe'),'-v','error','-show_streams','-of','json',str(composer.root/(program['sha256']+'.webm'))],timeout=15,**flags))['streams'][0]
                self.assertEqual(decoded.get('color_range'),'tv','Full-range JPEG inputs must become limited-range display video')
                self.assertEqual(decoded.get('color_space'),'bt709')
                active=composer.apply(job['id'],1);self.assertEqual(active['active']['sha256'],program['sha256'])
                first_play=composer.catalog('weather',dict(status='DEFAULT'))['clips'][0]['playbackId']
                self.assertEqual(composer.catalog('weather',dict(status='DEFAULT'))['clips'][0]['playbackId'],first_play)
                composer.apply(job['id'],2)
                self.assertNotEqual(composer.catalog('weather',dict(status='DEFAULT'))['clips'][0]['playbackId'],first_play,'Applying the same movie restarts playback without cache polling restarting it')
                before=store.path.read_bytes();clock[0]=1
                self.assertAlmostEqual(composer.catalog('weather',dict(status='DEFAULT'))['clips'][0]['startSeconds'],1,delta=.01)
                clock[0]=2;self.assertEqual(composer.catalog('weather',dict(status='ACTIVE',active={'id':'game'}))['clips'],[])
                clock[0]=20;resumed=composer.catalog('weather',dict(status='DEFAULT'))['clips'][0]
                self.assertAlmostEqual(resumed['startSeconds'],2,delta=.01)
                photo.unlink();composer.prepare('space-evening')
                deadline=time.monotonic()+20
                while composer.status()['state']=='PREPARING' and time.monotonic()<deadline:time.sleep(.05)
                self.assertEqual(composer.status()['state'],'ERROR');self.assertEqual(store.path.read_bytes(),before)
                self.assertEqual(composer.catalog('weather',dict(status='DEFAULT'))['clips'][0]['sha256'],program['sha256'])
                self.assertEqual([p.name for p in (root/'programs').glob('*.partial*')],[])
            finally:composer.close()

if __name__=='__main__':unittest.main()
