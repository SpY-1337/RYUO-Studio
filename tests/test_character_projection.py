import importlib.util,json,struct,sys,tempfile,unittest
from pathlib import Path
FILE=Path(__file__).resolve().parents[1]/'studio/artwork/character_projection.py'

class ProjectionTests(unittest.TestCase):
 def setUp(self):
  self.assertTrue(FILE.exists(),'Curved-screen projection is not implemented')
  spec=importlib.util.spec_from_file_location('projection',FILE);self.api=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.api)
 def test_a_flat_screen_from_straight_on_preserves_coordinates(self):
  projection=self.api.Projection(front=100,bend=0,angle=0,pitch=0)
  for u,v in ((0,0),(.25,.75),(.5,.5),(1,1)):
   x,y=projection.map(u,v);self.assertAlmostEqual(x,u,places=6);self.assertAlmostEqual(y,v,places=6)
 def test_fold_mapping_is_continuous_and_preserves_left_to_right_order(self):
  projection=self.api.Projection(front=60,bend=22,angle=56,pitch=30)
  xs=[projection.map(i/100,.5)[0] for i in range(101)]
  self.assertTrue(all(a<b for a,b in zip(xs,xs[1:])))
  for boundary in (.6,.82):
   a=projection.map(boundary-1e-7,.5);b=projection.map(boundary+1e-7,.5)
   self.assertLess(abs(a[0]-b[0]),1e-5);self.assertLess(abs(a[1]-b[1]),1e-5)
 def test_invalid_geometry_is_rejected(self):
  for kwargs in (dict(front=80,bend=30),dict(front=-1),dict(angle=float('nan')),dict(pitch=90)):
   with self.assertRaises(ValueError):self.api.Projection(**kwargs)
 def test_character_portrait_height_is_available_across_the_bend(self):
  projection=self.api.Projection(front=60,bend=22,angle=56,pitch=30)
  for u in (.6,.65,.7,.75,.8,.82,.9):
   with self.subTest(u=u):
    top=projection.map(u,0)[1];bottom=projection.map(u,1)[1]
    self.assertLessEqual(top,.05,'The top of the original portrait must fit on the panel')
    self.assertGreaterEqual(bottom,.95,'The bottom of the original portrait must fit on the panel')
 @unittest.skipUnless(importlib.util.find_spec('numpy'),'Build-tool NumPy is unavailable')
 def test_written_movie_map_keeps_portrait_top_and_bottom(self):
  with tempfile.TemporaryDirectory() as directory:
   maps=self.api.Projection().write_maps(directory,width=24,height=16)
   data=maps[1].read_bytes().split(b'\n',3)[3]
   values=struct.unpack('>'+('H'*(24*16)),data)
   self.assertEqual(set(values[:24]),{0})
   self.assertEqual(set(values[-24:]),{15})
 @unittest.skipUnless(importlib.util.find_spec('numpy'),'Build-tool NumPy is unavailable')
 def test_old_cached_projection_is_regenerated_for_portrait_height_fix(self):
  sys.path.insert(0,str(FILE.parent))
  try:
   from build_characters import prepare_projection
   with tempfile.TemporaryDirectory() as directory:
    root=Path(directory);folder=root/'projection';folder.mkdir()
    old={'front':60,'bend':22,'angle':56,'pitch':30,'fold':'right','calibrationConfirmed':True,'brightness':85}
    settings=root/'settings.json';settings.write_text(json.dumps({'settings':old}))
    (folder/'calibration.json').write_text(json.dumps(old))
    for name in ('xmap.pgm','ymap.pgm'):(folder/name).write_bytes(b'old-cropped-mapping')
    paths=prepare_projection(root/'candidates',settings)
    self.assertTrue(all(p.stat().st_size>100 for p in paths),'Old cropped maps must not be reused')
  finally:sys.path.pop(0)

if __name__=='__main__':unittest.main()
