from pathlib import Path
import json
import socket
import sys
import tempfile
import threading
import time
import unittest
from urllib.request import Request,urlopen
from urllib.error import HTTPError

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))

class Games:
    app=730
    identifier=None;matched=None
    def snapshot(self):return dict(mode='auto',status='ACTIVE',active={'id':self.identifier or 'steam-'+str(self.app)},matchedProcess=self.matched or {730:'cs2.exe',570:'dota2.exe'}.get(self.app,'other.exe'))

def payload(app=730,stamp=1800000000):
    return dict(provider=dict(appid=app,timestamp=stamp,steamid='76561198000000000'),
                player=dict(steamid='76561198000000000',name='PRIVATE PLAYER',state=dict(health=83,armor=64),match_stats=dict(kills=7,deaths=2,assists=3)),
                map=dict(name='de_dust2',round=4),auth=dict(token='test-token'))

class StatisticsTests(unittest.TestCase):
    def test_custom_profile_ids_route_from_detected_game_and_spoofed_steam_ids_do_not(self):
        self.source.receive(payload());self.games.identifier='game-user-created'
        self.assertEqual(self.source.snapshot()['status'],'LIVE');self.assertEqual(self.source.snapshot()['appId'],730)
        self.games.identifier='steam-730';self.games.matched='other.exe'
        self.assertEqual(self.source.snapshot()['status'],'UNSUPPORTED');self.assertEqual(self.source.snapshot()['rows'],[])

    def test_huge_hud_integer_is_ignored_without_crashing_authenticated_http(self):
        self.source.start();raw=payload();raw['player']['state']['health']=10**400
        with urlopen(Request(self.source.url,data=json.dumps(raw).encode(),headers={'Content-Type':'application/json'}),timeout=2) as response:self.assertEqual(response.status,200)
        self.assertNotIn('HEALTH',[row['label'] for row in self.source.snapshot()['rows']])
        raw['provider']['timestamp']=10**400
        with self.assertRaises(HTTPError) as error:urlopen(Request(self.source.url,data=json.dumps(raw).encode(),headers={'Content-Type':'application/json'}),timeout=2)
        self.assertEqual(error.exception.code,400)

    def setUp(self):
        from ryuostudio.game_statistics import GameStatistics
        self.tmp=tempfile.TemporaryDirectory();self.now=[10.];self.wall=[1800000000.];self.games=Games()
        self.source=GameStatistics(Path(self.tmp.name),self.games,clock=lambda:self.now[0],wall=lambda:self.wall[0],port=0,token='test-token')
    def tearDown(self):self.source.close();self.tmp.cleanup()

    def test_real_http_authenticates_then_sanitizes_and_ages_independently_of_polling(self):
        self.source.start();url=self.source.url
        raw=payload();raw['auth']['token']='wrong'
        with self.assertRaises(HTTPError) as error:urlopen(Request(url,data=json.dumps(raw).encode(),headers={'Content-Type':'application/json'}),timeout=2)
        self.assertEqual(error.exception.code,403);self.assertEqual(self.source.snapshot()['status'],'WAITING')
        raw['auth']['token']='test-token'
        with urlopen(Request(url,data=json.dumps(raw).encode(),headers={'Content-Type':'application/json'}),timeout=2) as response:self.assertEqual(response.status,200)
        snapshot=self.source.snapshot();self.assertEqual(snapshot['status'],'LIVE');self.assertEqual(snapshot['rows'][0],{'label':'HEALTH','value':'83','unit':'HP'})
        public=json.dumps(snapshot);self.assertNotIn('76561198',public);self.assertNotIn('PRIVATE PLAYER',public);self.assertNotIn('test-token',public)
        self.now[0]+=4;self.assertEqual(self.source.snapshot()['status'],'STALE');self.assertEqual(self.source.snapshot()['rows'],[])
        # Replaying the same provider second cannot renew freshness.
        self.source.receive(payload());self.assertEqual(self.source.snapshot()['status'],'STALE')

    def test_other_game_out_of_order_nonfinite_and_spectator_data_never_become_live(self):
        raw=payload();raw['provider']['appid']=999
        with self.assertRaises(ValueError):self.source.receive(raw)
        raw=payload();raw['player']['steamid']='another-player';self.source.receive(raw)
        self.assertEqual(self.source.snapshot()['rows'],[])
        self.source.receive(payload());self.now[0]+=1;self.wall[0]+=1
        with self.assertRaises(ValueError):self.source.receive(payload(stamp=1799999999))
        self.games.app=570;self.assertEqual(self.source.snapshot()['status'],'WAITING')
        self.games.app=440;self.assertEqual(self.source.snapshot()['status'],'UNSUPPORTED')

    def test_dota_flat_player_hero_stats_and_disable_clear_previous_data(self):
        self.games.app=570;raw=payload(570);raw['player'].update(kills=3,deaths=1,assists=4,gold=921,last_hits=22)
        raw['hero']=dict(name='npc_dota_hero_axe',level=8,health=802,max_health=1200,mana=94)
        self.source.receive(raw);snapshot=self.source.snapshot()
        self.assertEqual(snapshot['status'],'LIVE');self.assertEqual(snapshot['subtitle'],'Axe')
        self.assertIn({'label':'K / D / A','value':'3 / 1 / 4','unit':''},snapshot['rows'])
        self.source.set_enabled(False);self.assertEqual(self.source.snapshot()['status'],'DISABLED');self.assertEqual(self.source.snapshot()['rows'],[])
        self.source.set_enabled(True);self.assertEqual(self.source.snapshot()['status'],'WAITING')

    def test_configuration_is_owned_bounded_and_other_integrations_are_preserved(self):
        from ryuostudio.game_statistics import install_config
        root=Path(self.tmp.name)/'game';cfg=root/'game'/'csgo'/'cfg';cfg.mkdir(parents=True)
        foreign=cfg/'gamestate_integration_other.cfg';foreign.write_text('untouched')
        self.source.start();target=install_config(root,730,self.source.port,self.source.token,Path(self.tmp.name)/'backups')
        self.assertIn('/gsi',target.read_text());self.assertIn('"player_state"',target.read_text())
        self.assertEqual(foreign.read_text(),'untouched')
        install_config(root,730,self.source.port,'new-token',Path(self.tmp.name)/'backups')
        self.assertEqual(len(list((Path(self.tmp.name)/'backups').glob('*.cfg'))),1)
        target.write_text('foreign owner')
        with self.assertRaises(ValueError):install_config(root,730,self.source.port,'x',Path(self.tmp.name)/'backups')
        self.assertEqual(target.read_text(),'foreign owner')

    def test_cooler_feed_contains_sanitized_stats_but_no_setup_or_tokens(self):
        from ryuostudio.server import create_server
        from ryuostudio.settings import SettingsStore
        from ryuostudio.sources import StudioSampler
        self.source.receive(payload())
        server=create_server(StudioSampler(),SettingsStore(Path(self.tmp.name)/'settings.json'),Path(self.tmp.name),read_only=True,games=self.games,statistics=self.source)
        worker=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':.05});worker.start()
        url=f'http://127.0.0.1:{server.server_port}'
        try:
            with urlopen(url+'/api/snapshot',timeout=2) as response:frame=json.load(response)
            self.assertEqual(frame['gameStatistics']['status'],'LIVE')
            self.assertNotIn('test-token',json.dumps(frame));self.assertNotIn('sessionToken',frame)
            with self.assertRaises(HTTPError) as error:urlopen(url+'/api/game-statistics',timeout=2)
            self.assertEqual(error.exception.code,404)
            with self.assertRaises(HTTPError) as error:urlopen(Request(url+'/api/game-statistics',data=b'{"enabled":false}',headers={'Content-Type':'application/json'}),timeout=2)
            self.assertEqual(error.exception.code,405);self.assertTrue(self.source.enabled)
        finally:server.shutdown();worker.join(timeout=2);server.server_close()

    def test_occupied_receiver_and_browser_origin_are_rejected_without_mutating_other_app(self):
        from ryuostudio.game_statistics import GameStatistics
        self.source.start()
        with tempfile.TemporaryDirectory() as folder:
            other=GameStatistics(Path(folder),self.games,port=self.source.port).start()
            try:self.assertIsNone(other.server);self.assertIsNotNone(other.error)
            finally:other.close()
        raw=payload()
        with self.assertRaises(HTTPError) as error:urlopen(Request(self.source.url,data=json.dumps(raw).encode(),headers={'Content-Type':'application/json','Origin':'http://example.com'}),timeout=2)
        self.assertEqual(error.exception.code,403);self.assertEqual(self.source.snapshot()['status'],'WAITING')

if __name__=='__main__':unittest.main()
