// A report is an advisory inventory, never an installation or recovery receipt.
const fields=['format','schemaVersion','studioVersion','platform','androidModel','asusFirmwareVersion','firmwareBuildTimestamp','buildIdentity','androidBoot','productBytes','superBytes','geometry','assessment','firmwareImageVerification','recoveryVerification','installationAuthorized','personalDetailsIncluded'];
const enums={platform:['windows','linux','other'],androidModel:['cm16','unrecognized','unavailable'],buildIdentity:['reviewed','different','unavailable'],androidBoot:['ready','not_ready','unavailable'],geometry:['reviewed','different','unavailable'],assessment:['reviewed_identity_only','unverified_firmware','unverified_geometry','unrecognized_model','android_not_ready','unavailable']};
export const reportLabels={reviewed_identity_only:'Reviewed identity only · full installation checks still required',unverified_firmware:'Unverified firmware · flashing blocked',unverified_geometry:'Unverified geometry · flashing blocked',unrecognized_model:'Unrecognized model · flashing blocked',android_not_ready:'Android not ready · no device changes attempted',unavailable:'Identification incomplete · no device changes attempted'};
function timestamp(value){
 if(typeof value!=='string'||!/^20[2-9][0-9][01][0-9][0-3][0-9]\.[0-2][0-9][0-5][0-9][0-5][0-9]$/.test(value))return false;
 const p=[value.slice(0,4),value.slice(4,6),value.slice(6,8),value.slice(9,11),value.slice(11,13),value.slice(13,15)].map(Number),d=new Date(Date.UTC(p[0],p[1]-1,p[2],p[3],p[4],p[5]));
 return [d.getUTCFullYear(),d.getUTCMonth()+1,d.getUTCDate(),d.getUTCHours(),d.getUTCMinutes(),d.getUTCSeconds()].every((v,i)=>v===p[i]);
}
export function compatibilityReportText(report){
 let ok=report&&typeof report==='object'&&!Array.isArray(report)&&Object.keys(report).length===fields.length&&fields.every(k=>Object.hasOwn(report,k));
 if(ok)ok=report.format==='ryuo-compatibility-report'&&report.schemaVersion===1&&typeof report.studioVersion==='string'&&/^\d{1,2}\.\d{1,2}\.\d{1,2}$/.test(report.studioVersion)
  &&report.installationAuthorized===false&&report.personalDetailsIncluded===false&&report.firmwareImageVerification==='not_run'&&report.recoveryVerification==='not_run'
  &&Object.entries(enums).every(([k,values])=>values.includes(report[k]))
  &&(report.asusFirmwareVersion===null||typeof report.asusFirmwareVersion==='string'&&/^V\d{1,2}(?:\.\d{1,2}){1,3}$/.test(report.asusFirmwareVersion))
  &&(report.firmwareBuildTimestamp===null||timestamp(report.firmwareBuildTimestamp))
  &&[['productBytes',8*1024**3],['superBytes',64*1024**3]].every(([k,max])=>report[k]===null||Number.isSafeInteger(report[k])&&report[k]>=512&&report[k]<=max&&report[k]%512===0);
 if(!ok)throw new Error('Unexpected report format. Collect a new report before exporting.');
 return JSON.stringify(Object.fromEntries(fields.map(k=>[k,report[k]])),null,2)+'\n';
}
