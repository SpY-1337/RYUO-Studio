"""Weather contracts: location identity, freshness, migration and HTTP privacy."""
import copy
import importlib
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
import time
from http.client import IncompleteRead, BadStatusLine
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'host'))
from ryuostudio.settings import DEFAULTS, SettingsStore, validate
from ryuostudio.weather import WeatherSource, fetch_json, location_key

PLACE = dict(name='Westminster', region='England', country='United Kingdom',
             latitude=51.501, longitude=-0.142, timezone='Europe/London')


class Store:
    def __init__(self):
        self.record = dict(settings=copy.deepcopy(DEFAULTS), revision=19)
        self.record['settings'].update(side='weather', calibrationConfirmed=True)
        self.record['settings']['weather']['location'] = copy.deepcopy(PLACE)
    def snapshot(self):
        return copy.deepcopy(self.record)


class GameWeatherTests(unittest.TestCase):
    def test_game_weather_demand_and_saved_editor_share_forecast_without_mutating_default(self):
        from ryuostudio.games import GameStore,GameEngine
        weather_widget=dict(id='weather-test',type='weather',title='Local weather',x=1700,y=0,w=380,h=1080,textScale=100)
        for base_side,scene,layout in [('storage','weather',None),('storage','orbit',dict(version=1,mode='custom',widgets=[weather_widget])),('weather','orbit',dict(version=1,mode='custom',widgets=[]))]:
            with self.subTest(base=base_side,scene=scene),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);base=SettingsStore(root/'settings.json');cfg=copy.deepcopy(DEFAULTS);cfg['side']=base_side;cfg['weather']['location']=copy.deepcopy(PLACE);base.save(0,cfg);original=(root/'settings.json').read_bytes()
                profiles=GameStore(root/'game-profiles.json');profiles.save(0,dict(enabled=False,profiles=[dict(id='weather-game',name='Weather game',processes=[],enabled=True,scene=scene,accent='mint',layout=layout)]));engine=GameEngine(profiles)
                calls=[]
                def fetch(url):calls.append(url);return forecast()
                source=WeatherSource(base,fetch_json=fetch,clock=lambda:0,wall_clock=lambda:1800000000,appearance=engine.effective)
                engine.set_mode('weather-game');source.step();self.assertEqual(source.snapshot()['status'],'LIVE');self.assertEqual(len(calls),1)
                engine.set_mode('default');source.step();self.assertEqual(source.snapshot()['status'],'LIVE' if base_side=='weather' else 'OFF')
                self.assertEqual((root/'settings.json').read_bytes(),original)


def forecast(now=1800000000):
    return dict(timezone='Europe/London', current_units={
        'temperature_2m':'°C', 'apparent_temperature':'°C', 'relative_humidity_2m':'%',
        'weather_code':'wmo code', 'is_day':'', 'wind_speed_10m':'km/h'},
        current=dict(time=now-600, temperature_2m=8.3, apparent_temperature=6.7,
                     relative_humidity_2m=87, weather_code=3, is_day=1, wind_speed_10m=11.5),
        daily_units=dict(temperature_2m_max='°C',temperature_2m_min='°C'),
        daily=dict(temperature_2m_max=[9.8],temperature_2m_min=[4.2]))


