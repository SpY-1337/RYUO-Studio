import copy, hashlib, importlib.util, json, tempfile, unittest
from pathlib import Path

ART=Path(__file__).resolve().parents[1]/'studio/artwork'

class CharacterArtworkTests(unittest.TestCase):
 def setUp(self):
  self.assertTrue((ART/'characters.py').exists(), 'Original-character build contract is not implemented')
  spec=importlib.util.spec_from_file_location('character_artwork', ART/'characters.py')
  self.api=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.api)
 def test_recipes_cover_each_installed_valve_title_once(self):
  rows=self.api.load_recipes(ART/'characters.json')
  self.assertEqual({r['appId'] for r in rows},{10,20,30,40,50,60,70,80,100,130,220,240,280,300,320,340,360,380,400,420,440,500,550,570,620,730,1902490})
  self.assertEqual(len(rows),27)
 def test_unsafe_or_duplicate_recipe_inputs_fail_before_import(self):
  rows=self.api.load_recipes(ART/'characters.json')
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'recipes.json'
   for change in ('../outside.mdl','/absolute.mdl','models/../../other.mdl','C:/other.mdl','models\\other.mdl'):
    bad=copy.deepcopy(rows);bad[0]['model']=change;p.write_text(json.dumps(bad))
    with self.assertRaises(ValueError):self.api.load_recipes(p)
   p.write_text(json.dumps(rows+[rows[0]]))
   with self.assertRaises(ValueError):self.api.load_recipes(p)
   p.write_text(json.dumps(rows[:-1]))
   with self.assertRaises(ValueError):self.api.load_recipes(p)
 def test_provenance_hashes_actual_bytes_and_missing_source_fails(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'model.mdl';p.write_bytes(b'abc')
   result=self.api.source_record(p)
   self.assertEqual(result['sha256'],'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad')
   self.assertEqual(result['bytes'],3)
   with self.assertRaises(FileNotFoundError):self.api.source_record(Path(d)/'absent.mdl')
 def test_render_report_rejects_missing_geometry_textures_and_wrong_output(self):
  good=dict(appId=70,slug='half-life',character='Gordon Freeman',triangles=100,texturedMaterials=2,motion='native',animation='idle',width=2240,height=1080,fps=30,durationSeconds=12,sources=[dict(path='models/player/gordon/gordon.mdl',sha256='a'*64,bytes=100)])
  self.assertEqual(self.api.validate_render(good),good)
  for patch in [dict(triangles=0),dict(texturedMaterials=0),dict(width=1920),dict(fps=24),dict(sources=[]),dict(motion='native',animation=None),dict(motion='placeholder')]:
   with self.assertRaises(ValueError):self.api.validate_render({**good,**patch})

if __name__=='__main__':unittest.main()
