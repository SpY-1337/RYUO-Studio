import importlib.util,math,unittest
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'studio/artwork/character_motion.py'
s=importlib.util.spec_from_file_location('motion',p);motion=importlib.util.module_from_spec(s);s.loader.exec_module(motion)

class MotionTests(unittest.TestCase):
    def test_core_hovers_and_tilts_instead_of_only_rotating_a_static_portrait(self):
        samples=[motion.sample('portal-2',t/30) for t in range(360)]
        for key,span in [('x',.8),('y',.4),('z',.5),('yaw',.5),('pitch',.25),('blink',.8)]:
            self.assertGreater(max(s[key] for s in samples)-min(s[key] for s in samples),span,key)
    def test_humans_keep_feet_planted_and_articulate_head_and_arm(self):
        samples=[motion.sample('portal',t/30) for t in range(360)]
        self.assertTrue(all(s[k]==0 for s in samples for k in ('x','y','z','yaw','pitch','roll')))
        self.assertGreater(max(s['head'] for s in samples)-min(s['head'] for s in samples),.5)
        self.assertGreater(max(s['elbow'] for s in samples),.5)
    def test_actions_join_without_pose_or_velocity_jump(self):
        for slug in ('portal','portal-2','episode-two','dota-2'):
            for key,value in motion.sample(slug,0).items():
                self.assertAlmostEqual(value,motion.sample(slug,12)[key],places=8)
                dt=.0001;left=(value-motion.sample(slug,12-dt)[key])/dt;right=(motion.sample(slug,dt)[key]-value)/dt
                self.assertAlmostEqual(left,right,places=3,msg=slug+key)
        self.assertEqual(motion.native_frame(0,90),0);self.assertEqual(motion.native_frame(12,90),0)
