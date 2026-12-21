"""Compatible per-title movies without extra profiles or Android scene names."""
import hashlib,json,sys,tempfile,threading,unittest
from pathlib import Path
from urllib.request import urlopen
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
from ryuostudio.backgrounds import BackgroundLibrary,package_files
from ryuostudio.games import GameEngine,GameStore
from ryuostudio.server import create_server
from ryuostudio.settings import SettingsStore

class CharacterRoutingTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.media=self.root/'media';self.media.mkdir();self.entries=[];self.hashes={}
  for slug,family,appid in [('portal','portal',400),('portal-2','portal',620),('aperture-desk-job','portal',1902490),('dota-2','dota',570),('half-life','half-life',70),('opposing-force','half-life',50),('blue-shift','half-life',130)]:
   data=('original-'+slug).encode();name='valve-'+slug;sha=hashlib.sha256(data).hexdigest();(self.media/(name+'.webm')).write_bytes(data)
   self.hashes[appid]=sha;self.entries.append(dict(scene=name,familyScene='valve-'+family,appId=appid,file=name+'.webm',sha256=sha,bytes=len(data),width=2240,height=1080,fps=30,durationSeconds=12))
  self.write()
 def tearDown(self):self.tmp.cleanup()
 def write(self):
  (self.media/'manifest.json').write_text(json.dumps(dict(format='ryuo-background-library',version=1,clips=self.entries)))
 def runtime(self,identifier='steam-620',family='valve-portal',source=None,status='ACTIVE'):
  return dict(mode='auto',status=status,active=dict(id=identifier,scene=family),matchedSourceGame=source)
 def clip(self,library,runtime,family='valve-portal'):
  return next(c for c in library.manifest(runtime)['clips'] if c['scene']==family)
 def test_defaults_expose_unique_compatible_families_but_package_every_physical_clip(self):
  library=BackgroundLibrary(self.media);clips=library.manifest()['clips']
  self.assertEqual({c['scene'] for c in clips},{'valve-portal','valve-dota','valve-half-life'})
  self.assertEqual(len(clips),3)
  self.assertEqual(len(package_files(self.media)),8)
 def test_dedicated_titles_within_one_family_choose_distinct_original_characters(self):
  library=BackgroundLibrary(self.media)
  for appid in (400,620,1902490):
   with self.subTest(appid=appid):
    clip=self.clip(library,self.runtime('steam-'+str(appid)))
    self.assertEqual(clip['sha256'],self.hashes[appid]);self.assertEqual(clip['scene'],'valve-portal')
 def test_shared_profile_folder_selects_expansion_and_unknown_metadata_uses_base(self):
  library=BackgroundLibrary(self.media)
  for source,appid in [('valve',70),('gearbox',50),('bshift',130),(None,70),('unknown',70)]:
   with self.subTest(source=source):
    clip=self.clip(library,self.runtime('steam-70','valve-half-life',source),'valve-half-life')
    self.assertEqual(clip['sha256'],self.hashes[appid])
 def test_user_family_override_and_inactive_state_are_respected(self):
  library=BackgroundLibrary(self.media)
  override=self.clip(library,self.runtime(family='valve-dota'),'valve-dota')
  self.assertEqual(override['sha256'],self.hashes[570])
  self.assertEqual(self.clip(library,self.runtime(status='STALE'))['sha256'],self.hashes[400])
 def test_unpaired_duplicate_and_invalid_variant_metadata_fails_closed(self):
  original=json.loads(json.dumps(self.entries))
  for change in ('missingFamily','missingApp','booleanApp','duplicateApp','unknownFamily'):
   with self.subTest(change=change):
    self.entries=json.loads(json.dumps(original))
    if change=='missingFamily':self.entries[0].pop('familyScene')
    elif change=='missingApp':self.entries[0].pop('appId')
    elif change=='booleanApp':self.entries[0]['appId']=True
    elif change=='duplicateApp':self.entries[1]['appId']=400
    else:self.entries[0]['familyScene']='valve-not-a-supported-family'
    self.write();self.assertEqual(BackgroundLibrary(self.media).manifest()['clips'],[])
 def test_legacy_family_only_catalog_is_unchanged(self):
  self.entries=[{k:v for k,v in self.entries[0].items() if k not in ('appId','familyScene')}];self.write()
  clips=BackgroundLibrary(self.media).manifest()['clips']
  self.assertEqual(len(clips),1);self.assertEqual(clips[0]['sha256'],self.hashes[400])
 def test_read_only_http_manifest_follows_real_engine_same_family_switches(self):
  store=GameStore(self.root/'games.json');profiles=[]
  for appid,process in ((620,'portal2.exe'),(1902490,'deskjob.exe')):
   profiles.append(dict(id='steam-'+str(appid),name=process,processes=[process],enabled=True,scene='valve-portal',accent='blue',layout=None))
  store.save(0,dict(enabled=True,profiles=profiles));tick=[0];engine=GameEngine(store,clock=lambda:tick[0],platform='windows')
  class Sampler:
   def snapshot(self):return dict(status='LIVE')
  server=create_server(Sampler(),SettingsStore(self.root/'settings.json'),self.root,read_only=True,games=engine,backgrounds=BackgroundLibrary(self.media))
  worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
  try:
   for appid,process,start in ((620,'portal2.exe',0),(1902490,'deskjob.exe',3)):
    for at in (start,start+2):tick[0]=at;engine.step([process])
    with urlopen(f'http://127.0.0.1:{server.server_port}/api/backgrounds',timeout=3) as response:catalog=json.load(response)
    clip=next(c for c in catalog['clips'] if c['scene']=='valve-portal')
    self.assertEqual(clip['sha256'],self.hashes[appid])
    with urlopen(f'http://127.0.0.1:{server.server_port}'+clip['url'],timeout=3) as response:
     self.assertEqual(hashlib.sha256(response.read()).hexdigest(),self.hashes[appid])
  finally:server.shutdown();server.server_close();worker.join()
 def test_desktop_preview_uses_selected_profile_without_changing_active_runtime(self):
  store=GameStore(self.root/'games.json');profiles=[]
  for appid,process in ((620,'portal2.exe'),(1902490,'deskjob.exe')):
   profiles.append(dict(id='steam-'+str(appid),name=process,processes=[process],enabled=True,scene='valve-portal',accent='blue',layout=None))
  store.save(0,dict(enabled=True,profiles=profiles));saved=store.path.read_bytes();tick=[0];engine=GameEngine(store,clock=lambda:tick[0],platform='windows')
  for at in (0,2):tick[0]=at;engine.step(['deskjob.exe'])
  class Sampler:
   def snapshot(self):return dict(status='LIVE')
  server=create_server(Sampler(),SettingsStore(self.root/'settings.json'),self.root,games=engine,backgrounds=BackgroundLibrary(self.media))
  worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
  try:
   for path,want in [('/api/backgrounds/preview?profile=steam-620&scene=valve-portal',620),('/api/backgrounds',1902490)]:
    with urlopen(f'http://127.0.0.1:{server.server_port}'+path,timeout=3) as response:catalog=json.load(response)
    self.assertEqual(next(c for c in catalog['clips'] if c['scene']=='valve-portal')['sha256'],self.hashes[want])
   self.assertEqual(engine.snapshot()['active']['id'],'steam-1902490');self.assertEqual(engine.mode,'auto');self.assertEqual(store.path.read_bytes(),saved)
   engine.set_mode('default')
   with urlopen(f'http://127.0.0.1:{server.server_port}/api/backgrounds/preview?profile=steam-620&scene=valve-portal',timeout=3) as response:catalog=json.load(response)
   self.assertEqual(next(c for c in catalog['clips'] if c['scene']=='valve-portal')['sha256'],self.hashes[620])
   self.assertEqual(engine.mode,'default');self.assertEqual(store.path.read_bytes(),saved)
   from urllib.error import HTTPError
   for query in ('profile=steam-620','profile=steam-620&scene=unknown','profile=../620&scene=valve-portal','profile=steam-620&scene=valve-portal&extra=1'):
    with self.assertRaises(HTTPError) as error:urlopen(f'http://127.0.0.1:{server.server_port}/api/backgrounds/preview?'+query,timeout=3)
    self.assertEqual(error.exception.code,400)
  finally:server.shutdown();server.server_close();worker.join()
 def test_preview_catalog_is_not_exposed_on_the_cooler_feed(self):
  from urllib.error import HTTPError
  class Sampler:
   def snapshot(self):return dict(status='LIVE')
  server=create_server(Sampler(),SettingsStore(self.root/'settings.json'),self.root,read_only=True,backgrounds=BackgroundLibrary(self.media))
  worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
  try:
   with self.assertRaises(HTTPError) as error:urlopen(f'http://127.0.0.1:{server.server_port}/api/backgrounds/preview?profile=steam-620&scene=valve-portal',timeout=3)
   self.assertEqual(error.exception.code,404)
  finally:server.shutdown();server.server_close();worker.join()

if __name__=='__main__':unittest.main()
