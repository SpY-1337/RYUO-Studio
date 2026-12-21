"""The interactive capture helper must never operate against installed Studio."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


class PreviewGuardTests(unittest.TestCase):
    def test_live_service_is_rejected_before_browser_launch_even_without_seed(self):
        path=Path(__file__).resolve().parents[1]/'studio/widget-preview/capture.py'
        spec=importlib.util.spec_from_file_location('widget_capture_guard',path)
        capture=importlib.util.module_from_spec(spec);spec.loader.exec_module(capture)
        from io import BytesIO
        with tempfile.TemporaryDirectory(prefix='ryuo-preview-guard-') as folder:
            with patch.object(capture.opener,'open',return_value=BytesIO(json.dumps({'previewOnly':False}).encode())),patch.object(capture.subprocess,'Popen') as launch:
                with self.assertRaisesRegex(ValueError,'live Studio'):
                    capture.capture('http://127.0.0.1:45678/',Path(folder),Path('unused-browser'))
                launch.assert_not_called()
            for url in ['https://127.0.0.1:45678/','http://localhost:45678/','http://127.0.0.1:45678/api/bootstrap','http://127.0.0.1:45678@invalid.example/']:
                with self.subTest(url=url),self.assertRaises(ValueError):
                    capture.capture(url,Path(folder),Path('unused-browser'))
