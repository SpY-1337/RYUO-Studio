import base64,json,shutil,struct,sys,tempfile,time,unittest,zlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
try:from ryuostudio.photo_library import PhotoLibrary
except ImportError:PhotoLibrary=None

def png():
    def chunk(tag,raw):return struct.pack('>I',len(raw))+tag+raw+struct.pack('>I',zlib.crc32(tag+raw)&0xffffffff)
    rows=b''.join(b'\0'+bytes([x%256,y%256,100])*64 for y in range(32) for x in [y*2])
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',64,32,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(rows))+chunk(b'IEND',b'')

class PhotoTests(unittest.TestCase):
    def test_linked_library_is_rejected(self):
        self.assertIsNotNone(PhotoLibrary,'Photo importing is missing')
        with tempfile.TemporaryDirectory() as root:
            target=Path(root)/'target';target.mkdir();link=Path(root)/'linked'
            try:link.symlink_to(target,target_is_directory=True)
            except OSError:self.skipTest('Symbolic link privilege unavailable')
            with self.assertRaises(ValueError):PhotoLibrary(link)
    def test_names_and_incomplete_cancel_do_not_publish_photos(self):
        self.assertIsNotNone(PhotoLibrary,'Photo importing is missing')
        with tempfile.TemporaryDirectory() as root:
            lib=PhotoLibrary(root)
            for name in ('../image.jpg','https://image.png','vector.svg','movie.mp4'):
                with self.assertRaises(ValueError):lib.start(dict(name=name,bytes=4))
            job=lib.start(dict(name='My photo.png',bytes=4));lib.chunk(dict(id=job['id'],offset=0,data='YWI='))
            with self.assertRaises(ValueError):lib.finish(dict(id=job['id']))
            lib.cancel(dict(id=job['id']));self.assertEqual(lib.list(),[]);lib.close()
    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg tools unavailable')
    def test_actual_photo_is_normalized_and_hash_verified_without_paths_or_metadata(self):
        self.assertIsNotNone(PhotoLibrary,'Photo importing is missing')
        with tempfile.TemporaryDirectory() as root:
            lib=PhotoLibrary(root);raw=png();job=lib.start(dict(name='Holiday.png',bytes=len(raw)))
            lib.chunk(dict(id=job['id'],offset=0,data=base64.b64encode(raw).decode()));lib.finish(dict(id=job['id']))
            deadline=time.monotonic()+15
            while lib.status()['state']=='CONVERTING' and time.monotonic()<deadline:time.sleep(.05)
            result=lib.status();self.assertEqual(result['state'],'READY',result)
            row=lib.list()[0];self.assertEqual(row['name'],'Holiday.png');self.assertNotIn('path',row)
            path=lib.resolve(row['sha256']);self.assertTrue(path.is_file());self.assertLessEqual(row['width'],2240);self.assertLessEqual(row['height'],1080)
            thumb,info=lib.open('/api/photos/'+row['sha256']+'-thumb.jpg')
            with thumb:self.assertLess(len(thumb.read()),262144)
            self.assertLessEqual(info['width'],448);self.assertLessEqual(info['height'],216)
            with path.open('r+b') as stream:stream.write(b'bad')
            with self.assertRaises(ValueError):lib.resolve(row['sha256'])
            lib.close()

if __name__=='__main__':unittest.main()
