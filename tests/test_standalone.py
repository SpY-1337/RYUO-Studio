import copy
import json
from pathlib import Path
import tempfile
import unittest

from ryuostudio.standalone import StandaloneStore, DEFAULT_STANDALONE, validate_standalone
from ryuostudio.settings import RevisionConflict


class StandaloneTests(unittest.TestCase):
    def test_legacy_seconds_are_hidden_without_rewriting_saved_preferences(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'standalone.json';legacy=copy.deepcopy(DEFAULT_STANDALONE);legacy.pop('showSeconds',None)
            path.write_text(json.dumps(dict(format='ryuo-standalone',version=1,revision=4,settings=legacy)))
            before=path.read_bytes();store=StandaloneStore(path)
            self.assertIsNone(store.error);self.assertFalse(store.snapshot()['settings']['showSeconds'])
            self.assertEqual(path.read_bytes(),before)
            cfg=store.snapshot()['settings'];cfg['showSeconds']=True;store.save(4,cfg)
            self.assertTrue(StandaloneStore(path).snapshot()['settings']['showSeconds'])

    def test_seconds_option_is_strict_and_unknown_fields_stay_rejected(self):
        for patch in ({'showSeconds':1},{'showSeconds':'false'},{'extra':False}):
            cfg=copy.deepcopy(DEFAULT_STANDALONE);cfg.update(patch)
            with self.assertRaises(ValueError):validate_standalone(cfg)

    def test_device_preferences_are_read_only_and_desktop_writes_need_session(self):
        import threading
        from urllib.request import urlopen,Request
        from urllib.error import HTTPError
        from ryuostudio.server import create_server
        from ryuostudio.settings import SettingsStore
        from ryuostudio.sources import StudioSampler
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);store=StandaloneStore(root/'standalone.json')
            servers=[create_server(StudioSampler(),SettingsStore(root/'settings.json'),root,standalone=store,read_only=ro) for ro in (False,True)]
            for server in servers:threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                private,device=['http://127.0.0.1:'+str(s.server_port) for s in servers]
                with urlopen(private+'/api/bootstrap') as response:token=json.load(response)['sessionToken']
                with urlopen(device+'/api/standalone/device') as response:packet=json.load(response)
                self.assertEqual(packet['settings']['style'],'digital')
                body=json.dumps(dict(revision=0,settings=DEFAULT_STANDALONE)).encode()
                for endpoint,headers,code in [(private,{'Origin':private},403),(device,{},405)]:
                    with self.assertRaises(HTTPError) as error:urlopen(Request(endpoint+'/api/standalone',body,headers={'Content-Type':'application/json',**headers}))
                    self.assertEqual(error.exception.code,code)
                with urlopen(Request(private+'/api/standalone',body,headers={'Content-Type':'application/json','Origin':private,'X-Ryuo-Session':token})) as response:self.assertEqual(json.load(response)['revision'],1)
                with self.assertRaises(HTTPError) as error:urlopen(device+'/api/media')
                self.assertEqual(error.exception.code,404)
            finally:
                for server in servers:server.shutdown();server.server_close()
    def test_defaults_and_read_only_time_packet_exclude_other_preferences(self):
        with tempfile.TemporaryDirectory() as root:
            store=StandaloneStore(Path(root)/'standalone.json',clock=lambda:1800000000)
            packet=store.device_snapshot()
            self.assertEqual(packet['settings']['brightness'],30)
            self.assertEqual(packet['settings']['graceSeconds'],15)
            self.assertFalse(packet['settings']['night']['enabled'])
            self.assertEqual(packet['utcMs'],1800000000000)
            self.assertNotIn('sessionToken',packet)
            self.assertFalse(store.path.exists())

    def test_save_persists_and_conflict_does_not_change_bytes(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'standalone.json'; store=StandaloneStore(path)
            cfg=copy.deepcopy(DEFAULT_STANDALONE);cfg['style']='analog';cfg['timeOffsetMs']=3600000;cfg['timeSource']='manual'
            store.save(0,cfg); original=path.read_bytes()
            self.assertEqual(StandaloneStore(path).snapshot()['settings'],cfg)
            with self.assertRaises(RevisionConflict):store.save(0,DEFAULT_STANDALONE)
            self.assertEqual(path.read_bytes(),original)

    def test_corrupt_store_is_retained_and_writes_are_blocked(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'standalone.json';path.write_text('{broken')
            store=StandaloneStore(path)
            self.assertTrue(store.snapshot()['error'])
            with self.assertRaises(ValueError):store.save(0,DEFAULT_STANDALONE)
            self.assertEqual(path.read_text(),'{broken')

    def test_bounds_and_unknown_fields_are_rejected(self):
        for key,value in [('brightness',0),('brightness',True),('graceSeconds',1),('timezone','bad/zone'),('style','run.exe'),('mascot','yes'),('timeOffsetMs',float('nan'))]:
            cfg=copy.deepcopy(DEFAULT_STANDALONE);cfg[key]=value
            with self.subTest(key=key,value=value),self.assertRaises(ValueError):validate_standalone(cfg)
        cfg=copy.deepcopy(DEFAULT_STANDALONE);cfg['night']['start']='25:00'
        with self.assertRaises(ValueError):validate_standalone(cfg)


if __name__=='__main__':unittest.main()
