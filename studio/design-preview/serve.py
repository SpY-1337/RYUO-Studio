"""Local, read-only design preview. Deliberately has no device/settings writer."""
from argparse import ArgumentParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import mimetypes
import time
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler, Request

ROOT = Path(__file__).resolve().parent
SHARED = ROOT.parent / 'ui'
ASSETS = {name: ROOT / name for name in ('index.html', 'studio.css', 'app.mjs', 'layout-model.mjs', 'fold-renderer.mjs')}
ASSETS.update({'shared/' + name: SHARED / name for name in ('live-model.js', 'weather-model.js', 'weather-effects.js')})
ASSETS['favicon.svg'] = SHARED / 'favicon.svg'


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def sample_snapshot():
    currents = [.82, .86, .88, .90, .86, .88]
    return {'studioSchemaVersion': 1, 'bridgeAgeMs': 0, 'storageAgeMs': 0,
            'gpuSnapshot': {'schemaVersion': 1, 'status': 'LIVE', 'pinSourceOk': True, 'sequence': 1,
                            'sourceAgeMs': 0, 'pins': [{'pin': i + 1, 'currentA': v, 'voltageV': 12.03,
                                                       'peakA': v + .6} for i, v in enumerate(currents)],
                            'gpu': {'name': 'Sample GPU', 'temperatureC': 52, 'powerW': 61, 'utilizationPercent': 8,
                                    'fans': [{'fan': 1, 'rpm': 0, 'percent': 0}, {'fan': 2, 'rpm': 0, 'percent': 0}]},
                            'imbalance': {'state': 'LOW_LOAD', 'meanA': sum(currents) / 6, 'spreadA': .08,
                                          'maxDeviationPct': None, 'worstPin': 1}},
            'system': {'status': 'LIVE', 'sourceAgeMs': 0, 'cpu': {'packageTemperatureC': 57},
                       'motherboard': {'temperatureC': 28}, 'fans': [{'name': 'Water Pump+ 1', 'rpm': 3146}]},
            'storage': [{'id': 'C:', 'totalBytes': 8000000000000, 'usedBytes': 3200000000000,
                         'freeBytes': 4800000000000}],
            'weather': {'schemaVersion': 1, 'status': 'LIVE', 'ageMs': 0, 'observedAtMs': time.time() * 1000,
                        'location': {'name': 'Bromsgrove', 'region': 'England', 'country': 'United Kingdom',
                                     'latitude': 52.365839, 'longitude': -2.063775, 'timezone': 'Europe/London'},
                        'data': {'temperatureC': 8, 'feelsLikeC': 3, 'highC': 9, 'lowC': 3,
                                 'humidityPct': 82, 'windKph': 27, 'weatherCode': 3, 'isDay': False}}}


def create_server(port=0, source_port=None):
    if source_port is not None and (type(source_port) is not int or not 1024 <= source_port <= 65535 or source_port == 8765):
        raise ValueError('Use a verified Studio read-only device port')
    opener = build_opener(ProxyHandler({}), NoRedirect())
    source_url = f'http://127.0.0.1:{source_port}/api/snapshot' if source_port else None

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(3)

        def log_message(self, fmt, *args):
            pass

        def respond(self, code, data, content_type='application/json; charset=utf-8'):
            if not isinstance(data, bytes):
                data = json.dumps(data, allow_nan=False).encode('utf-8')
            self.send_response(code)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers()
            try:
                self.wfile.write(data)
            except OSError:
                pass

        def do_GET(self):
            if self.headers.get('Host') != '127.0.0.1:' + str(self.server.server_port):
                return self.respond(403, {'error': 'Untrusted Host'})
            path = urlsplit(self.path).path
            if path == '/api/preview':
                if source_url is None:
                    return self.respond(200, {'mode': 'sample', 'snapshot': sample_snapshot()})
                try:
                    started = time.monotonic()
                    with opener.open(Request(source_url, headers={'Accept': 'application/json'}), timeout=1.5) as response:
                        raw = response.read(262145)
                        if len(raw) > 262144:
                            raise ValueError('Sensor response too large')
                        data = json.loads(raw)
                    if not isinstance(data, dict) or data.get('studioSchemaVersion') != 1:
                        raise ValueError('Unsupported sensor response')
                    # Existing freshness validation is performed by the shared browser model.
                    transit_ms = (time.monotonic() - started) * 1000
                    if isinstance(data.get('bridgeAgeMs'), (int, float)):
                        data['bridgeAgeMs'] += transit_ms
                    if isinstance(data.get('system'), dict) and isinstance(data['system'].get('sourceAgeMs'), (int, float)):
                        data['system']['sourceAgeMs'] += transit_ms
                    if isinstance(data.get('storageAgeMs'), (int, float)):
                        data['storageAgeMs'] += transit_ms
                    if isinstance(data.get('weather'), dict) and isinstance(data['weather'].get('ageMs'), (int, float)):
                        data['weather']['ageMs'] += transit_ms
                    allowed = {'studioSchemaVersion', 'bridgeAgeMs', 'gpuSnapshot', 'system', 'storageAgeMs', 'storage', 'weather'}
                    clean = {key: value for key, value in data.items() if key in allowed}
                    if isinstance(clean.get('gpuSnapshot'), dict):
                        clean['gpuSnapshot'] = {k: v for k, v in clean['gpuSnapshot'].items()
                                                if k in {'schemaVersion', 'status', 'pinSourceOk', 'sequence', 'sourceAgeMs', 'pins', 'gpu', 'imbalance', 'diagnosticConfig'}}
                    return self.respond(200, {'mode': 'live', 'snapshot': clean})
                except (OSError, URLError, ValueError, TypeError):
                    return self.respond(200, {'mode': 'unavailable', 'snapshot': None})
            name = 'index.html' if path == '/' else path.removeprefix('/')
            target = ASSETS.get(name)
            if target is None or target.is_symlink():
                return self.respond(404, {'error': 'Not found'})
            try:
                data = target.read_bytes()
            except OSError:
                return self.respond(404, {'error': 'Not found'})
            kind = 'text/javascript' if target.suffix in ('.js', '.mjs') else mimetypes.guess_type(name)[0] or 'application/octet-stream'
            return self.respond(200, data, kind + '; charset=utf-8')

        def do_POST(self):
            self.close_connection = True
            self.respond(405, {'error': 'Preview has no write API'})

        do_PUT = do_DELETE = do_PATCH = do_POST

    return ThreadingHTTPServer(('127.0.0.1', port), Handler)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=63308)
    parser.add_argument('--source-port', type=int)
    args = parser.parse_args()
    server = create_server(args.port, args.source_port)
    print(json.dumps({'url': f'http://127.0.0.1:{server.server_port}/', 'mode': 'live-read-only' if args.source_port else 'sample',
                      'pid': __import__('os').getpid()}), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
