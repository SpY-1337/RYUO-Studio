import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
from ryuostudio.linux_launcher import state_directory,import_profile,endpoints
from ryuostudio.settings import DEFAULTS,SettingsStore


class LinuxLauncherTests(unittest.TestCase):
    def test_xdg_state_is_absolute_and_relative_environment_is_ignored(self):
        self.assertEqual(state_directory({'XDG_STATE_HOME':'/tmp/state'},'/home/owner'),Path('/tmp/state/ryuo-studio'))
        self.assertEqual(state_directory({'XDG_STATE_HOME':'relative'},'/home/owner'),Path('/home/owner/.local/state/ryuo-studio'))
    def test_profile_import_preserves_confirmed_preferences_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/'profile.json';destination=root/'state/settings.json';settings=copy.deepcopy(DEFAULTS);settings.update(front=60,bend=22,angle=56,pitch=30,brightness=85,calibrationConfirmed=True)
            source.write_text(json.dumps(dict(format='ryuo-studio',version=1,revision=25,settings=settings)),encoding='utf-8');import_profile(destination,source)
            self.assertEqual(SettingsStore(destination).snapshot()['settings'],settings)
            before=destination.read_bytes()
            with self.assertRaises(ValueError):import_profile(destination,source)
            self.assertEqual(destination.read_bytes(),before)
    def test_endpoint_identity_does_not_allow_redirects_or_private_device_surface(self):
        good=dict(pid=123,url='http://127.0.0.1:5000/',deviceUrl='http://127.0.0.1:5001/',deviceReadOnly=True)
        self.assertEqual(endpoints(good,123),good)
        for patch in ({'pid':124},{'deviceReadOnly':False},{'deviceUrl':good['url']},{'deviceUrl':'http://127.0.0.1:8765/'},{'url':'http://example.com:5000/'},{'url':'http://127.0.0.1:5000/?token=bad'}):
            with self.subTest(patch=patch),self.assertRaises(ValueError):endpoints(dict(good,**patch),123)


if __name__=='__main__':unittest.main()
