import hashlib,json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
try:from ryuostudio.preset_library import PresetLibrary,preset_package_files
except ImportError:PresetLibrary=preset_package_files=None

class PresetTests(unittest.TestCase):
    def test_thirty_named_concepts_and_separate_ready_assets(self):
        self.assertIsNotNone(PresetLibrary,'Premade background collection is missing')
        folder=Path(__file__).resolve().parents[1]/'studio/ui/presets'
        library=PresetLibrary(folder);concepts=library.concepts()
        self.assertEqual(len(concepts),30);self.assertEqual(len({r['id'] for r in concepts}),30)
        self.assertEqual({r['collection'] for r in concepts},{'Space','Computing','Science fiction','Nature','Abstract','Game inspired'})
        self.assertTrue({'orbital-earth','event-horizon','neural-pathways','cyberpunk-rooftop','aurora-valley','dimensional-gateways'}<={r['id'] for r in concepts})
        self.assertTrue(all(r['ready'] is False or r['sha256'] for r in library.list()))
    def test_unpublished_or_tampered_outputs_are_not_ready(self):
        self.assertIsNotNone(PresetLibrary,'Premade background collection is missing')
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);root.joinpath('catalog.json').write_text(json.dumps(dict(format='ryuo-preset-concepts',version=1,presets=[dict(id='test',title='Test',collection='Space',description='Test')])))
            library=PresetLibrary(root);self.assertFalse(library.list()[0]['ready'])
            with self.assertRaises(ValueError):library.resolve('test')
            raw=b'controlled-media';sha=hashlib.sha256(raw).hexdigest();(root/'test.webm').write_bytes(raw);(root/'test.jpg').write_bytes(b'poster')
            row=dict(id='test',file='test.webm',poster='test.jpg',posterSha256=hashlib.sha256(b'poster').hexdigest(),sha256=sha,bytes=len(raw),width=2240,height=1080,fps=30,durationSeconds=12)
            (root/'manifest.json').write_text(json.dumps(dict(format='ryuo-preset-library',version=1,clips=[row])))
            library=PresetLibrary(root);self.assertTrue(library.list()[0]['ready']);self.assertEqual(library.resolve('test'),root/'test.webm')
            (root/'test.webm').write_bytes(b'X'+raw[1:])
            with self.assertRaises(ValueError):library.resolve('test')
    def test_linked_or_traversing_catalog_entries_are_not_ready(self):
        self.assertIsNotNone(PresetLibrary,'Premade background collection is missing')
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'catalog.json').write_text(json.dumps(dict(format='ryuo-preset-concepts',version=1,presets=[dict(id='test',title='Test',collection='Space',description='Test')])))
            (root/'manifest.json').write_text(json.dumps(dict(format='ryuo-preset-library',version=1,clips=[dict(id='test',file='../secret.webm')])))
            self.assertFalse(PresetLibrary(root).list()[0]['ready'])
    def test_packages_only_complete_hash_verified_preset_inputs(self):
        self.assertIsNotNone(preset_package_files,'Preset packaging is missing')
        folder=Path(__file__).resolve().parents[1]/'studio/ui/presets'
        files=preset_package_files(folder)
        self.assertEqual(sum(p.suffix=='.webm' for p in files),30)
        self.assertFalse(any(p.name.endswith(('-still.jpg','.render.log')) for p in files))
        self.assertTrue(all(p.is_file() and not p.is_symlink() for p in files))

if __name__=='__main__':unittest.main()
