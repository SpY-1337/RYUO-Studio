import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
from ryuostudio.settings import DEFAULTS,RevisionConflict


def profile(identifier='game-a',**changes):
    return dict(id=identifier,name='Game A',processes=['game.exe'],enabled=True,scene='crimson',accent='amber',layout=None,**changes)


class GameTests(unittest.TestCase):
    def test_personal_media_and_more_than_32_profiles_preserve_version1(self):
        profiles=[profile('personal-'+str(i),media='a'*64) for i in range(40)]
        self.configure(profiles)
        self.assertEqual(self.store.snapshot()['version'],1)
        self.engine.set_mode('personal-39')
        self.assertEqual(self.engine.snapshot()['active']['media'],'a'*64)
        from ryuostudio.games import GameStore
        self.assertEqual(len(GameStore(self.path).snapshot()['settings']['profiles']),40)
        for media in ('../file.webm','https://example.org/movie','f'*65):
            with self.assertRaises(ValueError):self.configure([profile(media=media)])
    def setUp(self):
        from ryuostudio.games import GameStore,GameEngine
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.path=self.root/'game-profiles.json'
        self.store=GameStore(self.path);self.tick=[0.0];self.engine=GameEngine(self.store,clock=lambda:self.tick[0],platform='windows')
    def tearDown(self):self.tmp.cleanup()
    def configure(self,profiles=None,enabled=True):
        return self.store.save(self.store.snapshot()['revision'],dict(enabled=enabled,profiles=profiles or [profile()]))
    def step(self,names,at):self.tick[0]=at;self.engine.step(names)
    def test_store_validates_exact_fields_and_preserves_original_on_revision_conflict(self):
        first=self.configure();raw=self.path.read_bytes();self.assertEqual(first['revision'],1)
        with self.assertRaises(RevisionConflict):self.store.save(0,first['settings'])
        self.assertEqual(self.path.read_bytes(),raw)
        for patch in ({'brightness':100},{'id':'auto'},{'id':'default'},{'processes':['game*']},{'processes':['C:/games/game.exe']},{'enabled':1},{'scene':'custom'},{'layout':{'version':1,'mode':'oops','widgets':[]}}):
            candidate=profile();candidate.update(patch)
            with self.subTest(patch=patch),self.assertRaises(ValueError):self.store.save(1,dict(enabled=True,profiles=[candidate]))
        self.assertEqual(self.path.read_bytes(),raw)
    def test_store_defaults_do_not_create_or_modify_the_base_layout(self):
        self.assertFalse(self.store.snapshot()['settings']['enabled']);self.assertFalse(self.path.exists())
        record=dict(format='ryuo-studio',version=1,revision=30,settings=copy.deepcopy(DEFAULTS))
        before=copy.deepcopy(record);self.configure();self.step(['GAME.EXE'],0);self.step(['GAME.EXE'],2)
        effective=self.engine.effective(record)
        self.assertEqual(effective['settings']['scene'],'crimson');self.assertEqual(record,before)
        for key in ('brightness','front','bend','angle','pitch','fold','calibrationConfirmed','weather','layout'):
            self.assertEqual(effective['settings'][key],before['settings'][key])
    def test_exact_name_debounce_priority_and_exit_grace(self):
        other=profile('game-b');other.update(name='Game B',processes=['other.exe'],scene='race')
        self.configure([profile(),other]);self.step(['not-game.exe','other.exe'],0)
        self.assertIsNone(self.engine.snapshot()['active'])
        self.step(['game.exe','other.exe'],1);self.step(['game.exe','other.exe'],3)
        self.assertEqual(self.engine.snapshot()['active']['id'],'game-a')
        for at in range(4,9):self.step([],at)
        self.assertEqual(self.engine.snapshot()['active']['id'],'game-a')
        self.step([],9);self.assertIsNone(self.engine.snapshot()['active'])
    def test_shared_profile_expansion_identity_debounces_and_holds_until_exit(self):
        half=profile('steam-70');half.update(processes=['hl.exe'],scene='valve-half-life',sourceGames=['valve','gearbox','bshift'])
        self.configure([half]);saved=self.path.read_bytes()
        def scan(folder,at):
            self.tick[0]=at;self.engine.step(['hl.exe'],source_games={'hl.exe':{folder}})
        scan('valve',0);scan('valve',2)
        self.assertEqual(self.engine.snapshot().get('matchedSourceGame'),'valve')
        scan('gearbox',3)
        self.assertEqual(self.engine.snapshot().get('matchedSourceGame'),'valve')
        scan('gearbox',5)
        self.assertEqual(self.engine.snapshot().get('matchedSourceGame'),'gearbox')
        for at in range(6,11):self.step([],at)
        self.assertEqual(self.engine.snapshot()['status'],'HOLDING')
        self.assertEqual(self.engine.snapshot().get('matchedSourceGame'),'gearbox')
        self.step([],11)
        self.assertIsNone(self.engine.snapshot()['active'])
        self.assertIsNone(self.engine.snapshot().get('matchedSourceGame'))
        self.assertEqual(self.path.read_bytes(),saved)
    def test_shared_profile_ambiguous_folders_do_not_invent_a_title(self):
        half=profile('steam-70');half.update(processes=['hl.exe'],sourceGames=['valve','bshift'])
        self.configure([half])
        for at in (0,2):
            self.tick[0]=at;self.engine.step(['hl.exe'],source_games={'hl.exe':{'valve','bshift'}})
        self.assertIsNotNone(self.engine.snapshot()['active'])
        self.assertIn('matchedSourceGame',self.engine.snapshot())
        self.assertIsNone(self.engine.snapshot()['matchedSourceGame'])
    def test_ambiguity_across_shared_engine_aliases_uses_no_arbitrary_expansion(self):
        half=profile('steam-220');half.update(processes=['hl2.exe','hl2_linux'],sourceGames=['hl2','episodic','ep2'],scene='valve-half-life2')
        self.configure([half])
        for names in (['hl2.exe','hl2_linux'],['hl2_linux','hl2.exe']):
            self.engine.set_mode('auto')
            for at in (0,2):
                self.tick[0]=at;self.engine.step(names,source_games={'hl2.exe':{'episodic'},'hl2_linux':{'ep2'}})
            self.assertIsNotNone(self.engine.snapshot()['active'])
            self.assertIsNone(self.engine.snapshot()['matchedSourceGame'])
    def test_source_identity_is_not_reused_for_manual_or_stale_profiles(self):
        half=profile('steam-70');half.update(processes=['hl.exe'],sourceGames=['valve','bshift'])
        self.configure([half])
        for at in (0,2):
            self.tick[0]=at;self.engine.step(['hl.exe'],source_games={'hl.exe':{'bshift'}})
        self.assertEqual(self.engine.snapshot().get('matchedSourceGame'),'bshift')
        self.tick[0]=8
        self.assertIsNone(self.engine.snapshot().get('matchedSourceGame'))
        self.engine.set_mode('steam-70')
        self.assertIsNone(self.engine.snapshot().get('matchedSourceGame'))
    def test_detection_errors_and_stale_scans_return_default(self):
        self.configure();self.step(['game.exe'],0);self.step(['game.exe'],2)
        self.tick[0]=7.1;self.assertIsNone(self.engine.snapshot()['active']);self.assertEqual(self.engine.snapshot()['status'],'STALE')
        self.tick[0]=8;self.engine.step(None,error='process list unavailable')
        self.assertEqual(self.engine.snapshot()['status'],'UNAVAILABLE');self.assertIsNone(self.engine.snapshot()['active'])
    def test_long_scan_gap_cannot_complete_entry_debounce(self):
        self.configure();self.step(['game.exe'],0);self.step(['game.exe'],10)
        self.assertIsNone(self.engine.snapshot()['active']);self.step(['game.exe'],12)
        self.assertEqual(self.engine.snapshot()['active']['id'],'game-a')
    def test_appearance_edits_keep_a_valid_active_match_and_new_rules_still_revalidate(self):
        self.configure();self.step(['game.exe'],0);self.step(['game.exe'],2)
        cfg=self.store.snapshot()['settings'];cfg['profiles'][0]['accent']='blue';self.store.save(1,cfg)
        active=self.engine.snapshot()['active'];self.assertIsNotNone(active);self.assertEqual(active['accent'],'blue')
        self.step(['game.exe'],3);self.assertEqual(self.engine.snapshot()['active']['id'],'game-a')
        cfg=self.store.snapshot()['settings'];cfg['profiles'][0]['processes']=['different.exe'];self.store.save(2,cfg)
        self.assertIsNone(self.engine.snapshot()['active'])
        self.step(['different.exe'],4);self.assertIsNone(self.engine.snapshot()['active']);self.step(['different.exe'],6)
        self.assertEqual(self.engine.snapshot()['active']['id'],'game-a')
    def test_disable_delete_and_manual_default_do_not_wait_for_exit(self):
        self.configure();self.engine.set_mode('game-a');self.assertEqual(self.engine.snapshot()['active']['id'],'game-a')
        self.engine.set_mode('default');self.assertIsNone(self.engine.snapshot()['active'])
        self.engine.set_mode('auto');self.step(['game.exe'],0);self.step(['game.exe'],2)
        self.configure(enabled=False);self.assertIsNone(self.engine.snapshot()['active'])
        self.configure(profiles=[profile('other')]);
        with self.assertRaises(ValueError):self.engine.set_mode('game-a')
    def test_shared_engine_selects_correct_folder_and_missing_identity_does_not_guess(self):
        half=profile('half-life');half.update(processes=['hl.exe'],sourceGames=['valve','gearbox','bshift'])
        counter=profile('counter-strike');counter.update(processes=['hl.exe','cstrike_win64.exe'],sourceGames=['cstrike','czero','czeror'])
        self.configure([half,counter])
        for at in (0,2):self.tick[0]=at;self.engine.step(['hl.exe'])
        self.assertIsNone(self.engine.snapshot()['active'])
        for at in (3,5):self.tick[0]=at;self.engine.step(['HL.EXE'],source_games={'hl.exe':{'cstrike'}})
        self.assertEqual(self.engine.snapshot()['active']['id'],'counter-strike')
        for at in (6,8):self.tick[0]=at;self.engine.step(['hl.exe'],source_games={'hl.exe':{'valve'}})
        self.assertEqual(self.engine.snapshot()['active']['id'],'half-life')
        cfg=self.store.snapshot()['settings'];cfg['profiles'][0]['sourceGames']=['gearbox'];self.store.save(1,cfg)
        self.assertIsNone(self.engine.snapshot()['active'])
    def test_dedicated_executable_and_legacy_shared_name_keep_exact_matching(self):
        modern=profile('source');modern.update(processes=['hl2.exe','cstrike_win64.exe'],sourceGames=['cstrike'])
        self.configure([modern])
        for at in (0,2):self.tick[0]=at;self.engine.step(['cstrike_win64.exe'])
        self.assertEqual(self.engine.snapshot()['active']['id'],'source')
        legacy=profile('legacy');legacy.update(processes=['hl2.exe'])
        self.configure([legacy,modern])
        for at in (3,5):self.tick[0]=at;self.engine.step(['hl2.exe'],source_games={'hl2.exe':{'cstrike'}})
        self.assertEqual(self.engine.snapshot()['active']['id'],'legacy')
    def test_folder_rules_reject_paths_duplicates_wrong_types_and_large_lists(self):
        for value in (['../cstrike'],['cstrike','cstrike'],['CSTRIKE'],'valve',[True],list('abcdefghi')):
            candidate=profile();candidate['sourceGames']=value
            with self.subTest(value=value),self.assertRaises(ValueError):self.configure([candidate])
    def run_three_scans(self):
        owner=self
        class Stop:
            count=0
            def is_set(self):return self.count>=3
            def wait(self,seconds):self.count+=1;owner.tick[0]+=2
        self.engine.run(Stop())
    def test_folder_resolver_failure_keeps_dedicated_matches_available(self):
        shared=profile('half-life');shared.update(processes=['hl.exe'],sourceGames=['valve'])
        dedicated=profile('dota');dedicated.update(processes=['dota2.exe'])
        self.configure([shared,dedicated]);self.engine.detector=lambda:['hl.exe','dota2.exe']
        def fail(names):raise TimeoutError('launch metadata unavailable')
        self.engine.source_resolver=fail;self.run_three_scans()
        self.assertEqual(self.engine.snapshot()['active']['id'],'dota')
        self.assertIsNone(self.engine.snapshot()['error'])
    def test_folder_resolver_runs_only_for_relevant_automatic_matches(self):
        shared=profile('half-life');shared.update(processes=['hl.exe'],sourceGames=['valve'])
        for enabled,mode,names in ((False,'auto',['hl.exe']),(True,'default',['hl.exe']),(True,'half-life',['hl.exe']),(True,'auto',['hl2.exe']),(True,'auto',['dota2.exe'])):
            with self.subTest(enabled=enabled,mode=mode,names=names):
                self.configure([shared],enabled=enabled);self.engine.set_mode(mode);calls=[]
                self.engine.detector=lambda:names
                self.engine.source_resolver=lambda observed:calls.append(observed) or {}
                self.run_three_scans();self.assertEqual(calls,[])
    def test_corrupt_store_is_retained_and_cannot_automatically_override_settings(self):
        from ryuostudio.games import GameStore,GameEngine
        raw=b'{broken original';self.path.write_bytes(raw);store=GameStore(self.path);engine=GameEngine(store)
        self.assertIsNotNone(store.snapshot()['error']);self.assertIsNone(engine.snapshot()['active'])
        with self.assertRaises(ValueError):store.save(0,dict(enabled=True,profiles=[profile()]))
        self.assertEqual(self.path.read_bytes(),raw)
    @unittest.skipUnless(os.name=='posix','Linux /proc filesystem fixture')
    def test_linux_executable_and_proton_argv0_names_are_exact_not_command_matches(self):
        from ryuostudio.games import linux_process_names
        for pid,argv in [('100',b'/games/native-game\x00--argument-game.exe\x00'),('101',b'Z:\\Games\\Game.exe\x00--foo\x00')]:
            p=self.root/'proc'/pid;p.mkdir(parents=True);(p/'cmdline').write_bytes(argv);(p/'comm').write_text('wine64-preloade')
        names=linux_process_names(self.root/'proc')
        self.assertIn('native-game',names);self.assertIn('Game.exe',names);self.assertNotIn('--argument-game.exe',names)
        from ryuostudio.games import matches_process
        self.assertTrue(matches_process('game.exe','Game.exe','linux'));self.assertFalse(matches_process('Native-game','native-game','linux'))


if __name__=='__main__':unittest.main()
