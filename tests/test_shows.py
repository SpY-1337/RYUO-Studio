import copy,json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
try:from ryuostudio.shows import ShowStore,validate_show,shuffle_order
except ImportError:ShowStore=validate_show=shuffle_order=None
from ryuostudio.settings import RevisionConflict

def show(**changes):
    row=dict(id='space-evening',name='Evening space',items=[dict(kind='preset',source='orbital-earth',duration=12),dict(kind='photo',source='a'*64,duration=8)],shuffle=False,repeat=True,transition='dissolve',transitionSeconds=1.2,fit='crop',panZoom=True,dim=15)
    row.update(changes);return row

class ShowTests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'shows.json'
    def tearDown(self):self.tmp.cleanup()
    def test_store_is_separate_and_conflicts_preserve_bytes(self):
        self.assertIsNotNone(ShowStore,'Background Library store is missing')
        store=ShowStore(self.path);self.assertEqual(store.snapshot()['revision'],0);self.assertFalse(self.path.exists())
        record=store.save(0,dict(selected=None,shows=[show()]));before=self.path.read_bytes()
        with self.assertRaises(RevisionConflict):store.save(0,record['settings'])
        self.assertEqual(self.path.read_bytes(),before);self.assertEqual(ShowStore(self.path).snapshot()['settings'],record['settings'])
        self.assertEqual(list(self.path.parent.glob('settings.json')),[])
    def test_corrupt_and_linked_store_never_overwrites_input(self):
        self.assertIsNotNone(ShowStore,'Background Library store is missing')
        self.path.write_text('corrupt');store=ShowStore(self.path)
        self.assertIsNotNone(store.snapshot()['error'])
        with self.assertRaises(ValueError):store.save(0,dict(selected=None,shows=[]))
        self.assertEqual(self.path.read_text(),'corrupt')
    def test_validation_rejects_bad_bounds_unknown_paths_and_duplicate_items(self):
        self.assertIsNotNone(validate_show,'Show validation is missing')
        row=show();self.assertEqual(validate_show(row),row)
        for patch in (dict(transitionSeconds=3),dict(items=[]),dict(dim=90),dict(items=[dict(kind='photo',source='../secret',duration=8)]),dict(items=[dict(kind='video',source='b'*64,duration=601)])):
            with self.subTest(patch=patch),self.assertRaises(ValueError):validate_show(show(**patch))
        with self.assertRaises(ValueError):validate_show(dict(row,extra=True))
        # A deliberate repeat is useful in ordered playlists and must remain valid.
        self.assertEqual(len(validate_show(show(items=[row['items'][0],row['items'][0]]))['items']),2)
    def test_shuffle_uses_every_item_and_avoids_cycle_boundary_repeat(self):
        self.assertIsNotNone(shuffle_order,'Shuffle queue is missing')
        values=list(range(12));order=shuffle_order(values,seed=7,last=values[-1])
        self.assertEqual(sorted(order),values);self.assertNotEqual(order[0],values[-1]);self.assertEqual(order,shuffle_order(values,seed=7,last=values[-1]))
        self.assertEqual(shuffle_order([1],seed=2,last=1),[1])
    def test_applied_pointer_is_atomic_and_draft_edits_do_not_replace_it(self):
        self.assertIsNotNone(ShowStore,'Background Library store is missing')
        store=ShowStore(self.path);store.save(0,dict(selected=None,shows=[show()]))
        program=dict(showId='space-evening',sha256='b'*64,bytes=1234,durationSeconds=18.8,repeat=True,name='Evening space')
        active=store.activate(1,program);self.assertEqual(active['active'],program)
        changed=show(name='Edited but not prepared');store.save(2,dict(selected='space-evening',shows=[changed]))
        self.assertEqual(store.snapshot()['active'],program);self.assertEqual(ShowStore(self.path).snapshot()['active'],program)
        before=self.path.read_bytes()
        with self.assertRaises(RevisionConflict):store.activate(1,program)
        self.assertEqual(before,self.path.read_bytes())

if __name__=='__main__':unittest.main()
