import copy
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request,urlopen

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))


class GameApiTests(unittest.TestCase):
    def test_valve_artwork_loads_on_desktop_but_not_device_listener(self):
        from ryuostudio.server import create_server
        from ryuostudio.settings import SettingsStore
        from ryuostudio.sources import StudioSampler
        assets=Path(__file__).resolve().parents[1]/'studio/ui'
        with tempfile.TemporaryDirectory() as tmp:
            servers=[create_server(StudioSampler(),SettingsStore(Path(tmp)/'settings.json'),assets,read_only=ro) for ro in (False,True)]
            workers=[threading.Thread(target=s.serve_forever,daemon=True) for s in servers]
            for worker in workers:worker.start()
            try:
                for name,mime in [('valve-scenes.mjs','text/javascript'),('valve-scenes.json','application/json')]:
                    with urlopen(f'http://127.0.0.1:{servers[0].server_port}/{name}',timeout=2) as response:
                        self.assertEqual(response.status,200);self.assertIn(mime,response.headers['Content-Type']);self.assertEqual(response.read(),(assets/name).read_bytes())
                    with self.assertRaises(HTTPError) as error:urlopen(f'http://127.0.0.1:{servers[1].server_port}/{name}',timeout=2)
                    self.assertEqual(error.exception.code,404)
            finally:
                for server in servers:server.shutdown();server.server_close()
                for worker in workers:worker.join(2)
    def test_private_profile_api_and_effective_device_export_preserve_base(self):
        from ryuostudio.games import GameStore,GameEngine
        from ryuostudio.server import create_server
        from ryuostudio.settings import SettingsStore
        from ryuostudio.sources import StudioSampler
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);settings=SettingsStore(root/'settings.json');before=settings.snapshot()
            store=GameStore(root/'game-profiles.json');engine=GameEngine(store,detector=lambda:['game.exe'])
            servers=[create_server(StudioSampler(),settings,root,games=engine,read_only=value) for value in (False,True)]
            workers=[threading.Thread(target=s.serve_forever,daemon=True) for s in servers]
            for worker in workers:worker.start()
            try:
                private,device=['http://127.0.0.1:'+str(s.server_port) for s in servers]
                def read(url):
                    with urlopen(url,timeout=2) as response:return json.load(response)
                token=read(private+'/api/bootstrap')['sessionToken']
                record=read(private+'/api/games');self.assertFalse(record['settings']['enabled'])
                p=dict(id='test-game',name='Test game',processes=['game.exe'],enabled=True,scene='race',accent='blue',layout=None)
                body=json.dumps(dict(revision=0,settings=dict(enabled=True,profiles=[p]))).encode()
                request=Request(private+'/api/games',body,headers={'Content-Type':'application/json','Origin':private,'X-Ryuo-Session':token})
                with urlopen(request,timeout=2) as response:saved=json.load(response)
                self.assertEqual(saved['revision'],1)
                mode=Request(private+'/api/games/mode',json.dumps({'mode':'test-game'}).encode(),headers={'Content-Type':'application/json','Origin':private,'X-Ryuo-Session':token})
                with urlopen(mode,timeout=2) as response:active=json.load(response)
                self.assertEqual(active['active']['name'],'Test game')
                self.assertEqual(read(device+'/api/export')['settings']['scene'],'race')
                self.assertEqual(read(private+'/api/export')['settings'],before['settings'])
                self.assertEqual(read(device+'/api/snapshot')['gameProfile']['active']['id'],'test-game')
                self.assertEqual(settings.snapshot(),before);self.assertFalse((root/'settings.json').exists())
                for url in (device+'/api/games',device+'/api/games/processes'):
                    with self.assertRaises(HTTPError) as error:read(url)
                    self.assertEqual(error.exception.code,404)
                with self.assertRaises(HTTPError) as error:urlopen(Request(private+'/api/games',body,headers={'Content-Type':'application/json','Origin':private}),timeout=2)
                self.assertEqual(error.exception.code,403)
                with self.assertRaises(HTTPError) as error:urlopen(Request(device+'/api/games',body,headers={'Content-Type':'application/json'}),timeout=2)
                self.assertEqual(error.exception.code,405)
            finally:
                for s in servers:s.shutdown();s.server_close()
                for worker in workers:worker.join(2)

if __name__=='__main__':unittest.main()
