import test from 'node:test';
import assert from 'node:assert/strict';
import {compatibilityReportText} from '../studio/ui/compatibility-report.mjs';
import {firmwareActions} from '../studio/ui/firmware-controls.mjs';
const fixture=()=>({format:'ryuo-compatibility-report',schemaVersion:1,studioVersion:'0.8.1',platform:'windows',androidModel:'cm16',asusFirmwareVersion:'V1.0.9',firmwareBuildTimestamp:'20251001.120000',buildIdentity:'different',androidBoot:'ready',productBytes:19738624,superBytes:2516582400,geometry:'reviewed',assessment:'unverified_firmware',firmwareImageVerification:'not_run',recoveryVerification:'not_run',installationAuthorized:false,personalDetailsIncluded:false});
test('export contains exactly the structured diagnostic fields and no installation permission',()=>{
 const report=fixture(),text=compatibilityReportText(report);assert.deepEqual(JSON.parse(text),report);assert.ok(text.endsWith('\n'));assert.equal(JSON.parse(text).installationAuthorized,false);
});
test('export refuses raw installer snapshots and unexpected personal fields',()=>{
 for(const [key,value]of [['serial','PRIVATE-SERIAL'],['weather','PRIVATE-LOCATION'],['backupFolder','C:/Users/PRIVATE'],['error','token-secret']])assert.throws(()=>compatibilityReportText({...fixture(),[key]:value}),/Unexpected report/);
 assert.throws(()=>compatibilityReportText({serial:'PRIVATE-SERIAL',state:'READY',compatibilityReport:fixture()}),/Unexpected report/);
});
test('untrusted diagnostic values and impossible dates cannot enter the downloadable JSON',()=>{
 for(const [key,value]of [['asusFirmwareVersion','V1.0.9 PRIVATE'],['firmwareBuildTimestamp','20260230.123456'],['platform','PRIVATE-HOST'],['productBytes',true],['superBytes',NaN],['installationAuthorized',true],['personalDetailsIncluded',true]])assert.throws(()=>compatibilityReportText({...fixture(),[key]:value}),/Unexpected report/);
});
test('a completed report cannot enable preparation, recovery or installation',()=>{
 const state={enabled:true,busy:false,state:'REPORTED',serial:'SYNTHETIC-DEVICE',id:null,canInstall:true,compatibilityReport:fixture()},actions=firmwareActions(state,'SYNTHETIC-DEVICE');
 assert.equal(actions.report,true);assert.equal(actions.check,true);
 for(const action of ['prepare','recovery','install','returnToAndroid'])assert.equal(actions[action],false,action);
 assert.equal(firmwareActions({...state,busy:true},'').report,false);
 assert.equal(firmwareActions({...state,enabled:false},'').report,false);
});
