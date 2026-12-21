"""Privacy and device-command boundaries; synthetic transports only."""
from pathlib import Path
import dataclasses,json,subprocess,sys,tempfile,threading,time,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
from ryuostudio import compatibility_report as report
from ryuostudio.firmware import FirmwareManager,RELEASE,INSPECT

class ReadOnlyTransport:
    def __init__(self):
        self.model='cm16';self.label='V1.0.11';self.fingerprint=RELEASE.fingerprint;self.boot='1'
        self.geometry=f'{RELEASE.image_bytes}\n{RELEASE.super_bytes}\n';self.calls=[];self.failure=None
    def adb(self,args,timeout=0):
        self.calls.append(tuple(args))
        if self.failure:raise self.failure
        if args==['shell',report.IDENTITY_QUERY]:return '\n'.join((self.model,self.label,self.fingerprint,self.boot))+'\n'
        if args==['shell',report.GEOMETRY_QUERY]:return self.geometry
        if args==['shell',INSPECT]:return '\n'.join((self.model,'SYNTHETIC-DEVICE',self.fingerprint,self.label,self.boot,str(RELEASE.image_bytes),str(RELEASE.super_bytes)))+'\n'
        if args==['shell','snapshotctl dump']:return 'Update state: none\n'
        if args[:2]==['shell','lpdump']:return 'Unverified test layout\n'
        raise AssertionError('Unexpected device command: '+repr(args))
    def fastboot(self,*args,**kwargs):raise AssertionError('A compatibility report must not use fastboot')
    def dump(self,*args,**kwargs):raise AssertionError('A compatibility report must not dump device files')

class ReportTests(unittest.TestCase):
    def setUp(self):self.t=ReadOnlyTransport()
    def collect(self,**kwargs):return report.collect_report(self.t,RELEASE,**kwargs)
    def test_reviewed_identity_is_explicitly_not_full_compatibility_or_install_permission(self):
        value=self.collect();self.assertEqual(value['assessment'],'reviewed_identity_only')
        self.assertEqual(value['asusFirmwareVersion'],'V1.0.11');self.assertEqual(value['firmwareBuildTimestamp'],'20261114.100507')
        self.assertEqual(value['firmwareImageVerification'],'not_run');self.assertEqual(value['recoveryVerification'],'not_run')
        self.assertIs(value['installationAuthorized'],False);self.assertIs(value['personalDetailsIncluded'],False)
        self.assertEqual(self.t.calls,[('shell',report.IDENTITY_QUERY),('shell',report.GEOMETRY_QUERY)])
    def test_older_newer_and_same_label_different_builds_remain_unverified(self):
        for label,stamp in [('V1.0.9','20251001.120000'),('V1.1.0','20261220.120000'),('V1.0.11','20261115.100507')]:
            with self.subTest(label=label):
                self.t.label=label;self.t.fingerprint=RELEASE.fingerprint.replace('20261114.100507',stamp)
                value=self.collect();self.assertEqual(value['assessment'],'unverified_firmware');self.assertFalse(value['installationAuthorized'])
                self.assertEqual(value['asusFirmwareVersion'],label);self.assertEqual(value['firmwareBuildTimestamp'],stamp)
    def test_wrong_device_is_not_used_for_partition_queries_or_exported_by_name(self):
        self.t.model='PRIVATE-PHONE-OWNER';value=self.collect()
        self.assertEqual(value['assessment'],'unrecognized_model');self.assertEqual(value['androidModel'],'unrecognized')
        self.assertEqual(self.t.calls,[('shell',report.IDENTITY_QUERY)]);self.assertNotIn(self.t.model,json.dumps(value))
    def test_unready_android_skips_partition_queries(self):
        self.t.boot='0';value=self.collect();self.assertEqual(value['assessment'],'android_not_ready');self.assertEqual(len(self.t.calls),1)
    def test_raw_identifiers_paths_locations_and_network_details_are_not_exported(self):
        private='PRIVATE-OWNER PRIVATE-SERIAL token-secret owner@example.invalid C:/Users/PRIVATE-OWNER 198.51.100.23 private-weather-area'
        self.t.label=private;self.t.fingerprint='brand/PRIVATE-OWNER/cm16:13/id/eng.PRIVATE-OWNER.20251001.120000:user/release-keys'
        value=self.collect();text=json.dumps(value)
        for word in private.split():self.assertNotIn(word,text)
        self.assertNotIn('PRIVATE-OWNER',text);self.assertIsNone(value['asusFirmwareVersion']);self.assertEqual(value['firmwareBuildTimestamp'],'20251001.120000')
    def test_errors_are_reported_without_exception_text_or_tool_paths(self):
        for error in [OSError('C:/Users/PRIVATE-OWNER/adb.exe'),ValueError('PRIVATE-SERIAL token-secret'),subprocess.TimeoutExpired('private-command',5)]:
            self.t.failure=error;value=self.collect();self.assertEqual(value['assessment'],'unavailable')
            self.assertNotIn('PRIVATE',json.dumps(value));self.assertNotIn('private-command',json.dumps(value))
    def test_malformed_and_oversized_identity_output_is_not_copied(self):
        for raw in ('PRIVATE\nextra\nlines\nwith\nsecrets\n','PRIVATE'*2000,None):
            t=type('T',(),{'adb':lambda _self,*a,**k:raw})()
            value=report.collect_report(t,RELEASE);self.assertEqual(value['assessment'],'unavailable');self.assertNotIn('PRIVATE',json.dumps(value))
    def test_malformed_geometry_cannot_make_reviewed_identity_compatible(self):
        for geometry in ('PRIVATE-SERIAL\nC:/Users/OWNER\n','-512\n512\n','NaN\n512\n','4097\n8192\n','512\n'+str(128*1024**3)+'\n'):
            self.t.geometry=geometry;value=self.collect();self.assertEqual(value['assessment'],'unverified_geometry');self.assertFalse(value['installationAuthorized'])
    def test_safely_parsed_different_geometry_is_still_blocked(self):
        self.t.geometry='4096\n8192\n';value=self.collect();self.assertEqual(value['geometry'],'different');self.assertEqual(value['productBytes'],4096)
    def test_invalid_dates_and_version_text_are_removed(self):
        self.t.label='V1.0.11 PRIVATE';self.t.fingerprint='vendor/product/model:13/id/eng.server.20260230.123456:user/release-keys'
        value=self.collect();self.assertIsNone(value['asusFirmwareVersion']);self.assertIsNone(value['firmwareBuildTimestamp'])
    def test_export_validator_rejects_future_free_form_fields(self):
        valid=self.collect();self.assertEqual(report.validate_report(valid),valid)
        for key,value in [('serial','PRIVATE-SERIAL'),('toolPath','C:/Users/OWNER'),('error','token-secret')]:
            with self.assertRaises(ValueError):report.validate_report({**valid,key:value})
        for key,value in [('installationAuthorized',True),('productBytes',True),('platform','private-host'),('asusFirmwareVersion','V1.0.9\nPRIVATE')]:
            with self.assertRaises(ValueError):report.validate_report({**valid,key:value})
    def test_cancellation_does_not_start_a_device_operation(self):
        cancel=threading.Event();cancel.set()
        with self.assertRaisesRegex(ValueError,'cancelled'):self.collect(cancel=cancel)
        self.assertEqual(self.t.calls,[])

class ManagerReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.t=ReadOnlyTransport()
        self.manager=FirmwareManager(self.root/'backups',self.root/'bundle',serial='SYNTHETIC-DEVICE',transport=self.t)
    def test_report_is_private_in_memory_and_does_not_create_backups_or_install_permission(self):
        state=self.manager.execute('report');self.assertEqual(state['state'],'REPORTED');self.assertFalse(state['canInstall'])
        self.assertEqual(state['compatibilityReport']['assessment'],'reviewed_identity_only')
        self.assertFalse((self.root/'backups').exists());self.assertFalse(self.manager.marker.exists())
        state['compatibilityReport']['installationAuthorized']=True
        self.assertFalse(self.manager.snapshot()['compatibilityReport']['installationAuthorized'])
    def test_a_report_invalidates_an_existing_recovery_receipt(self):
        self.manager.prepared=dict(id='old',recoveryTested=True,testedAt=time.monotonic())
        self.manager.state.update(state='READY',id='old',canInstall=True)
        state=self.manager.execute('report');self.assertFalse(state['canInstall']);self.assertIsNone(self.manager.prepared);self.assertIsNone(state['id'])
        with self.assertRaisesRegex(ValueError,'Prepare'):self.manager.execute('install',id='old',confirmation='SYNTHETIC-DEVICE')
    def test_report_for_older_firmware_does_not_relax_the_installer_gate(self):
        self.t.label='V1.0.9';self.t.fingerprint='older-build'
        state=self.manager.execute('report');self.assertEqual(state['compatibilityReport']['assessment'],'unverified_firmware')
        state=self.manager.execute('prepare',mode='dashboard');self.assertEqual(state['state'],'ERROR');self.assertIn('Unsupported ASUS firmware',state['error'])
        self.assertFalse(state['canInstall']);self.assertFalse((self.root/'backups').exists())
    def test_identity_match_still_requires_existing_full_hash_and_layout_checks(self):
        self.manager.execute('report');state=self.manager.execute('check')
        self.assertEqual(state['state'],'ERROR');self.assertIn('partition layout',state['error']);self.assertFalse(state['canInstall'])
    def test_linux_report_never_enables_recovery_or_flashing(self):
        self.manager.allow_device_changes=False;state=self.manager.execute('report')
        self.assertEqual(state['state'],'REPORTED');self.assertFalse(state['deviceChangesSupported']);self.assertFalse(state['canInstall'])
        for action,params in [('recovery',{'id':'old'}),('install',{'id':'old','confirmation':'SYNTHETIC-DEVICE'}),('return',{})]:
            with self.assertRaisesRegex(ValueError,'Linux'):self.manager.execute(action,**params)
    def test_report_refuses_extra_parameters_and_preview_hardware_access(self):
        with self.assertRaises(ValueError):self.manager.execute('report',serial='ANOTHER-DEVICE')
        self.manager.enabled=False
        with self.assertRaises(ValueError):self.manager.execute('report')
        self.assertEqual(self.t.calls,[])

if __name__=='__main__':unittest.main()
