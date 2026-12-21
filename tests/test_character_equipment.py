import copy,importlib.util,json,tempfile,unittest
from pathlib import Path
ART=Path(__file__).resolve().parents[1]/'studio/artwork'
spec=importlib.util.spec_from_file_location('equipped_contract',ART/'characters.py');api=importlib.util.module_from_spec(spec);spec.loader.exec_module(api)

class EquipmentTests(unittest.TestCase):
 def test_combatants_have_original_equipment_and_infected_stay_unarmed(self):
  rows=api.load_recipes(ART/'characters.json')
  for row in rows:
   for actor in row.get('cast',[]):
    if actor['role']=='infected':self.assertNotIn('weapon',actor)
    elif row['appId'] not in api.UNARMED:self.assertTrue(actor.get('weapon'))
  bad=copy.deepcopy(rows);bad[0]['cast'][0].pop('weapon')
  with tempfile.TemporaryDirectory() as folder:
   path=Path(folder)/'recipes.json';path.write_text(json.dumps(bad))
   with self.assertRaisesRegex(ValueError,'original equipment'):api.load_recipes(path)
 def test_presence_contact_visibility_and_loop_are_all_required(self):
  actor=dict(name='Survivor',weapon='models/weapons/rifle.mdl',grip='two-hand');recipe=dict(cast=[actor])
  prop=dict(asset=actor['weapon'],visibleMeshes=['original rifle'],maximumHandJointToSurfaceMetres={'right':.02,'left':.04},samples=73,loopMatrixError=0,visibilitySamples=[dict(frame=n,visiblePixels=250) for n in (0,90,180,270,359)])
  report=dict(sources=[dict(path='archive.vpk!/'+actor['weapon'])],castEvidence=[dict(name='Survivor',equipment=prop)])
  self.assertEqual(api.validate_equipment(recipe,report),report)
  for patch in (dict(asset='models/other.mdl'),dict(visibleMeshes=[]),dict(maximumHandJointToSurfaceMetres={'right':.01}),dict(maximumHandJointToSurfaceMetres={'right':.02,'left':.8}),dict(samples=2),dict(loopMatrixError=.1),dict(visibilitySamples=[]),dict(visibilitySamples=[dict(visiblePixels=0)]*5)):
   bad=copy.deepcopy(report);bad['castEvidence'][0]['equipment'].update(patch)
   with self.assertRaises(ValueError):api.validate_equipment(recipe,bad)
  bad=copy.deepcopy(report);bad['sources']=[dict(path='unrelated.mdl')]
  with self.assertRaisesRegex(ValueError,'provenance'):api.validate_equipment(recipe,bad)

if __name__=='__main__':unittest.main()
