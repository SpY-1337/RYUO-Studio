"""Login registration against isolated real HKCU keys, never the user's Run key."""
from pathlib import Path
import importlib,os,sys,tempfile,threading,unittest,uuid
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))

@unittest.skipUnless(os.name=='nt','Windows HKCU integration')
class StartupTests(unittest.TestCase):
    def setUp(self):
        import winreg
        self.reg=winreg;self.root=r'Software\RYUO Studio\Tests'+'\\'+uuid.uuid4().hex
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.exe=Path(self.tmp.name)/'Folder with spaces'/'RYUO Studio.exe';self.exe.parent.mkdir();self.exe.write_bytes(b'fixture')
        try:self.module=importlib.import_module('ryuostudio.startup')
        except ModuleNotFoundError:self.fail('Windows login startup support is missing')
        self.startup=self.module.WindowsStartup(str(self.exe),registry_root=self.root)
        self.addCleanup(self.cleanup_registry)
    def cleanup_registry(self):
        for suffix in ('Run','StartupApproved',''):
            try:self.reg.DeleteKey(self.reg.HKEY_CURRENT_USER,self.root+('\\'+suffix if suffix else ''))
            except FileNotFoundError:pass
    def read(self,name='RYUO Studio'):
        try:
            with self.reg.OpenKey(self.reg.HKEY_CURRENT_USER,self.root+r'\Run') as key:return self.reg.QueryValueEx(key,name)
        except FileNotFoundError:return None
    def write(self,value,name='RYUO Studio'):
        with self.reg.CreateKey(self.reg.HKEY_CURRENT_USER,self.root+r'\Run') as key:self.reg.SetValueEx(key,name,0,self.reg.REG_SZ,value)
    def test_enable_registers_quoted_minimized_launcher_and_disable_removes_only_our_entry(self):
        self.write('keep this entry','Other app')
        self.assertFalse(self.startup.snapshot()['enabled'])
        self.assertTrue(self.startup.action({'enabled':True})['enabled'])
        self.assertEqual(self.read(),('"'+str(self.exe)+'" --startup',self.reg.REG_SZ))
        self.assertFalse(self.startup.action({'enabled':False})['enabled'])
        self.assertIsNone(self.read());self.assertEqual(self.read('Other app')[0],'keep this entry')
    def test_foreign_registration_is_preserved_on_both_actions(self):
        self.write('"C:\\Other app\\RYUO Studio.exe" --startup')
        self.assertEqual(self.startup.snapshot()['status'],'CONFLICT')
        for enabled in (True,False):
            with self.assertRaises(ValueError):self.startup.action({'enabled':enabled})
        self.assertEqual(self.read()[0],'"C:\\Other app\\RYUO Studio.exe" --startup')
    def test_windows_path_casing_does_not_reject_the_real_native_launcher(self):
        try:other=self.module.WindowsStartup(str(self.exe).lower(),registry_root=self.root)
        except ValueError:self.fail('Windows launcher casing was treated as a different executable')
        self.assertTrue(other.action({'enabled':True})['enabled'])
        self.assertTrue(self.startup.snapshot()['enabled'])
    def test_windows_disabled_startup_is_reported_without_overwriting_its_approval(self):
        self.startup.action({'enabled':True})
        with self.reg.CreateKey(self.reg.HKEY_CURRENT_USER,self.root+r'\StartupApproved') as key:self.reg.SetValueEx(key,'RYUO Studio',0,self.reg.REG_BINARY,b'\x03'+b'\0'*11)
        state=self.startup.snapshot();self.assertFalse(state['enabled']);self.assertEqual(state['status'],'BLOCKED')
        with self.assertRaises(ValueError):self.startup.action({'enabled':True})
        self.startup.action({'enabled':False});self.assertIsNone(self.read())
    def test_malformed_actions_and_missing_executable_never_register(self):
        for body in ({},{'enabled':1},{'enabled':'true'},{'enabled':True,'path':'C:/elsewhere'},[]):
            with self.assertRaises(ValueError):self.startup.action(body)
        self.exe.unlink()
        with self.assertRaises((OSError,ValueError)):self.startup.action({'enabled':True})
        self.assertIsNone(self.read())
    def test_private_startup_action_preserves_layout_and_is_absent_on_cooler_endpoint(self):
        import json
        from urllib.request import Request,urlopen
        from urllib.error import HTTPError
        from ryuostudio.server import create_server
        from ryuostudio.settings import SettingsStore
        class Sampler:
            def snapshot(self):return {}
        store=SettingsStore(Path(self.tmp.name)/'settings.json');store.save(0,store.snapshot()['settings']);before=store.path.read_bytes()
        servers=[create_server(Sampler(),store,self.tmp.name,startup=self.startup,read_only=readonly) for readonly in (False,True)]
        threads=[]
        for server in servers:
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();threads.append(thread)
        try:
            urls=['http://127.0.0.1:'+str(s.server_port) for s in servers]
            with urlopen(urls[0]+'/api/bootstrap') as response:token=json.load(response)['sessionToken']
            for url,status in ((urls[0],403),(urls[1],404)):
                with self.assertRaises(HTTPError) as error:urlopen(url+'/api/startup')
                self.assertEqual(error.exception.code,status)
            headers={'Content-Type':'application/json','Origin':urls[0],'X-Ryuo-Session':token}
            for url,status,selected in ((urls[1],405,headers),(urls[0],403,{'Content-Type':'application/json'})):
                with self.assertRaises(HTTPError) as error:urlopen(Request(url+'/api/startup',data=b'{"enabled":true}',headers=selected))
                self.assertEqual(error.exception.code,status)
            with urlopen(Request(urls[0]+'/api/startup',data=b'{"enabled":true}',headers=headers)) as response:self.assertTrue(json.load(response)['enabled'])
            self.assertEqual(store.path.read_bytes(),before)
        finally:
            for server in servers:server.shutdown();server.server_close()
            for thread in threads:thread.join(timeout=2)

class ParentSignalTests(unittest.TestCase):
    def test_resume_signal_is_delivered_and_eof_still_shuts_down_owned_bridge(self):
        from io import BytesIO
        from ryuostudio import __main__ as bridge
        watch=getattr(bridge,'watch_parent',None)
        self.assertIsNotNone(watch,'Native parent resume signals are not handled')
        calls=[];stop=threading.Event()
        watch(BytesIO(b'R?R'),stop,lambda:calls.append('shutdown'),lambda:calls.append('resume'))
        self.assertEqual(calls,['resume','resume','shutdown']);self.assertTrue(stop.is_set())
