import importlib.util,json,tempfile,threading,unittest
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
FILE=Path(__file__).resolve().parents[1]/'studio/artwork/preview_gallery.py'

class CharacterPreviewTests(unittest.TestCase):
 def setUp(self):
  self.assertTrue(FILE.exists(),'Character review gallery server is not implemented')
  spec=importlib.util.spec_from_file_location('character_preview',FILE);self.api=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.api)
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);out=self.root/'portal';out.mkdir();(out/'movie.webm').write_bytes(b'0123456789');(out/'preview.png').write_bytes(b'image');(out/'cache').mkdir();(out/'cache'/'source.mdl').write_bytes(b'private original mesh')
  self.settings=dict(settings=dict(brightness=85,front=60,bend=22,angle=56,pitch=30,fold='right'))
  self.server=self.api.create_preview_server(self.root,self.settings,None);self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start();self.base=f'http://127.0.0.1:{self.server.server_port}'
 def tearDown(self):
  if hasattr(self,'server'):self.server.shutdown();self.server.server_close();self.thread.join();self.tmp.cleanup()
 def request(self,path,**kwargs):return urlopen(Request(self.base+path,**kwargs),timeout=3)
 def test_gallery_serves_candidate_movie_ranges_and_saved_settings(self):
  with self.request('/api/settings') as r:self.assertEqual(json.load(r),self.settings)
  with self.request('/media/portal/movie.webm',headers={'Range':'bytes=2-5'}) as r:self.assertEqual(r.status,206);self.assertEqual(r.read(),b'2345')
  with self.request('/media/portal/movie.webm',method='HEAD') as r:self.assertEqual(r.read(),b'');self.assertEqual(r.headers['Content-Length'],'10')
 def test_source_assets_and_arbitrary_paths_are_not_exposed(self):
  for path in ('/media/portal/cache/source.mdl','/media/../settings.json','/api/bootstrap','/media/no-such-game/movie.webm','/media/portal/movie.webm?x=1'):
   with self.assertRaises(HTTPError) as e:self.request(path)
   self.assertEqual(e.exception.code,404)
  with self.assertRaises(HTTPError) as e:self.request('/api/settings',method='POST',data=b'{}')
  self.assertEqual(e.exception.code,405)
 def test_unavailable_live_source_is_reported_without_sample_readings(self):
  with self.request('/api/snapshot') as r:payload=json.load(r)
  self.assertEqual(payload['status'],'UNAVAILABLE');self.assertNotIn('pins',payload)
 def test_non_loopback_telemetry_source_is_rejected(self):
  for source in ('https://example.com/api/snapshot','http://localhost:8765/api/snapshot','file:///C:/secret'):
   with self.assertRaises(ValueError):self.api.create_preview_server(self.root,self.settings,source)
 def test_new_completed_movie_revision_reaches_the_open_review_gallery(self):
  path=self.root/'portal/completion.json'
  for digest in ('a'*64,'b'*64):
   path.write_text(json.dumps(dict(outputs={'movie.webm':{'sha256':digest}})))
   with self.request('/api/catalog') as r:row=next(v for v in json.load(r)['titles'] if v['slug']=='portal')
   self.assertEqual(row['videoRevision'],digest)

if __name__=='__main__':unittest.main()
