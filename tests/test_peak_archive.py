from pathlib import Path
import copy
import json
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
GPU={'pciBusId':'00000000:01:00.0','deviceId':0x2B8510DE,'subsystemId':0x89E31043}
def sample(value=4):
    return {'gpu':dict(GPU),'pins':[{'pin':i,'currentA':value+i/10,'peakA':value+i/10} for i in range(1,7)]}

class PeakArchiveTests(unittest.TestCase):
    def test_collector_recovery_scopes_session_and_history_to_measured_gpu(self):
        from pinmon.__main__ import collect
        from pinmon.peaks import PeakArchive,SessionPeaks
        from pinmon.monitor import ImbalanceTracker
        class Reader:
            def __init__(self,value,bus):self.value=value;self.bus=bus
            def read(self):
                frame=sample(self.value);frame['gpu']['pciBusId']=self.bus
                for pin in frame['pins']:pin['voltageV']=12
                return frame
        class Secondary:
            def read(self):return {}
        with tempfile.TemporaryDirectory() as folder:
            archive=PeakArchive(Path(folder)/'peaks.json');peaks=SessionPeaks();tracker=ImbalanceTracker()
            collect(Reader(9,'0000:01:00.0'),Secondary(),tracker,peaks,history=archive)
            recovered=collect(Reader(1,'0000:02:00.0'),Secondary(),tracker,peaks,history=archive)
            self.assertEqual(recovered['pins'][0]['peakA'],1.1)
            self.assertEqual(recovered['pins'][0]['historicalPeakA'],1.1)
            archive.close();self.assertEqual(json.loads(archive.path.read_text())['pins'][0]['peakA'],1.1)

    def test_oversized_integer_in_history_cannot_prevent_live_collection(self):
        from pinmon.peaks import PeakArchive
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'peaks.json';archive=PeakArchive(path);archive.annotate(sample());archive.close()
            raw=json.loads(path.read_text());raw['pins'][0]['peakA']=10**400;path.write_text(json.dumps(raw))
            fresh=sample(.5);recovered=PeakArchive(path);recovered.annotate(fresh)
            self.assertEqual(fresh['pins'][0]['historicalPeakA'],.6)

    def test_checkpoint_preserves_old_reader_maxima_as_history_only(self):
        from pinmon.peaks import PeakArchive
        with tempfile.TemporaryDirectory() as folder:
            archive=PeakArchive(Path(folder)/'peaks.json');frame=sample(.5)
            for pin in frame['pins']:pin['peakA']=9
            frame.update(status='LIVE',pinSourceOk=True,sourceAgeMs=20)
            archive.checkpoint(frame);current=sample(.1);archive.annotate(current)
            self.assertEqual(current['pins'][0]['currentA'],.2);self.assertEqual(current['pins'][0]['peakA'],.2)
            self.assertEqual(current['pins'][0]['historicalPeakA'],9);self.assertEqual(current['pins'][0]['historicalPeakOrigin'],'checkpoint')
            frame['status']='STALE'
            with self.assertRaises(ValueError):archive.checkpoint(frame)

    def test_restart_restores_only_explicit_history_and_keeps_session_current_independent(self):
        from pinmon.peaks import PeakArchive
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'peaks.json';now=[1800000000.]
            first=PeakArchive(path,wall=lambda:now[0]);first.annotate(sample());first.close()
            now[0]+=100
            second=PeakArchive(path,wall=lambda:now[0]);frame=sample(.5);second.annotate(frame)
            self.assertEqual(frame['pins'][0]['currentA'],.6)
            self.assertEqual(frame['pins'][0]['peakA'],.6)
            self.assertEqual(frame['pins'][0]['historicalPeakA'],4.1)
            self.assertEqual(frame['pins'][0]['historicalPeakAtMs'],1800000000000)
            self.assertNotIn('status',json.loads(path.read_text()))

    def test_corruption_foreign_gpu_future_dates_and_nonfinite_values_never_rehydrate(self):
        from pinmon.peaks import PeakArchive
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'peaks.json';archive=PeakArchive(path,wall=lambda:1800000000.);archive.annotate(sample());archive.close()
            original=json.loads(path.read_text())
            for bad in ('bad json',json.dumps({**original,'gpu':{**original['gpu'],'pciBusId':'0000:02:00.0'}}),
                        json.dumps({**original,'pins':[{'pin':i,'peakA':float('nan'),'atMs':1800000000000} for i in range(1,7)]}),
                        json.dumps({**original,'pins':[{'pin':i,'peakA':99,'atMs':1900000000000} for i in range(1,7)]})):
                path.write_text(bad)
                frame=sample(.5);PeakArchive(path,wall=lambda:1800000000.).annotate(frame)
                self.assertEqual(frame['pins'][0]['historicalPeakA'],.6)

    def test_slow_sample_cannot_raise_history_and_close_flushes_throttled_peak(self):
        from pinmon.peaks import PeakArchive
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'peaks.json';now=[0.]
            archive=PeakArchive(path,clock=lambda:now[0],wall=lambda:1800000000.)
            archive.annotate(sample(1));before=path.read_bytes()
            archive.annotate(sample(8),fresh=False);self.assertEqual(path.read_bytes(),before)
            archive.annotate(sample(2));self.assertEqual(path.read_bytes(),before)
            archive.close();frame=sample(.1);PeakArchive(path,wall=lambda:1800000000.).annotate(frame)
            self.assertEqual(frame['pins'][5]['historicalPeakA'],2.6)

    def test_symlink_input_is_not_read_or_overwritten(self):
        from pinmon.peaks import PeakArchive
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/'target';target.write_text('preserve')
            link=Path(folder)/'peaks.json'
            try:link.symlink_to(target)
            except OSError:self.skipTest('Symlink privilege unavailable')
            archive=PeakArchive(link);archive.annotate(sample());archive.close()
            self.assertEqual(target.read_text(),'preserve');self.assertTrue(link.is_symlink())

if __name__=='__main__':unittest.main()
