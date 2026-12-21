import importlib.util
import json
from pathlib import Path
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import build_opener, ProxyHandler, Request

spec = importlib.util.spec_from_file_location('preview_server', Path(__file__).with_name('serve.py'))
preview = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preview)


class PreviewBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.server = preview.create_server(0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f'http://127.0.0.1:{self.server.server_port}/'
        self.opener = build_opener(ProxyHandler({}))

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def test_sample_is_explicit_and_assets_are_allowlisted(self):
        with self.opener.open(self.url + 'api/preview') as response:
            data = json.load(response)
        self.assertEqual(data['mode'], 'sample')
        self.assertEqual(len(data['snapshot']['gpuSnapshot']['pins']), 6)
        for name in ('index.html', 'app.mjs', 'shared/live-model.js'):
            with self.opener.open(self.url + name) as response:
                self.assertEqual(response.status, 200)
        with self.assertRaises(HTTPError) as caught:
            self.opener.open(self.url + '../ui/studio.js')
        self.assertEqual(caught.exception.code, 404)

    def test_no_production_settings_or_mutation_api(self):
        for name in ('api/settings', 'api/bootstrap', 'api/export', 'serve.py'):
            with self.assertRaises(HTTPError) as caught:
                self.opener.open(self.url + name)
            self.assertEqual(caught.exception.code, 404)
        with self.assertRaises(HTTPError) as caught:
            self.opener.open(Request(self.url + 'api/settings', data=b'{}', method='POST'))
        self.assertEqual(caught.exception.code, 405)

    def test_offline_live_source_does_not_substitute_sample_readings(self):
        server = preview.create_server(0, source_port=self.server.server_port)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with self.opener.open(f'http://127.0.0.1:{server.server_port}/api/preview') as response:
                data = json.load(response)
            self.assertEqual(data, {'mode': 'unavailable', 'snapshot': None})
        finally:
            server.shutdown()
            server.server_close()
            thread.join()


if __name__ == '__main__':
    unittest.main()
