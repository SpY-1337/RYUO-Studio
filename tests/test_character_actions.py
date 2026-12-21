import importlib.util,json,math,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/'studio/artwork'
spec=importlib.util.spec_from_file_location('character_actions',ROOT/'character_actions.py');api=importlib.util.module_from_spec(spec);spec.loader.exec_module(api)

class ActionTests(unittest.TestCase):
 def test_opposing_teams_and_survivors_infected_are_in_the_scene_contract(self):
  rows={r['slug']:r for r in json.loads((ROOT/'characters.json').read_text())}
  for slug in ('counter-strike','condition-zero','counter-strike-source','counter-strike-2','team-fortress-2','day-of-defeat','day-of-defeat-source'):
   self.assertEqual({r['role'] for r in api.cast(rows[slug])},{'hero','opponent'})
  for slug in ('left-4-dead','left-4-dead-2'):
   self.assertEqual({r['role'] for r in api.cast(rows[slug])},{'hero','ally','infected'})
   self.assertEqual(len({r['model'] for r in api.cast(rows[slug])}),4)
  self.assertNotIn('cast',rows['portal-2'])
 def test_each_actor_moves_through_the_scene_and_gait_is_not_head_only(self):
  for index,role in enumerate(('hero','opponent','infected','ally')):
   values=[api.motion(n/30,index,role) for n in range(360)]
   self.assertGreater(max(v['hip'] for v in values)-min(v['hip'] for v in values),.8)
   self.assertGreater(max(v['knee'] for v in values),.5)
   self.assertGreater(max(v['x'] for v in values)-min(v['x'] for v in values),1)
   for key,value in api.motion(0,index,role).items():self.assertAlmostEqual(value,api.motion(12,index,role)[key])
 def test_actor_cycles_are_independent_and_actions_play_forward(self):
  self.assertNotEqual(api.action_phase(1,0),api.action_phase(1,1))
  self.assertLess(api.action_phase(.1),api.action_phase(.2))
  self.assertEqual(api.action_phase(0),api.action_phase(12))
 def test_bone_side_identifies_all_three_engine_conventions(self):
  for name in ('ValveBiped.Bip01_L_Thigh','Bip01 L Thigh','leg_l','left_arm'):self.assertEqual(api.side(name),'left')
  self.assertEqual(api.side('pelvis'),None)
