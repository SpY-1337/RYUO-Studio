import json,sys,tempfile,threading,unittest
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
from ryuostudio.settings import SettingsStore
from ryuostudio.server import create_server
try:from ryuostudio.show_composer import ShowComposer
except ImportError:ShowComposer=None
from ryuostudio.shows import ShowStore

class ShowApiTests(unittest.TestCase):
    def test_private_library_and_read_only_preview_guards_preserve_settings(self):
        self.assertIsNotNone(ShowComposer,'Background Library API is missing')
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);settings=SettingsStore(root/'settings.json');before=settings.snapshot()
            composer=ShowComposer(root/'programs',ShowStore(root/'shows.json'),lambda k,s:None)
            class Sampler:
                def snapshot(self):return dict(status='UNAVAILABLE')
            servers=[];workers=[]
            try:
                for ro in (False,True):
                    s=create_server(Sampler(),settings,root,read_only=ro,shows=composer);servers.append(s)
                    t=threading.Thread(target=s.serve_forever,daemon=True);workers.append(t);t.start()
                desktop,device=[f'http://127.0.0.1:{s.server_port}' for s in servers]
                token=json.load(urlopen(desktop+'/api/bootstrap'))['sessionToken']
                req=Request(desktop+'/api/shows',headers={'X-Ryuo-Session':token})
                self.assertEqual(json.load(urlopen(req))['settings']['shows'],[])
                for base,path,code in [(desktop,'/api/shows',403),(device,'/api/shows',404),(device,'/api/shows/preview?scene=weather&preset=orbital-earth',404)]:
                    with self.assertRaises(HTTPError) as error:urlopen(base+path)
                    self.assertEqual(error.exception.code,code)
                self.assertEqual(settings.snapshot(),before);self.assertFalse(settings.path.exists())
            finally:
                composer.close()
                for s in servers:s.shutdown();s.server_close()
                for t in workers:t.join(2)

if __name__=='__main__':unittest.main()
