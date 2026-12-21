"""Production Studio interface with illustrative telemetry and temporary preferences only.

No collector, ADB, hardware reader, profile detector or installed settings writer is created.
"""
from argparse import ArgumentParser
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
SOFTWARE = ROOT.parents[1]
sys.path.insert(0, str(SOFTWARE / 'host'))
from ryuostudio.server import create_server
from ryuostudio.settings import DEFAULTS, SettingsStore, validate

spec = importlib.util.spec_from_file_location('widget_design_samples', ROOT.parent / 'design-preview' / 'serve.py')
samples = importlib.util.module_from_spec(spec)
spec.loader.exec_module(samples)


class IllustrativeSampler:
    def snapshot(self):
        packet = samples.sample_snapshot()
        packet['capabilities'] = dict(platform='windows', simulated=True, simulationKind='illustration')
        packet['system']['cpu'].update(temperatureC=49, packageTemperatureC=60, loadPercent=19,
                                      usagePercent=13, voltageV=1.355, powerW=96, speedMHz=3657)
        packet['system']['motherboard']['chipsetTemperatureC'] = 52
        packet['system']['memory'] = dict(loadPercent=31, temperatureC=None)
        packet['system']['disk'] = dict(activityPercent=0, temperatureC=None)
        packet['system']['fans'] = [dict(name='CPU', rpm=1125), dict(name='AIO Pump', rpm=0),
                                    dict(name='Water Pump+ 1', rpm=3146)]
        return packet


def create_preview(folder, initial=None, port=0):
    settings = copy.deepcopy(initial or DEFAULTS)
    validate(settings)
    path = Path(folder) / 'settings.json'
    path.write_text(json.dumps(dict(format='ryuo-studio', version=1, revision=0, settings=settings)), encoding='utf-8')
    server = create_server(IllustrativeSampler(), SettingsStore(path), SOFTWARE / 'studio' / 'ui',
                           port=port, preview_only=True)
    parent = server.RequestHandlerClass

    class Handler(parent):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if not self.trusted():
                return self.respond(403, {'error': 'Untrusted Host'})
            route = urlsplit(self.path).path
            files = {'/styles': ('styles.html', 'text/html'), '/styles.mjs': ('styles.mjs', 'text/javascript'),
                     '/styles.css': ('styles.css', 'text/css')}
            if route in files:
                name, kind = files[route]
                return self.respond(200, (ROOT / name).read_bytes(), kind + '; charset=utf-8')
            return super().do_GET()

    server.RequestHandlerClass = Handler
    return server


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--settings', type=Path, help='Read an owner settings record; its file is never written.')
    parser.add_argument('--port', type=int, default=0)
    parser.add_argument('--ready', type=Path)
    args = parser.parse_args()
    initial = json.loads(args.settings.read_text(encoding='utf-8'))['settings'] if args.settings else None
    with tempfile.TemporaryDirectory(prefix='ryuo-widget-preview-') as folder:
        server = create_preview(folder, initial, args.port)
        address = f'http://127.0.0.1:{server.server_port}'
        ready = dict(url=address + '/', styles=address + '/styles', previewOnly=True,
                     sensorData='illustrative', installedPreferencesWriter=False, deviceWriter=False)
        if args.ready:
            args.ready.write_text(json.dumps(ready, indent=2), encoding='utf-8')
        print(json.dumps(ready), flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
