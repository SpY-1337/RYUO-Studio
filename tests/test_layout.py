import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'host'))


class LayoutContractTests(unittest.TestCase):
    def test_grouped_pin_styles_are_strict_and_do_not_store_individual_channel_settings(self):
        from ryuostudio.layout import validate_layout, PIN_STYLES
        panel = dict(id='gpu-pins', type='pin-group', title='GPU connector', style='thermal',
                     x=420, y=280, w=820, h=481, textScale=100)
        for style in PIN_STYLES:
            layout = dict(version=1, mode='custom', widgets=[dict(panel, style=style)])
            self.assertEqual(validate_layout(layout), layout)
        for patch in ({'style': 'unknown'}, {'style': None}, {'style': True}, {'pin': 1}, {'legacy': {}}, {'w': 539}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                validate_layout(dict(version=1, mode='custom', widgets=[dict(panel, **patch)]))

    def test_default_and_custom_round_trip(self):
        from ryuostudio.layout import default_layout, validate_layout
        self.assertEqual(default_layout(), {'version': 1, 'mode': 'default', 'widgets': []})
        layout = {'version': 1, 'mode': 'custom', 'widgets': [dict(id='pin-1', type='pin', title='Pin 1', pin=1,
                  x=1500, y=287, w=275, h=161, textScale=100)]}
        self.assertEqual(validate_layout(layout), layout)  # A bend crossing is allowed.
        checked = validate_layout(layout)
        checked['widgets'][0]['x'] = 0
        self.assertEqual(layout['widgets'][0]['x'], 1500)

    def test_bad_layouts_are_rejected(self):
        from ryuostudio.layout import default_layout, validate_layout
        good = dict(id='pin-1', type='pin', title='Pin 1', pin=1, x=50, y=100, w=275, h=161, textScale=100)
        cases = [None, {}, dict(default_layout(), version=True), dict(default_layout(), unknown=1),
                 dict(default_layout(), widgets=[good]), dict(version=1, mode='custom', widgets=[good] * 41)]
        for patch in ({'x': True}, {'x': float('nan')}, {'x': -1}, {'x': 2200}, {'h': 10000}, {'pin': 7},
                      {'w': 149}, {'textScale': 161}, {'type': 'shell'}, {'id': '../bad'}, {'title': 'bad\nlabel'}, {'extra': 1}):
            cases.append(dict(version=1, mode='custom', widgets=[dict(good, **patch)]))
        cases += [dict(version=1, mode='custom', widgets=[good, good]),
                  dict(version=1, mode='custom', widgets=[{k: v for k, v in good.items() if k != 'pin'}])]
        for case in cases:
            with self.subTest(case=case), self.assertRaises(ValueError):
                validate_layout(case)

    def test_pre_layout_settings_migrate_without_touching_original_file(self):
        from ryuostudio.layout import default_layout
        from ryuostudio.settings import DEFAULTS, SettingsStore, validate
        settings = copy.deepcopy(DEFAULTS)
        settings.pop('layout')
        settings.update(front=60, bend=22, angle=56, pitch=30, fold='right', calibrationConfirmed=True, brightness=85)
        raw = json.dumps(dict(format='ryuo-studio', version=1, revision=25, settings=settings)).encode()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'settings.json'
            path.write_bytes(raw)
            store = SettingsStore(path)
            record = store.snapshot()
            self.assertIsNone(record['settingsError'])
            self.assertEqual(path.read_bytes(), raw)
            self.assertEqual(record['revision'], 25)
            self.assertEqual(record['settings']['layout'], default_layout())
            for key, value in settings.items():
                self.assertEqual(record['settings'][key], value)
            with self.assertRaises(ValueError):
                validate(settings)  # Only disk reads migrate; API writes stay strict.

    def test_custom_layout_save_reopen_keeps_calibration_and_brightness(self):
        from ryuostudio.settings import DEFAULTS, SettingsStore
        settings = copy.deepcopy(DEFAULTS)
        settings.update(front=60, bend=22, angle=56, pitch=30, calibrationConfirmed=True, brightness=85)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'settings.json'
            store = SettingsStore(path)
            first = store.save(0, settings)
            initial = store.save(1, dict(first['settings'], calibrationConfirmed=True))
            custom = copy.deepcopy(initial['settings'])
            custom['layout'] = {'version': 1, 'mode': 'custom', 'widgets': []}
            saved = store.save(2, custom)
            self.assertTrue(saved['settings']['calibrationConfirmed'])
            reopened = SettingsStore(path).snapshot()
            self.assertEqual(reopened['settings'], custom)
            self.assertEqual(reopened['settings']['brightness'], 85)


if __name__ == '__main__':
    unittest.main()