class WeatherTests(unittest.TestCase):

    def test_custom_weather_widget_controls_source_independently_of_legacy_side(self):
        store=Store();store.record['settings']['side']='storage'
        store.record['settings']['layout']={'version':1,'mode':'custom','widgets':[dict(id='weather-1',type='weather',title='Weather',x=1400,y=0,w=380,h=810,textScale=100)]}
        source=WeatherSource(store)
        self.assertEqual(source.target()[0],'LOADING')
        store.record['settings']['layout']['widgets']=[]
        self.assertEqual(source.target()[0],'OFF')
        store.record['settings']['scene']='weather'
        self.assertEqual(source.target()[0],'LOADING')
    def setUp(self):
        self.store=Store();self.now=1800000000;self.mono=100;self.calls=[]
        def fetch(url):
            self.calls.append(url)
            return forecast(self.now)
        self.fetch=fetch
        self.source=WeatherSource(self.store,fetch_json=fetch,clock=lambda:self.mono,wall_clock=lambda:self.now)

    def test_valid_weather_and_refresh_interval(self):
        self.source.step();p=self.source.snapshot()
        self.assertEqual(p['status'],'LIVE');self.assertEqual(p['data']['temperatureC'],8.3)
        self.assertEqual(p['data']['weatherCode'],3);self.assertEqual(p['ageMs'],600000)
        self.assertEqual(p['locationKey'],location_key(PLACE))
        self.mono+=599;self.source.step();self.assertEqual(len(self.calls),1)
        self.mono+=1;self.source.step();self.assertEqual(len(self.calls),2)
        self.assertIn('timeformat=unixtime',self.calls[0]);self.assertIn('wind_speed_unit=kmh',self.calls[0])

    def test_unconfigured_or_hidden_weather_never_fetches(self):
        self.store.record['settings']['weather']['location']=None
        self.source.step();self.assertEqual(self.source.snapshot()['status'],'NOT_CONFIGURED')
        self.store.record['settings'].update(side='storage')
        self.source.step();self.assertEqual(self.source.snapshot()['status'],'OFF');self.assertEqual(self.calls,[])

    def test_future_old_missing_wrong_units_and_nonfinite_data_are_unavailable(self):
        variants=[]
        for time_value in (self.now+301,self.now-2701):
            data=forecast(self.now);data['current']['time']=time_value;variants.append(data)
        for key,value in [('temperature_2m',True),('wind_speed_10m',float('nan')),('relative_humidity_2m',101),('weather_code',999)]:
            data=forecast(self.now);data['current'][key]=value;variants.append(data)
        data=forecast(self.now);del data['current']['temperature_2m'];variants.append(data)
        data=forecast(self.now);data['current_units']['temperature_2m']='°F';variants.append(data)
        for data in variants:
            with self.subTest(data=data):
                source=WeatherSource(self.store,fetch_json=lambda _:data,clock=lambda:self.mono,wall_clock=lambda:self.now)
                source.step();self.assertEqual(source.snapshot()['status'],'UNAVAILABLE');self.assertIsNone(source.snapshot()['data'])

    def test_receipt_age_expires_without_refetch(self):
        self.source.step();self.mono+=2101
        p=self.source.snapshot();self.assertEqual(p['status'],'STALE');self.assertIsNone(p['data'])

    def test_malformed_nested_provider_objects_cannot_stop_the_weather_worker(self):
        for field in ('current','current_units','daily','daily_units'):
            data=forecast(self.now);data[field]=[]
            source=WeatherSource(self.store,fetch_json=lambda _:data,clock=lambda:self.mono,wall_clock=lambda:self.now)
            with self.subTest(field=field):
                source.step();self.assertEqual(source.snapshot()['status'],'UNAVAILABLE')

    def test_changed_location_during_fetch_cannot_publish_old_place(self):
        def change(_):
            self.store.record['settings']['weather']['location']=dict(PLACE,name='Elsewhere',latitude=53)
            return forecast(self.now)
        source=WeatherSource(self.store,fetch_json=change,clock=lambda:self.mono,wall_clock=lambda:self.now)
        source.step();self.assertEqual(source.snapshot()['status'],'LOADING');self.assertIsNone(source.snapshot()['data'])
        self.assertEqual(source.snapshot()['locationName'],'Elsewhere')

    def test_failure_clears_previous_data_and_retries_after_one_minute(self):
        self.source.step();self.mono+=600
        self.source.fetch=lambda _: (_ for _ in ()).throw(TimeoutError('network'))
        self.source.step();self.assertEqual(self.source.snapshot()['status'],'UNAVAILABLE');self.assertIsNone(self.source.snapshot()['data'])
        self.source.fetch=self.fetch;self.mono+=59;self.source.step();self.assertEqual(len(self.calls),1)
        self.mono+=1;self.source.step();self.assertEqual(self.source.snapshot()['status'],'LIVE')

    def test_explicit_refresh_does_not_change_settings(self):
        before=self.store.snapshot();self.source.step();self.source.refresh();self.source.step()
        self.assertEqual(len(self.calls),2);self.assertEqual(before,self.store.snapshot())

    def test_postcode_uses_postcodes_provider_and_city_is_not_auto_selected(self):
        def fetch(url):
            self.calls.append(url)
            if 'postcodes.io' in url:return {'status':200,'result':dict(latitude=51.501,longitude=-0.142,admin_district='Westminster',country='England')}
            return {'results':[dict(name='Paris',admin1='Ile-de-France',country='France',latitude=48.85,longitude=2.35,timezone='Europe/Paris'),dict(name='Paris',country='United States',latitude=33.66,longitude=-95.55,timezone='America/Chicago')]}
        source=WeatherSource(self.store,fetch_json=fetch,clock=lambda:self.mono,wall_clock=lambda:self.now)
        self.assertEqual(source.search('sw1a 1aa'),[PLACE]);self.assertIn('/postcodes/SW1A1AA',self.calls[-1])
        results=source.search('Paris');self.assertEqual(len(results),2);self.assertEqual(results[1]['country'],'United States')
        self.assertEqual(self.store.record['settings']['weather']['location'],PLACE)
        self.assertEqual(source.search('Paris'),results);self.assertEqual(len(self.calls),2)

    def test_lookup_rejects_empty_long_control_and_bad_coordinates(self):
        for query in ('x','a'*101,'London\n'):
            with self.subTest(query=query),self.assertRaises(ValueError):self.source.search(query)
        source=WeatherSource(self.store,fetch_json=lambda _:dict(results=[dict(PLACE,latitude=999)]))
        self.assertEqual(source.search('London'),[])

    def test_fixed_https_hosts_only(self):
        for url in ('http://api.open-meteo.com/v1/forecast','https://example.com/','https://api.open-meteo.com.evil.test/','https://api.open-meteo.com:1234/v1/forecast'):
            with self.subTest(url=url),self.assertRaises(ValueError):fetch_json(url)

    def test_incomplete_http_response_is_recoverable(self):
        for failure in (IncompleteRead(b'partial',100),BadStatusLine('bad response')):
            with self.subTest(failure=type(failure).__name__):
                def fail(_):raise failure
                source=WeatherSource(self.store,fetch_json=fail,clock=lambda:self.mono,wall_clock=lambda:self.now)
                source.step();self.assertEqual(source.snapshot()['status'],'UNAVAILABLE')
                source.fetch=self.fetch;self.mono+=60;source.step();self.assertEqual(source.snapshot()['status'],'LIVE')

    def test_slow_chunks_cannot_extend_the_total_request_deadline(self):
        finished=threading.Event()
        class SlowResponse:
            def __enter__(self):return self
            def __exit__(self,*args):finished.set()
            def read(self,*args):time.sleep(.3);return b'{}'
            def read1(self,*args):time.sleep(.025);return b' '
        class Opener:
            def open(self,*args,**kwargs):return SlowResponse()
        with patch('ryuostudio.weather.build_opener',return_value=Opener()):
            started=time.monotonic()
            with self.assertRaises(TimeoutError):fetch_json('https://api.open-meteo.com/v1/forecast',timeout=.05)
            self.assertLess(time.monotonic()-started,.25)
            self.assertTrue(finished.wait(.5))

    def test_previous_settings_and_pending_draft_migrate_without_clearing_confirmation(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'settings.json';legacy=copy.deepcopy(DEFAULTS);legacy.pop('weather')
            legacy.update(front=60,bend=22,angle=56,pitch=30,calibrationConfirmed=True)
            raw=json.dumps(dict(format='ryuo-studio',version=1,revision=19,settings=legacy)).encode();path.write_bytes(raw)
            (path.parent/'close-draft.json').write_text(json.dumps(dict(format='ryuo-studio-draft',version=1,pending=True,revision=19,settings=legacy)))
            result=SettingsStore(path).snapshot();self.assertIsNone(result['settingsError'])
            self.assertTrue(result['settings']['calibrationConfirmed']);self.assertIsNone(result['settings']['weather']['location'])
            self.assertEqual(result['recoveryDraft']['settings']['brightness'],85);self.assertEqual(path.read_bytes(),raw)
            new=copy.deepcopy(result['settings']);new['weather']['location']=PLACE
            saved=SettingsStore(path).save(19,new);self.assertTrue(saved['settings']['calibrationConfirmed'])

    def test_invalid_weather_settings_are_not_silently_normalized(self):
        for weather in ({},dict(location=None,units='kelvin',effects=True),dict(location=PLACE,units='celsius',effects=1),dict(location=dict(PLACE,latitude=True),units='celsius',effects=True)):
            settings=copy.deepcopy(DEFAULTS);settings['weather']=weather
            with self.subTest(weather=weather),self.assertRaises(ValueError):validate(settings)

    def test_http_weather_is_readable_but_lookup_and_refresh_are_private(self):
        from ryuostudio.server import create_server
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as folder:
            settings=SettingsStore(Path(folder)/'settings.json')
            for readonly in (False,True):
                server=create_server(SimpleNamespace(snapshot=lambda:{}),settings,folder,read_only=readonly,weather=self.source)
                worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start();base='http://127.0.0.1:'+str(server.server_port)
                try:
                    with urlopen(base+'/api/snapshot') as f:self.assertIn('weather',json.load(f))
                    with self.assertRaises(HTTPError) as error:urlopen(base+'/api/weather/locations?q=Paris')
                    self.assertEqual(error.exception.code,404 if readonly else 403)
                    if not readonly:
                        with urlopen(base+'/api/bootstrap') as f:token=json.load(f)['sessionToken']
                        with patch.object(self.source,'search',return_value=[PLACE]):
                            request=Request(base+'/api/weather/locations?q=SW1A%201AA',headers={'X-Ryuo-Session':token})
                            with urlopen(request) as f:self.assertEqual(json.load(f)['locations'],[PLACE])
                    request=Request(base+'/api/weather/refresh',data=b'{}',headers={'Content-Type':'application/json','Origin':base,'X-Ryuo-Session':token if not readonly else 'wrong'})
                    if readonly:
                        with self.assertRaises(HTTPError) as error:urlopen(request)
                        self.assertEqual(error.exception.code,405)
                    else:
                        with urlopen(request) as f:self.assertEqual(f.status,200)
                finally:server.shutdown();server.server_close();worker.join(2)
