"""Installer controls must never be exposed on the cooler's read-only listener."""
import inspect
import json
from pathlib import Path
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from urllib.error import HTTPError
from urllib.request import Request,urlopen
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
from ryuostudio.server import create_server
from ryuostudio.settings import SettingsStore

class FirmwareRoutesTests(unittest.TestCase):
    def setUp(self):
        self.assertIn('firmware',inspect.signature(create_server).parameters,'Firmware controls are not wired into the private service')
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.calls=[];self.fw=SimpleNamespace(snapshot=lambda:dict(state='IDLE',busy=False,enabled=True,serial='TEST-COOLER'),action=self.action)
    def action(self,value):self.calls.append(value);return dict(state='CHECKING')
    def server(self,read_only=False):
        server=create_server(SimpleNamespace(snapshot=lambda:{}),SettingsStore(self.root/'settings.json'),self.root,read_only=read_only,firmware=self.fw)
        worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
        self.addCleanup(lambda:(server.shutdown(),server.server_close(),worker.join(2)))
        base='http://127.0.0.1:'+str(server.server_port)
        token=None if read_only else self.get(base+'/api/bootstrap')['sessionToken'];return base,token
    def get(self,url,headers=None):
        with urlopen(Request(url,headers=headers or {}),timeout=3) as response:return json.load(response)
    def test_private_read_requires_session_and_post_requires_origin_and_session(self):
        base,token=self.server()
        with self.assertRaises(HTTPError) as error:self.get(base+'/api/firmware')
        self.assertEqual(error.exception.code,403)
        self.assertEqual(self.get(base+'/api/firmware',{'X-Ryuo-Session':token})['state'],'IDLE')
        body=b'{"action":"check"}'
        headers={'X-Ryuo-Session':token,'Content-Type':'application/json'}
        with self.assertRaises(HTTPError) as error:urlopen(Request(base+'/api/firmware',body,headers),timeout=3)
        self.assertEqual(error.exception.code,403);self.assertEqual(self.calls,[])
        headers['Origin']=base
        with urlopen(Request(base+'/api/firmware',body,headers),timeout=3) as response:self.assertEqual(json.load(response)['state'],'CHECKING')
        self.assertEqual(self.calls,[dict(action='check')])
    def test_cooler_endpoint_cannot_read_or_start_installer(self):
        base,_=self.server(True)
        with self.assertRaises(HTTPError) as error:self.get(base+'/api/firmware')
        self.assertEqual(error.exception.code,404)
        with self.assertRaises(HTTPError) as error:urlopen(Request(base+'/api/firmware',b'{"action":"check"}',{'Content-Type':'application/json','Origin':base}),timeout=3)
        self.assertEqual(error.exception.code,405);self.assertEqual(self.calls,[])
    def test_report_requires_private_session_and_same_origin(self):
        base,token=self.server();body=b'{"action":"report"}'
        for extra in ({'Origin':base},{'Origin':base,'X-Ryuo-Session':'wrong'},
                      {'Origin':'https://example.invalid','X-Ryuo-Session':token},{'X-Ryuo-Session':token}):
            with self.subTest(headers=extra):
                with self.assertRaises(HTTPError) as error:urlopen(Request(base+'/api/firmware',body,{'Content-Type':'application/json',**extra}),timeout=3)
                self.assertEqual(error.exception.code,403);self.assertEqual(self.calls,[])
        with urlopen(Request(base+'/api/firmware',body,{'Content-Type':'application/json','Origin':base,'X-Ryuo-Session':token}),timeout=3) as response:self.assertEqual(response.status,200)
        self.assertEqual(self.calls,[dict(action='report')])
    def test_report_is_not_available_through_the_cooler_listener(self):
        base,_=self.server(True)
        with self.assertRaises(HTTPError) as error:urlopen(Request(base+'/api/firmware',b'{"action":"report"}',{'Content-Type':'application/json','Origin':base}),timeout=3)
        self.assertEqual(error.exception.code,405);self.assertEqual(self.calls,[])

class ExplicitDisplayTests(unittest.TestCase):
    def test_brightness_requires_an_explicit_selected_cooler(self):
        from ryuostudio.display import PanelBrightness
        with self.assertRaises(ValueError):PanelBrightness(SimpleNamespace(snapshot=lambda:{}),adb='adb')

if __name__=='__main__':unittest.main()
