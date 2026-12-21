import copy
import json
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
from ryuostudio.settings import DEFAULTS,ENUMS,validate
from ryuostudio.games import GameEngine,GameStore


class ValveSceneTests(unittest.TestCase):
    def test_catalog_and_host_scenes_agree_without_changing_default_geometry(self):
        root=Path(__file__).resolve().parents[1]
        scenes=json.loads((root/'studio/ui/valve-scenes.json').read_text(encoding='utf-8'))['scenes']
        self.assertEqual(set(scenes),{s for s in ENUMS['scene'] if s.startswith('valve-')})
        baseline=copy.deepcopy(DEFAULTS)
        for scene in scenes:
            settings=copy.deepcopy(baseline);settings['scene']=scene;result=validate(settings)
            for key in ('brightness','front','bend','fold','widgets','layout','weather'):self.assertEqual(result[key],baseline[key])
        self.assertEqual(DEFAULTS,baseline)


if __name__=='__main__':unittest.main()
