import importlib.util,json,tempfile,unittest
from pathlib import Path
FILE=Path(__file__).resolve().parents[1]/'studio/artwork/character_build_state.py'

class BuildStateTests(unittest.TestCase):
 def setUp(self):
  self.assertTrue(FILE.exists(),'Verified artwork completion state is not implemented')
  spec=importlib.util.spec_from_file_location('character_build_state',FILE);self.api=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.api);self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.source=self.root/'model.mdl';self.source.write_bytes(b'original model');self.out=self.root/'game';self.out.mkdir();(self.out/'movie.webm').write_bytes(b'encoded movie');(self.out/'preview.png').write_bytes(b'preview');(self.out/'provenance.json').write_text('{}')
 def tearDown(self):
  if hasattr(self,'tmp'):self.tmp.cleanup()
 def signature(self,recipe=None,calibration=None):return self.api.fingerprint(recipe or {'model':'real.mdl'},[self.source],calibration or {'front':60})
 def test_existence_is_insufficient_and_changed_movie_is_not_resumed(self):
  signature=self.signature();self.assertFalse(self.api.completed(self.out,signature));self.api.record_completion(self.out,signature,[self.source]);self.assertTrue(self.api.completed(self.out,signature));(self.out/'movie.webm').write_bytes(b'');self.assertFalse(self.api.completed(self.out,signature))
 def test_recipe_source_or_calibration_changes_invalidate_completion(self):
  original=self.signature();self.api.record_completion(self.out,original,[self.source]);self.assertFalse(self.api.completed(self.out,self.signature(recipe={'model':'another.mdl'})));self.assertFalse(self.api.completed(self.out,self.signature(calibration={'front':65})));self.source.write_bytes(b'changed asset');self.assertNotEqual(original,self.signature())
 def test_intermediate_locations_are_new_for_every_rebuild(self):
  a=self.api.new_workspace(self.out);b=self.api.new_workspace(self.out);self.assertNotEqual(a,b);self.assertTrue(a.is_relative_to(self.out));self.assertTrue(b.is_relative_to(self.out))
 def test_empty_movie_cannot_be_marked_complete(self):
  (self.out/'movie.webm').write_bytes(b'')
  with self.assertRaises(ValueError):self.api.record_completion(self.out,self.signature(),[self.source])
 def test_missing_texture_placeholder_is_rejected(self):
  with self.assertRaises(ValueError):self.api.require_original_textures(['body.vtf','missing_normal'])
  self.api.require_original_textures(['body.vtf','normal.vtf'])
 def test_nested_mount_provenance_names_the_actual_vpk(self):
  from types import SimpleNamespace
  archive=self.root/'parent_textures_dir.vpk';archive.write_bytes(b'archive index')
  leaf=SimpleNamespace(filepath=archive,_owner_cache={})
  group=SimpleNamespace(filepath=self.root/'gameinfo.txt',_owner_cache={'materials/body.vtf':leaf})
  manager=SimpleNamespace(_owner_cache={'materials/body.vtf':group})
  location,container=self.api.source_location(manager,'materials/body.vtf')
  self.assertEqual(location,str(archive.resolve())+'!/materials/body.vtf');self.assertEqual(container,str(archive.resolve()))
 def test_malformed_completion_is_a_rebuild_not_a_crash(self):
  for value in (None,[],{'format':'ryuo-character-completion','version':1,'fingerprint':self.signature(),'outputs':[]}):
   (self.out/'completion.json').write_text(json.dumps(value));self.assertFalse(self.api.completed(self.out,self.signature()))

if __name__=='__main__':unittest.main()
