"""Studio tests exercise source freshness, real HTTP and durable user settings."""
from datetime import datetime
from pathlib import Path
import importlib
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'host'))

def state_body(stamp):
    return {'timestamp': stamp, 'cpu': {'temperature': 48, 'temperaturePackage': 59, 'load': 12, 'power': 63},
            'motherboard': {'temperature': 29, 'chipsetTemperature': 53},
            'fans': [{'name': 'CPU', 'value': 1089}, {'name': 'AIO Pump', 'value': 0}, {'name': 'Water Pump+ 1', 'value': 3146}],
            'memory': {'load': 46, 'temperature': 0}, 'disk': {'activity': 0, 'readSpeed': 123, 'temperature': 0}}

class StudioTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.sources = importlib.import_module('ryuostudio.sources')
        self.settings = importlib.import_module('ryuostudio.settings')
        self.server = importlib.import_module('ryuostudio.server')

    def tearDown(self):
        self.tmp.cleanup()

    def test_photo_calibration_geometry_and_side_guard(self):
        config=dict(self.settings.DEFAULTS,front=60,bend=22,angle=56,pitch=30)
        self.assertEqual(self.settings.validate(config),config)
        for patch_value in ({'front':76,'bend':22},{'pitch':True},{'pitch':float('nan')},{'pitch':46},{'bend':25},{'angle':76}):
            with self.subTest(patch=patch_value), self.assertRaises(ValueError):
                self.settings.validate(dict(config,**patch_value))

    def test_exact_legacy_disk_settings_and_recovery_migrate_without_overwrite(self):
        legacy=dict(self.settings.DEFAULTS,accent='blue',calibrationConfirmed=True)
        legacy.pop('pitch',None)
        legacy.pop('brightness',None)
        legacy.pop('weather',None)
        path=self.root/'settings.json'
        raw=json.dumps(dict(format='ryuo-studio',version=1,revision=4,settings=legacy)).encode()
        path.write_bytes(raw)
        draft=dict(format='ryuo-studio-draft',version=1,pending=True,revision=4,settings=legacy)
        (self.root/'close-draft.json').write_text(json.dumps(draft),encoding='utf-8')
        record=self.settings.SettingsStore(path).snapshot()
        self.assertIsNone(record['settingsError'])
        for migrated in (record['settings'],record['recoveryDraft']['settings']):
            self.assertEqual(migrated['pitch'],5)
            self.assertEqual(migrated['accent'],'blue')
            self.assertFalse(migrated['calibrationConfirmed'])
        self.assertEqual(path.read_bytes(),raw)
        with self.assertRaises(ValueError):self.settings.validate(legacy)
        broken=dict(legacy);broken.pop('angle')
        path.write_text(json.dumps(dict(format='ryuo-studio',version=1,revision=4,settings=broken)))
        self.assertIsNotNone(self.settings.SettingsStore(path).snapshot()['settingsError'])

    def test_elevation_edit_clears_saved_alignment(self):
        store=self.settings.SettingsStore(self.root/'settings.json')
        confirmed=dict(self.settings.DEFAULTS,calibrationConfirmed=True)
        first=store.save(0,confirmed)
        self.assertTrue(first['settings']['calibrationConfirmed'])
        moved=store.save(first['revision'],dict(first['settings'],pitch=30))
        self.assertFalse(moved['settings']['calibrationConfirmed'])

    def test_brightness_migration_keeps_confirmed_default_and_original_bytes(self):
        legacy=dict(self.settings.DEFAULTS,front=60,bend=22,angle=56,pitch=30,calibrationConfirmed=True);legacy.pop('brightness',None);legacy.pop('weather',None)
        path=self.root/'settings.json';raw=json.dumps(dict(format='ryuo-studio',version=1,revision=17,settings=legacy)).encode();path.write_bytes(raw)
        store=self.settings.SettingsStore(path);record=store.snapshot();self.assertIsNone(record['settingsError']);self.assertEqual(record['settings']['brightness'],85);self.assertTrue(record['settings']['calibrationConfirmed']);self.assertEqual(path.read_bytes(),raw)
        saved=store.save(17,dict(record['settings'],brightness=70));self.assertTrue(saved['settings']['calibrationConfirmed']);self.assertEqual(saved['settings']['front'],60)
        self.assertEqual(self.settings.SettingsStore(path).snapshot()['settings']['brightness'],70)

    def test_brightness_range_and_types_are_strict(self):
        for value in (True,0,101,4,20.5,'85'):
            with self.subTest(value=value),self.assertRaises(ValueError):self.settings.validate(dict(self.settings.DEFAULTS,brightness=value))
        self.assertEqual(self.settings.validate(dict(self.settings.DEFAULTS,brightness=5))['brightness'],5)

    def test_display_status_is_private_and_device_snapshot_stays_token_free(self):
        from types import SimpleNamespace
        store=self.settings.SettingsStore(self.root/'settings.json');sampler=self.sources.StudioSampler(log_path=self.root/'missing')
        display=SimpleNamespace(snapshot=lambda:dict(status='APPLIED',requestedPercent=85,settingsRevision=17,settingPercent=85,driverLevel=11,ageMs=1))
        link=SimpleNamespace(snapshot=lambda:dict(status='READY',error=None,ageMs=1))
        for read_only in (False,True):
            server=self.server.create_server(sampler,store,self.root,read_only=read_only,display=display,device_link=link)
            worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
            try:
                with urlopen('http://127.0.0.1:'+str(server.server_port)+'/api/snapshot') as f:data=json.load(f)
                self.assertEqual('display' in data,not read_only);self.assertNotIn('sessionToken',data)
                self.assertEqual('deviceLink' in data,not read_only)
                if not read_only:self.assertEqual(data['deviceLink']['status'],'READY')
            finally:server.shutdown();server.server_close();worker.join(2)

    def test_malformed_or_impossible_legacy_records_are_retained_as_errors(self):
        legacy=dict(self.settings.DEFAULTS);legacy.pop('pitch');legacy.pop('brightness');legacy.pop('weather')
        for change in ({'calibrationConfirmed':'yes'},{'bend':22},{'angle':56}):
            with self.subTest(change=change):
                raw=json.dumps(dict(format='ryuo-studio',version=1,revision=3,settings=dict(legacy,**change))).encode()
                path=self.root/'legacy.json';path.write_bytes(raw)
                store=self.settings.SettingsStore(path)
                self.assertIsNotNone(store.snapshot()['settingsError'])
                self.assertEqual(path.read_bytes(),raw)

    def log(self, body, now=10000):
        path = self.root / 'source.log'
        path.write_text('unrelated\n\tbody: '+json.dumps(body)+'\n', encoding='utf-8')
        os.utime(path, (now/1000, now/1000))
        return path

    def test_infohub_fresh_values_preserve_names_and_real_zero_fans(self):
        data = self.sources.read_infohub(self.log(state_body(9500)), now_ms=10000)
        self.assertEqual(data['status'], 'LIVE')
        self.assertEqual(data['cpu']['packageTemperatureC'], 59)
        self.assertEqual(data['motherboard']['temperatureC'], 29)
        self.assertEqual(data['fans'][1], {'name': 'AIO Pump', 'rpm': 0})
        self.assertEqual(data['fans'][2]['rpm'], 3146)
        self.assertIsNone(data['memory']['temperatureC'])
        self.assertIsNone(data['disk']['readBytesPerSecond'])

    def test_stock_usage_and_voltage_are_kept_without_conflating_load_or_gpu_identity(self):
        body=state_body(9500)
        body['cpu'].update(usage=13,load=19,voltage=1.355,speedAverage=3657)
        body['gpu']={'voltage':.92,'speed':1747}
        data=self.sources.read_infohub(self.log(body),now_ms=10000)
        self.assertEqual(data['cpu']['usagePercent'],13)
        self.assertEqual(data['cpu']['loadPercent'],19)
        self.assertEqual(data['cpu']['voltageV'],1.355)
        self.assertEqual(data['cpu']['speedMHz'],3657)
        self.assertNotIn('gpu',data)
        body['cpu'].update(usage=True,voltage=0)
        data=self.sources.read_infohub(self.log(body),now_ms=10000)
        self.assertIsNone(data['cpu']['usagePercent'])
        self.assertIsNone(data['cpu']['voltageV'])

    def test_infohub_frozen_file_future_clock_and_missing_file_clear_metrics(self):
        path = self.log(state_body(9500))
        for now, status in [(14000, 'STALE'), (1000, 'CLOCK_MISMATCH')]:
            data = self.sources.read_infohub(path, now_ms=now)
            self.assertEqual(data['status'], status)
            self.assertIsNone(data['cpu']['packageTemperatureC'])
            self.assertEqual(data['fans'], [])
        self.assertEqual(self.sources.read_infohub(self.root/'missing')['status'], 'UNAVAILABLE')

    def test_infohub_rejects_boolean_timestamp_and_invalid_numbers(self):
        body = state_body(9500); body['timestamp'] = True
        self.assertEqual(self.sources.read_infohub(self.log(body), now_ms=10000)['status'], 'UNAVAILABLE')
        body = state_body(9500); body['cpu']['temperaturePackage'] = True
        body['motherboard']['temperature'] = float('nan')
        data = self.sources.read_infohub(self.log(body), now_ms=10000)
        self.assertIsNone(data['cpu']['packageTemperatureC'])
        self.assertIsNone(data['motherboard']['temperatureC'])

    def test_settings_roundtrip_revision_conflict_and_geometry_confirmation(self):
        store = self.settings.SettingsStore(self.root/'settings.json')
        first = store.snapshot(); config = first['settings']
        self.assertEqual(config['fold'], 'right')
        config['calibrationConfirmed'] = True
        record = store.save(0, config)
        self.assertEqual(record['revision'], 1)
        self.assertTrue(record['settings']['calibrationConfirmed'])
        record['settings']['front'] = 70
        saved = store.save(1, record['settings'])
        self.assertFalse(saved['settings']['calibrationConfirmed'])
        with self.assertRaises(self.settings.RevisionConflict):
            store.save(1, config)
        reloaded = self.settings.SettingsStore(self.root/'settings.json').snapshot()
        self.assertEqual(reloaded['revision'], 2)
        self.assertEqual(reloaded['settings']['front'], 70)

    def test_invalid_settings_and_corrupt_file_do_not_overwrite_previous_bytes(self):
        path = self.root/'settings.json'; store = self.settings.SettingsStore(path)
        record = store.save(0, store.snapshot()['settings']); original = path.read_bytes()
        for key, value in [('front', True), ('front', 99), ('motion', float('nan')), ('scene', 'remote'), ('unexpected', 'x')]:
            candidate = dict(record['settings']); candidate[key] = value
            with self.assertRaises(ValueError): store.save(1, candidate)
            self.assertEqual(path.read_bytes(), original)
        path.write_text('{broken', encoding='utf-8')
        corrupt = self.settings.SettingsStore(path).snapshot()
        self.assertTrue(corrupt['settingsError'])
        self.assertEqual(path.read_text(), '{broken')

    def test_non_object_settings_file_is_recoverable_and_preserved(self):
        path=self.root/'settings.json'; path.write_text('[]',encoding='utf-8')
        record=self.settings.SettingsStore(path).snapshot()
        self.assertTrue(record['settingsError'])
        self.assertEqual(path.read_text(),'[]')

    def test_only_connection_refusal_allows_starting_an_owned_collector(self):
        self.assertTrue(self.sources.is_connection_refused(URLError(ConnectionRefusedError(10061, 'refused'))))
        self.assertFalse(self.sources.is_connection_refused(URLError(TimeoutError('slow'))))
        self.assertFalse(self.sources.is_connection_refused(HTTPError('http://127.0.0.1', 503, 'occupied', {}, None)))

    def test_bridge_cache_age_increases_and_failure_drops_the_old_gpu(self):
        tick = [1.0]
        sampler = self.sources.StudioSampler(log_path=self.root/'missing', clock=lambda: tick[0])
        upstream = {'schemaVersion': 1, 'status': 'LIVE', 'sourceAgeMs': 400, 'pins': [], 'gpu': {}, 'sequence': 1, 'sessionId':'session-a','collectorPid':123}
        sampler.publish_gpu(upstream, acquired_at=1.0)
        tick[0] = 2.2
        snap = sampler.snapshot()
        self.assertEqual(snap['gpuSnapshot']['sourceAgeMs'], 400)
        self.assertAlmostEqual(snap['bridgeAgeMs'], 1200, delta=1)
        sampler.publish_gpu(None, acquired_at=2.2, error='disconnected')
        self.assertIsNone(sampler.snapshot()['gpuSnapshot'])
        self.assertEqual(sampler.snapshot()['gpuError'], 'disconnected')

    def test_frozen_sequence_expires_across_replays_failures_and_older_frames(self):
        tick=[1.0]; sampler=self.sources.StudioSampler(clock=lambda:tick[0])
        frame={'schemaVersion':1,'status':'LIVE','sourceAgeMs':100,'pins':[],'gpu':{},'sequence':7,'sessionId':'session-a','collectorPid':123}
        sampler.publish_gpu(frame,1.0)
        tick[0]=5.0;sampler.publish_gpu(frame,5.0)
        data=sampler.snapshot();self.assertGreaterEqual(data['gpuSnapshot']['sourceAgeMs']+data['bridgeAgeMs'],4100)
        sampler.publish_gpu(None,5.0,error='temporary failure');tick[0]=6.0;sampler.publish_gpu(frame,6.0)
        data=sampler.snapshot();self.assertGreaterEqual(data['gpuSnapshot']['sourceAgeMs']+data['bridgeAgeMs'],5100)
        sampler.publish_gpu({**frame,'sequence':6},6.0);self.assertIsNone(sampler.snapshot()['gpuSnapshot'])
        tick[0]=7.0;sampler.publish_gpu({**frame,'sequence':8},7.0)
        self.assertLess(sampler.snapshot()['bridgeAgeMs'],100)

    def upstream(self, handler):
        server=ThreadingHTTPServer(('127.0.0.1',0),handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        self.addCleanup(lambda:(server.shutdown(),server.server_close(),thread.join(2)))
        return 'http://127.0.0.1:'+str(server.server_port)+'/api/snapshot'

    def test_redirect_is_an_occupied_endpoint_not_a_refused_original(self):
        class Redirect(BaseHTTPRequestHandler):
            def do_GET(inner):
                inner.send_response(302);inner.send_header('Location','http://127.0.0.1:1/');inner.end_headers()
            def log_message(self,*args):pass
        url=self.upstream(Redirect);sampler=self.sources.StudioSampler()
        with self.assertRaises(HTTPError) as error:sampler.opener.open(url,timeout=1)
        self.assertEqual(error.exception.code,302)
        self.assertFalse(self.sources.is_connection_refused(error.exception))

    def test_nonfinite_upstream_is_rejected_without_suppressing_healthy_host(self):
        class Nonfinite(BaseHTTPRequestHandler):
            def do_GET(inner):
                body=b'{"schemaVersion":1,"status":"LIVE","gpu":{"powerW":NaN}}'
                inner.send_response(200);inner.send_header('Content-Length',str(len(body)));inner.end_headers();inner.wfile.write(body)
            def log_message(self,*args):pass
        sampler=self.sources.StudioSampler(log_path=self.log(state_body(round(time.time()*1000)),now=round(time.time()*1000)),collector_url=self.upstream(Nonfinite))
        sampler.platform_sources=None  # Explicit Windows InfoHub fixture, including when tests run on Linux.
        sampler.collect_host_once();sampler.collect_gpu_once()
        data=sampler.snapshot();json.dumps(data,allow_nan=False)
        self.assertIsNone(data['gpuSnapshot']);self.assertEqual(data['system']['cpu']['packageTemperatureC'],59)

    def test_trickling_gpu_request_does_not_starve_host_acquisition(self):
        stop_stream=threading.Event();started=threading.Event()
        class Slow(BaseHTTPRequestHandler):
            def do_GET(inner):
                inner.send_response(200);inner.send_header('Content-Length','200');inner.end_headers();started.set()
                try:
                    while not stop_stream.wait(.1):inner.wfile.write(b' ');inner.wfile.flush()
                except OSError:pass
            def log_message(self,*args):pass
        now=round(time.time()*1000);sampler=self.sources.StudioSampler(log_path=self.log(state_body(now),now=now),collector_url=self.upstream(Slow))
        sampler.platform_sources=None  # Exercise the injected Windows feed on either test platform.
        stop=threading.Event();worker=threading.Thread(target=sampler.run,args=(stop,),daemon=True);worker.start()
        try:
            self.assertTrue(started.wait(1))
            deadline=time.monotonic()+1.5
            while sampler.snapshot()['system']['status']!='LIVE' and time.monotonic()<deadline:time.sleep(.02)
            self.assertEqual(sampler.snapshot()['system']['cpu']['packageTemperatureC'],59)
        finally:stop_stream.set();stop.set();worker.join(3)

    def test_corrupt_settings_are_backed_up_durably_before_replacement(self):
        path=self.root/'settings.json';raw=b'{broken original';path.write_bytes(raw)
        store=self.settings.SettingsStore(path);settings=store.snapshot()['settings'];settings['accent']='blue'
        store.save(0,settings)
        backups=list(self.root.glob('settings.corrupt-*.json'))
        self.assertEqual(len(backups),1);self.assertEqual(backups[0].read_bytes(),raw)

    def test_failed_backup_keeps_corrupt_settings_untouched(self):
        path=self.root/'settings.json';path.write_bytes(b'{broken')
        store=self.settings.SettingsStore(path)
        with patch('ryuostudio.settings.os.fsync',side_effect=OSError('disk failure')):
            with self.assertRaises(OSError):store.save(0,store.snapshot()['settings'])
        self.assertEqual(path.read_bytes(),b'{broken')

    def test_empty_infohub_object_is_not_a_live_source(self):
        body={'timestamp':9500,'cpu':{},'fans':[]}
        self.assertEqual(self.sources.read_infohub(self.log(body),now_ms=10000)['status'],'UNAVAILABLE')

    def test_pending_close_draft_can_be_restored_or_discarded_explicitly(self):
        path=self.root/'settings.json';store=self.settings.SettingsStore(path)
        original=store.save(0,store.snapshot()['settings']);draft=dict(original['settings']);draft['accent']='blue'
        recovery=self.root/'close-draft.json'
        recovery.write_text(json.dumps({'format':'ryuo-studio-draft','version':1,'pending':True,'revision':1,'settings':draft}))
        store=self.settings.SettingsStore(path);self.assertEqual(store.snapshot()['recoveryDraft']['settings']['accent'],'blue')
        restored=store.recover('restore',1);self.assertEqual(restored['settings']['accent'],'blue');self.assertIsNone(restored['recoveryDraft'])
        self.assertFalse(json.loads(recovery.read_text())['pending'])
        recovery.write_text(json.dumps({'format':'ryuo-studio-draft','version':1,'pending':True,'revision':2,'settings':{**draft,'accent':'amber'}}))
        store=self.settings.SettingsStore(path);previous=path.read_bytes();store.recover('discard',2)
        self.assertEqual(path.read_bytes(),previous)

    def test_stale_recovery_cannot_silently_overwrite_another_writer(self):
        path=self.root/'settings.json';store=self.settings.SettingsStore(path)
        first=store.save(0,store.snapshot()['settings'])
        draft={**first['settings'],'accent':'blue'}
        current=store.save(1,{**first['settings'],'brightness':72})
        recovery=self.root/'close-draft.json'
        recovery.write_text(json.dumps(dict(format='ryuo-studio-draft',version=1,pending=True,revision=1,settings=draft)))
        store=self.settings.SettingsStore(path);before=path.read_bytes();draft_before=recovery.read_bytes()
        with self.assertRaises(self.settings.RevisionConflict):store.recover('restore',current['revision'])
        self.assertEqual(path.read_bytes(),before);self.assertEqual(recovery.read_bytes(),draft_before)
        with self.assertRaises(self.settings.RevisionConflict):store.recover('replace',1)
        replacement=store.recover('replace',current['revision'])
        self.assertEqual(replacement['settings']['accent'],'blue');self.assertEqual(replacement['settings']['brightness'],85)
        self.assertIsNone(replacement['recoveryDraft'])

    def start_server(self, read_only=False):
        assets = self.root/'assets'; assets.mkdir(); (assets/'index.html').write_text('<title>Studio</title>')
        store = self.settings.SettingsStore(self.root/'settings.json')
        sampler = self.sources.StudioSampler(log_path=self.root/'missing')
        server = self.server.create_server(sampler, store, assets, port=0, **({'read_only':True} if read_only else {}))
        thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
        self.addCleanup(lambda: (server.shutdown(), server.server_close(), thread.join(2)))
        return f'http://127.0.0.1:{server.server_port}', store

    def test_device_listener_exposes_only_two_token_free_reads(self):
        root,store=self.start_server(read_only=True)
        for path in ('/api/snapshot','/api/export'):
            with urlopen(root+path,timeout=2) as response:
                payload=response.read();self.assertNotIn(b'sessionToken',payload)
        original=store.snapshot()
        for path in ('/','/index.html','/api/bootstrap','/api/settings','/api/recovery','/api/export?x=1'):
            with self.subTest(path=path),self.assertRaises(HTTPError) as error:urlopen(root+path,timeout=2)
            self.assertEqual(error.exception.code,404)
        for method in ('POST','PUT','PATCH','DELETE'):
            with self.subTest(method=method),self.assertRaises(HTTPError) as error:
                urlopen(Request(root+'/api/settings',data=b'{}',method=method),timeout=2)
            self.assertEqual(error.exception.code,405)
        with self.assertRaises(HTTPError) as error:urlopen(Request(root+'/api/snapshot',headers={'Host':'untrusted.example'}),timeout=2)
        self.assertEqual(error.exception.code,403);self.assertEqual(store.snapshot(),original)

    def test_actual_http_read_and_settings_origin_token_and_revision_boundary(self):
        root, store = self.start_server()
        with urlopen(root+'/api/bootstrap') as response:
            bootstrap = json.load(response); self.assertIn('no-store', response.headers['Cache-Control'])
        with urlopen(root+'/api/snapshot') as response:
            data = json.load(response); self.assertEqual(data['studioSchemaVersion'], 1)
            self.assertIsNone(data['gpuSnapshot'])
        payload = json.dumps({'revision': 0, 'settings': bootstrap['settings']}).encode()
        def post(headers): return urlopen(Request(root+'/api/settings', data=payload, headers=headers, method='POST'), timeout=2)
        valid = {'Content-Type': 'application/json', 'Origin': root, 'X-Ryuo-Session': bootstrap['sessionToken']}
        for headers in [{}, {**valid, 'Origin': 'http://untrusted.example'}, {**valid, 'X-Ryuo-Session': 'bad'}]:
            with self.assertRaises(HTTPError) as error: post(headers)
            self.assertEqual(error.exception.code, 403)
        with post(valid) as response: self.assertEqual(json.load(response)['revision'], 1)
        with self.assertRaises(HTTPError) as error: post(valid)
        self.assertEqual(error.exception.code, 409)
        with urlopen(root+'/api/export') as response:
            self.assertIn('attachment', response.headers['Content-Disposition'])
            self.assertEqual(json.load(response)['format'], 'ryuo-studio')

    def test_actual_http_rejects_untrusted_hosts_paths_methods_and_oversized_bodies(self):
        root, _store = self.start_server()
        for suffix in ['/../settings.json', '/%2e%2e/settings.json', '/host/sources.py', '/api/flash']:
            with self.assertRaises(HTTPError) as error: urlopen(root+suffix, timeout=2)
            self.assertEqual(error.exception.code, 404)
        with self.assertRaises(HTTPError) as error:
            urlopen(Request(root+'/', headers={'Host':'untrusted.example'}), timeout=2)
        self.assertEqual(error.exception.code, 403)
        with urlopen(root+'/api/bootstrap') as response: b=json.load(response)
        with self.assertRaises(HTTPError) as error:
            urlopen(Request(root+'/api/settings', data=b' '*65537, headers={'Content-Type':'application/json','Origin':root,'X-Ryuo-Session':b['sessionToken']}, method='POST'), timeout=2)
        self.assertEqual(error.exception.code, 413)
        with self.assertRaises(HTTPError) as error:
            urlopen(Request(root+'/api/settings', method='DELETE'), timeout=2)
        self.assertEqual(error.exception.code, 405)

if __name__ == '__main__': unittest.main()
