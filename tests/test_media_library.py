import base64
from pathlib import Path
import tempfile
import unittest
import json
import shutil
import subprocess
import time

from ryuostudio.media_library import MediaLibrary


class MediaTests(unittest.TestCase):
    def test_full_video_import_accepts_null_duration_and_preserves_old_numeric_mode(self):
        with tempfile.TemporaryDirectory() as root:
            library=MediaLibrary(root)
            job=library.start(dict(name='Full background.mp4',bytes=4,start=0,duration=None,fit='crop'))
            self.assertIsNone(job['duration']);library.cancel(dict(id=job['id']))
            job=library.start(dict(name='Long selection.mp4',bytes=4,start=0,duration=600,fit='fit'))
            self.assertEqual(job['duration'],600);library.cancel(dict(id=job['id']))
    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg tools unavailable')
    def test_real_video_conversion_publishes_only_hash_verified_silent_native_clip(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);source=root/'source.mp4'
            subprocess.run([shutil.which('ffmpeg'),'-y','-v','error','-f','lavfi','-i','testsrc2=s=320x180:r=15','-t','1.2','-c:v','mpeg4',str(source)],check=True,timeout=20)
            lib=MediaLibrary(root/'managed');raw=source.read_bytes();job=lib.start(dict(name='test.mp4',bytes=len(raw),start=0,duration=1,fit='crop'))
            lib.chunk(dict(id=job['id'],offset=0,data=base64.b64encode(raw).decode()));lib.finish(dict(id=job['id']))
            deadline=time.monotonic()+45
            while lib.status()['state']=='CONVERTING' and time.monotonic()<deadline:time.sleep(.1)
            state=lib.status();self.assertEqual(state['state'],'READY',state)
            sha=state['clip']['sha256'];stream,clip=lib.open('/api/backgrounds/'+sha+'.webm')
            with stream:self.assertEqual(len(stream.read()),clip['bytes'])
            probe=json.loads(subprocess.check_output([shutil.which('ffprobe'),'-v','error','-show_streams','-of','json',str(root/'managed'/(sha+'.webm'))],timeout=10))
            self.assertEqual(len(probe['streams']),1);self.assertEqual(probe['streams'][0]['codec_name'],'vp9');self.assertEqual(probe['streams'][0]['width'],2240);self.assertEqual(probe['streams'][0]['height'],1080)
            with (root/'managed'/(sha+'.webm')).open('r+b') as altered:altered.write(b'BAD')
            with self.assertRaises(ValueError):lib.open('/api/backgrounds/'+sha+'.webm')
    def test_cancelled_or_incomplete_import_never_becomes_media(self):
        with tempfile.TemporaryDirectory() as root:
            library=MediaLibrary(root)
            state=library.start({'name':'Portal.webm','bytes':4,'start':0,'duration':12,'fit':'crop'})
            identity=state['id']
            library.chunk({'id':identity,'offset':0,'data':base64.b64encode(b'ab').decode()})
            with self.assertRaises(ValueError):library.finish({'id':identity})
            library.cancel({'id':identity})
            self.assertEqual(library.status()['state'],'CANCELLED')
            self.assertEqual(library.list(),[])

    def test_upload_order_size_and_names_are_validated(self):
        with tempfile.TemporaryDirectory() as root:
            library=MediaLibrary(root)
            for name in ('../bad.webm','http://bad.webm','a.exe'):
                with self.assertRaises(ValueError):library.start({'name':name,'bytes':4,'start':0,'duration':12,'fit':'crop'})
            s=library.start({'name':'my game.mp4','bytes':4,'start':0,'duration':12,'fit':'fit'})
            with self.assertRaises(ValueError):library.chunk({'id':s['id'],'offset':1,'data':'YWI='})
            with self.assertRaises(ValueError):library.chunk({'id':s['id'],'offset':0,'data':'YWJjZGU='})
            self.assertEqual(library.status()['received'],0)
            library.cancel({'id':s['id']})

    def test_bridge_shutdown_cancels_staging_without_publishing_it(self):
        with tempfile.TemporaryDirectory() as root:
            library=MediaLibrary(root);s=library.start(dict(name='movie.mp4',bytes=4,start=0,duration=12,fit='fit'))
            library.chunk(dict(id=s['id'],offset=0,data='YWI='));library.close()
            self.assertEqual(library.status()['state'],'CANCELLED');self.assertEqual(library.list(),[])
            self.assertEqual(list(Path(root).glob('*.upload')),[])

    def test_only_completed_catalog_hashes_can_be_opened(self):
        with tempfile.TemporaryDirectory() as root:
            library=MediaLibrary(root)
            (Path(root)/'outside.webm').write_bytes(b'abc')
            with self.assertRaises((ValueError,OSError)):library.open('/api/backgrounds/outside.webm')
            self.assertEqual(library.list(),[])


if __name__=='__main__':unittest.main()
