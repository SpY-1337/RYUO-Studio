"""Missing inputs must be identified before rendering or changing playback."""
import hashlib,json,sys,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/'host'),str(Path(__file__).resolve().parent)]
from test_shows import show
from ryuostudio.shows import ShowStore
from ryuostudio.show_composer import ShowComposer
from ryuostudio.media_library import MediaLibrary
from ryuostudio.photo_library import PhotoLibrary

class MissingMediaTests(unittest.TestCase):
    def test_all_missing_items_are_identified_and_applied_show_is_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);media=MediaLibrary(root/'media');photos=PhotoLibrary(root/'photos')
            store=ShowStore(root/'shows.json')
            store.save(0,dict(selected=None,shows=[show(items=[dict(kind='video',source='a'*64,duration=3),dict(kind='photo',source='b'*64,duration=4)])]))
            program=dict(showId='space-evening',sha256='c'*64,bytes=1234,durationSeconds=7,repeat=True,name='Working show')
            store.activate(1,program);before=store.path.read_bytes()
            def resolve(kind,source):
                if kind=='photo':return photos.resolve(source)
                stream,_=media.open('/api/backgrounds/'+source+'.webm');stream.close();return media.root/(source+'.webm')
            composer=ShowComposer(root/'programs',store,resolve)
            try:
                composer.prepare('space-evening');deadline=time.monotonic()+3
                while composer.status()['state']=='PREPARING' and time.monotonic()<deadline:time.sleep(.01)
                result=composer.status()
                self.assertEqual(result['state'],'ERROR')
                self.assertEqual(result.get('missingMedia'),[dict(index=0,kind='video',source='a'*64),dict(index=1,kind='photo',source='b'*64)])
                self.assertIn('Repair',result['error'])
                self.assertEqual(store.path.read_bytes(),before)
                self.assertEqual(store.snapshot()['active'],program)
            finally:composer.close()

    def test_later_missing_item_is_found_before_rendering_the_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);first=root/'exists.webm';first.write_bytes(b'input whose rendering must not start')
            store=ShowStore(root/'shows.json');store.save(0,dict(selected=None,shows=[show()]))
            def resolve(kind,source):return first if kind=='preset' else root/'missing.jpg'
            composer=ShowComposer(root/'programs',store,resolve)
            try:
                with patch.object(composer,'_run',side_effect=AssertionError('Rendering began before media checks finished')):
                    composer.prepare('space-evening');deadline=time.monotonic()+3
                    while composer.status()['state']=='PREPARING' and time.monotonic()<deadline:time.sleep(.01)
                result=composer.status()
                self.assertEqual(result.get('missingMedia'),[dict(index=1,kind='photo',source='a'*64)])
                self.assertEqual(list((root/'programs').glob('*.webm')),[])
            finally:composer.close()

if __name__=='__main__':unittest.main()
