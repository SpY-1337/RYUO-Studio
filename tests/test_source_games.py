import sys
from pathlib import Path
import unittest
import os
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
from ryuostudio.source_games import source_game_folder, source_game_folders


class SourceGameTests(unittest.TestCase):
    def test_shared_engine_requires_one_explicit_game_folder(self):
        self.assertEqual(source_game_folder(['hl.exe','-steam','-game','valve'],'hl.exe'),'valve')
        self.assertEqual(source_game_folder(['hl2.exe','-game','hl2_complete'],'hl2.exe'),'hl2_complete')
        self.assertEqual(source_game_folder(['hl_linux','-game','cstrike'],'hl_linux'),'cstrike')
        for args in (['hl.exe','-game'],['hl.exe','-game','valve','-game','cstrike'],['hl.exe','-game','../valve'],['hl.exe','-game','-steam']):
            with self.subTest(args=args):self.assertIsNone(source_game_folder(args,'hl.exe'))
    def test_goldsrc_base_launch_without_game_argument_is_half_life(self):
        # Actual Steam app70 launch is `hl.exe -steam`; sibling games supply -game.
        for name in ('hl.exe','hl_linux','hl_linux64'):
            self.assertEqual(source_game_folder([name,'-steam'],name),'valve')
        self.assertIsNone(source_game_folder([], 'hl.exe'))
        self.assertIsNone(source_game_folder(['unrelated.exe','-steam'], 'hl.exe'))
        self.assertIsNone(source_game_folder(['hl2.exe','-steam'], 'hl2.exe'))
    def test_only_supported_shared_engines_and_bounded_arguments(self):
        self.assertIsNone(source_game_folder(['steam.exe','-game','valve'],'steam.exe'))
        self.assertIsNone(source_game_folder(['hl.exe','-game',True],'hl.exe'))
        self.assertIsNone(source_game_folder(['hl.exe','-game','x'*5000],'hl.exe'))
        self.assertEqual(source_game_folders(['steam.exe','unrelated.exe']),{})
    def test_malformed_game_selector_cannot_fall_back_to_base_game(self):
        for tail in (['-game:cstrike'],['-game cstrike'],['-gamecstrike'],['-game','valve','-game:cstrike']):
            with self.subTest(tail=tail):self.assertIsNone(source_game_folder(['hl.exe','-steam',*tail],'hl.exe'))
    @unittest.skipUnless(os.name=='posix','Same-user Linux /proc fixture')
    def test_linux_ignores_unrelated_arguments_before_folder_parser(self):
        from unittest.mock import patch
        from ryuostudio.source_games import linux_source_game_folders
        with tempfile.TemporaryDirectory() as tmp:
            entry=Path(tmp)/'100';entry.mkdir();(entry/'cmdline').write_bytes(b'/games/unrelated\0private-argument\0')
            with patch('ryuostudio.source_games.source_game_folder') as parser:
                self.assertEqual(linux_source_game_folders(Path(tmp)),{})
                parser.assert_not_called()
    @unittest.skipUnless(os.name=='posix','Same-user Linux /proc fixture')
    def test_linux_proton_and_native_identity_ignore_unrelated_arguments(self):
        from ryuostudio.source_games import linux_source_game_folders
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for pid,raw in [('100',b'/games/hl_linux\0-game\0valve\0'),('101',b'Z:\\Games\\hl.exe\0-game\0cstrike\0'),('102',b'/games/unrelated\0-game\0dmc\0')]:
                entry=root/pid;entry.mkdir();(entry/'cmdline').write_bytes(raw)
            self.assertEqual(linux_source_game_folders(root),{'hl_linux':{'valve'},'hl.exe':{'cstrike'}})


if __name__=='__main__':unittest.main()
