"""The device can read only explicitly catalogued media, with bounded ranges."""
import hashlib,json,sys,tempfile,threading,unittest
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
from ryuostudio.backgrounds import BackgroundLibrary,package_files
from ryuostudio.server import create_server
from ryuostudio.settings import SettingsStore

class BackgroundTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.media=self.root/'backgrounds';self.media.mkdir();self.data=b'webm-test-bytes'*100
  self.digest=hashlib.sha256(self.data).hexdigest();self.name='valve-portal.webm';(self.media/self.name).write_bytes(self.data)
  self.entry=dict(scene='valve-portal',file=self.name,sha256=self.digest,bytes=len(self.data),width=2240,height=1080,fps=30,durationSeconds=12)
  self.write_manifest();self.library=BackgroundLibrary(self.media)
  class Sampler:
   def snapshot(self):return {'status':'LIVE'}
  self.server=create_server(Sampler(),SettingsStore(self.root/'settings.json'),self.root,read_only=True,backgrounds=self.library)
  self.worker=threading.Thread(target=self.server.serve_forever,daemon=True);self.worker.start();self.base=f'http://127.0.0.1:{self.server.server_port}'
  self.url='/api/backgrounds/'+self.digest+'.webm'
 def write_manifest(self):
  (self.media/'manifest.json').write_text(json.dumps(dict(format='ryuo-background-library',version=1,clips=[self.entry])))
 def tearDown(self):self.server.shutdown();self.server.server_close();self.worker.join();self.tmp.cleanup()
 def get(self,path,**kw):return urlopen(Request(self.base+path,**kw),timeout=3)
 def test_manifest_and_full_file(self):
  with self.get('/api/backgrounds') as r:m=json.load(r)
  self.assertEqual(m['clips'][0]['scene'],'valve-portal');self.assertEqual(m['clips'][0]['url'],self.url)
  self.assertNotIn('file',m['clips'][0])
  with self.get(self.url) as r:self.assertEqual(r.read(),self.data);self.assertEqual(r.headers['Content-Type'],'video/webm')
 def test_ranges_head_and_suffix(self):
  for value,start,end in [('bytes=5-17',5,17),('bytes=30-',30,len(self.data)-1),('bytes=-8',len(self.data)-8,len(self.data)-1)]:
   with self.get(self.url,headers={'Range':value}) as r:
    self.assertEqual(r.status,206);self.assertEqual(r.read(),self.data[start:end+1]);self.assertEqual(r.headers['Content-Range'],f'bytes {start}-{end}/{len(self.data)}')
  with self.get(self.url,method='HEAD') as r:self.assertEqual(r.read(),b'');self.assertEqual(int(r.headers['Content-Length']),len(self.data))
 def test_bad_ranges_and_paths(self):
  for value in ['bytes=0-1,2-3','bytes=-0','bytes=99999-','bytes=5-3','items=0-8','bytes='+('9'*200)+'-']:
   with self.assertRaises(HTTPError) as c:self.get(self.url,headers={'Range':value})
   self.assertEqual(c.exception.code,416)
  for path in ['/api/backgrounds/../settings.json','/api/backgrounds/'+self.digest+'.webm?x=1','/api/backgrounds/%2e%2e','/api/bootstrap','/api/backgrounds/'+('0'*64)+'.webm']:
   with self.assertRaises(HTTPError) as c:self.get(path)
   self.assertEqual(c.exception.code,404)
 def test_writes_stay_disabled(self):
  with self.assertRaises(HTTPError) as c:self.get('/api/backgrounds',method='POST',data=b'{}')
  self.assertEqual(c.exception.code,405)
 def test_tampered_or_replaced_files_are_unavailable(self):
  (self.media/self.name).write_bytes(b'x'*len(self.data))
  with self.assertRaises(HTTPError) as c:self.get(self.url)
  self.assertEqual(c.exception.code,404)
  self.assertEqual(BackgroundLibrary(self.media).manifest()['clips'],[])
 def test_bad_catalog_is_a_normal_fallback(self):
  for patch in [dict(file='../secret.webm'),dict(bytes=True),dict(scene='../../x'),dict(sha256='x'),dict(fps=121),dict(durationSeconds=10000)]:
   self.entry.update(patch);self.write_manifest();self.assertEqual(BackgroundLibrary(self.media).manifest()['clips'],[])
 def test_missing_catalog_is_a_normal_fallback(self):self.assertEqual(BackgroundLibrary(self.root/'absent').manifest()['clips'],[])
 def test_packaging_uses_only_validated_media(self):
  (self.media/'unrelated-secret.txt').write_text('do not package')
  self.assertEqual({p.name for p in package_files(self.media)},{'manifest.json',self.name})
  (self.media/self.name).write_bytes(b'changed')
  with self.assertRaises(ValueError):package_files(self.media)
 def test_python310_does_not_need_hashlib_file_digest(self):
  with patch.object(hashlib,'file_digest',None,create=True):
   library=BackgroundLibrary(self.media);self.assertEqual(len(library.manifest()['clips']),1)
   with library.open(self.url)[0] as stream:self.assertEqual(stream.read(),self.data)
 def test_malformed_catalog_root_is_a_normal_fallback(self):
  for value in [None,[],7,'catalog',True]:
   (self.media/'manifest.json').write_text(json.dumps(value))
   self.assertEqual(BackgroundLibrary(self.media).manifest()['clips'],[])
 def test_stream_limit_covers_file_open_and_hashing(self):
  for _ in range(4):self.library.slots.acquire()
  try:
   with patch.object(self.library,'open',wraps=self.library.open) as opened:
    with self.assertRaises(HTTPError) as c:self.get(self.url)
    self.assertEqual(c.exception.code,503);opened.assert_not_called()
  finally:
   for _ in range(4):self.library.slots.release()
 def test_stream_permits_return_after_errors_and_head(self):
  with self.get(self.url,method='HEAD') as r:self.assertEqual(r.status,200)
  for path,headers in [(self.url,{'Range':'broken'}),('/api/backgrounds/unknown.webm',{})]:
   with self.assertRaises(HTTPError):self.get(path,headers=headers)
  acquired=[]
  try:
   for _ in range(4):acquired.append(self.library.slots.acquire(timeout=.5))
   self.assertTrue(all(acquired))
  finally:
   for value in acquired:
    if value:self.library.slots.release()

if __name__=='__main__':unittest.main()
