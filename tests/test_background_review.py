import base64,hashlib,json,shutil,subprocess,tempfile,threading,time,unittest
from pathlib import Path
from urllib.request import urlopen
from ryuostudio.settings import SettingsStore
from ryuostudio.shows import ShowStore
from ryuostudio.show_composer import ShowComposer,definition
from ryuostudio.show_backgrounds import ProgramBackgrounds
from ryuostudio.server import create_server
from ryuostudio.photo_library import PhotoLibrary
from ryuostudio.media_library import MediaLibrary
from test_shows import show
from test_photo_library import png

class ReviewTests(unittest.TestCase):
    def fixture(self,root,clock=lambda:0):
        store=ShowStore(root/'shows.json');row=show(items=[dict(kind='preset',source='orbital-earth',duration=2)])
        store.save(0,dict(selected=None,shows=[row]));composer=ShowComposer(root/'programs',store,lambda k,s:None,clock=clock)
        return store,row,composer
    def program(self,composer,row,raw):
        sha=hashlib.sha256(raw).hexdigest();program=dict(showId=row['id'],sha256=sha,bytes=len(raw),durationSeconds=2,repeat=True,name=row['name'])
        (composer.root/(sha+'.webm')).write_bytes(raw);(composer.root/(sha+'.json')).write_text(json.dumps(program));return program
    def test_synthetic_standby_and_preview_requests_do_not_pause_default_clock(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);clock=[0.];store,row,composer=self.fixture(root,lambda:clock[0]);store.activate(1,self.program(composer,row,b'old'))
            class Bundled:
                slots=threading.BoundedSemaphore(4)
                def manifest(self,runtime=None):return dict(format='ryuo-background-library',version=1,storage='pc',clips=[])
            class Empty:
                @property
                def store(self):
                    class Store:
                        def snapshot(self):return dict(settings=dict(profiles=[]))
                    return Store()
                def snapshot(self):return dict(status='DEFAULT')
                def device_snapshot(self):return {}
            server=create_server(Empty(),SettingsStore(root/'settings.json'),root,games=Empty(),standalone=Empty(),shows=composer,backgrounds=ProgramBackgrounds(Bundled(),composer,SettingsStore(root/'settings.json')))
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();base=f'http://127.0.0.1:{server.server_port}'
            try:
                for value in (0,.2,.4,.6):
                    clock[0]=value
                    with urlopen(base+'/api/backgrounds') as response:clip=json.load(response)['clips'][0]
                    self.assertAlmostEqual(clip['startSeconds'],value,delta=.001)
                    for path in ('/api/standalone/device','/api/backgrounds/preview?profile=steam-620&scene=valve-portal'):
                        with urlopen(base+path) as response:response.read()
            finally:server.shutdown();server.server_close();thread.join(2);composer.close()
    def test_apply_checks_content_before_replacing_the_previous_pointer(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);store,row,composer=self.fixture(root)
            old=self.program(composer,row,b'old');store.activate(1,old);new=self.program(composer,row,b'new');composer.job=dict(id='test',state='READY',showId=row['id'],definition=definition(row),program=new)
            (composer.root/(new['sha256']+'.webm')).write_bytes(b'BAD');before=store.path.read_bytes()
            try:
                with self.assertRaises(ValueError):composer.apply('test',2)
                self.assertEqual(store.path.read_bytes(),before)
            finally:composer.close()
    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg tools unavailable')
    def test_single_photo_keeps_its_requested_repeat_duration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);photo=root/'image.png';photo.write_bytes(png());store=ShowStore(root/'shows.json');row=show(items=[dict(kind='photo',source='a'*64,duration=2)],panZoom=False)
            store.save(0,dict(selected=None,shows=[row]));composer=ShowComposer(root/'programs',store,lambda k,s:photo)
            try:
                composer.prepare(row['id']);deadline=time.monotonic()+20
                while composer.status()['state']=='PREPARING' and time.monotonic()<deadline:time.sleep(.05)
                state=composer.status();self.assertEqual(state['state'],'READY',state);self.assertAlmostEqual(state['program']['durationSeconds'],2,delta=.04)
            finally:composer.close()
    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg tools unavailable')
    def test_truncated_jpeg_and_video_never_publish_ready(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);photo=root/'input.jpg';video=root/'input.webm'
            subprocess.run([shutil.which('ffmpeg'),'-y','-v','error','-f','lavfi','-i','testsrc2=s=320x240:r=30','-frames:v','1',str(photo)],check=True,timeout=15)
            subprocess.run([shutil.which('ffmpeg'),'-y','-v','error','-f','lavfi','-i','testsrc2=s=320x240:r=30','-t','4','-c:v','libvpx-vp9',str(video)],check=True,timeout=15)
            for path,lib,options in [(photo,PhotoLibrary(root/'photos'),{}),(video,MediaLibrary(root/'media'),dict(start=0,duration=None,fit='crop'))]:
                raw=path.read_bytes()[:path.stat().st_size//3];job=lib.start(dict(name=path.name,bytes=len(raw),**options));lib.chunk(dict(id=job['id'],offset=0,data=base64.b64encode(raw).decode()));lib.finish(dict(id=job['id']));deadline=time.monotonic()+20
                while lib.status()['state']=='CONVERTING' and time.monotonic()<deadline:time.sleep(.05)
                try:self.assertEqual(lib.status()['state'],'ERROR',lib.status());self.assertEqual(lib.list(),[])
                finally:lib.close()
    def test_actual_converted_quota_is_atomic_and_deduplicates_replacements(self):
        from ryuostudio.media_budget import MediaBudget
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);budget=MediaBudget([root],limit=15);targets=[root/('a'*64+'.webm'),root/('b'*64+'.webm')];sources=[root/'one.pending',root/'two.pending']
            for p in sources:p.write_bytes(b'x'*10)
            results=[];barrier=threading.Barrier(2)
            def publish(i):
                barrier.wait()
                try:
                    with budget.publish([(sources[i],targets[i])]):sources[i].replace(targets[i])
                    results.append('ok')
                except ValueError:results.append('full')
            workers=[threading.Thread(target=publish,args=(i,)) for i in range(2)]
            for t in workers:t.start()
            for t in workers:t.join(2)
            self.assertEqual(sorted(results),['full','ok']);existing=next(p for p in targets if p.exists());replacement=root/'replacement.pending';replacement.write_bytes(b'y'*10)
            with budget.publish([(replacement,existing)]):replacement.replace(existing)
            self.assertEqual(budget(),10)
    def test_unused_media_can_be_archived_and_restored_without_replacing_live_assets(self):
        from ryuostudio.media_budget import MediaBudget
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);media=root/'media';media.mkdir();photos=root/'photos';photos.mkdir();budget=MediaBudget([media,photos],limit=5000,archive_root=root/'archive')
            for c in 'ab':
                (media/(c*64+'.webm')).write_bytes(b'x'*10);(media/(c*64+'.json')).write_text(json.dumps(dict(sha256=c*64)))
            before=budget();result=budget.archive_unused({'a'*64});self.assertEqual(result['items'],1);self.assertTrue((media/('a'*64+'.webm')).exists());self.assertFalse((media/('b'*64+'.webm')).exists());self.assertLess(budget(),before)
            self.assertEqual(budget.restore(result['id'])['items'],1);self.assertEqual(budget(),before)
    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg tools unavailable')
    def test_expanding_photo_respects_actual_budget_and_keeps_old_assets(self):
        from ryuostudio.media_budget import MediaBudget
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);budget=MediaBudget([root],limit=1000);lib=PhotoLibrary(root,quota=budget);raw=png();job=lib.start(dict(name='input.png',bytes=len(raw)));lib.chunk(dict(id=job['id'],offset=0,data=base64.b64encode(raw).decode()));lib.finish(dict(id=job['id']));deadline=time.monotonic()+20
            while lib.status()['state']=='CONVERTING' and time.monotonic()<deadline:time.sleep(.05)
            try:self.assertEqual(lib.status()['state'],'ERROR',lib.status());self.assertEqual(lib.list(),[]);self.assertEqual(budget(),0)
            finally:lib.close()
    def test_pruning_keeps_active_ready_and_leased_previews(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);clock=[0.];store,row,composer=self.fixture(root,lambda:clock[0]);active=self.program(composer,row,b'active');ready=self.program(composer,row,b'ready');preview=self.program(composer,row,b'preview');store.activate(1,active)
            composer.job=dict(state='READY',program=ready);composer.catalog('weather',preview=preview['sha256'])
            try:
                composer.prune();self.assertTrue((composer.root/(preview['sha256']+'.webm')).exists());clock[0]=200;composer.prune()
                self.assertFalse((composer.root/(preview['sha256']+'.webm')).exists());self.assertTrue((composer.root/(active['sha256']+'.webm')).exists());self.assertTrue((composer.root/(ready['sha256']+'.webm')).exists())
            finally:composer.close()
    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg tools unavailable')
    def test_shuffle_history_survives_other_shows_and_cancelled_attempts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);photo=root/'source.png';photo.write_bytes(png());store=ShowStore(root/'shows.json')
            row=show(items=[dict(kind='photo',source=c*64,duration=2) for c in 'abc'],shuffle=True,transition='cut',panZoom=False);other=dict(row,id='other')
            store.save(0,dict(selected=None,shows=[row,other]));composer=ShowComposer(root/'programs',store,lambda k,s:photo)
            def prepare(ident,seed,cancel=False):
                job=composer.prepare(ident,seed=seed)
                if cancel:composer.cancel(job['id'])
                composer.worker.join(20);state=composer.status();self.assertEqual(state['state'],'CANCELLED' if cancel else 'READY',state);return state
            try:
                first=prepare(row['id'],5);self.assertEqual(first['order'],[0,1,2]);prepare('other',5)
                following=prepare(row['id'],4);self.assertNotEqual(following['order'][0],first['order'][-1])
                prepare(row['id'],5,cancel=True);after=prepare(row['id'],5);self.assertNotEqual(after['order'][0],following['order'][-1])
            finally:composer.close()

if __name__=='__main__':unittest.main()
