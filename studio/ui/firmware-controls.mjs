import {compatibilityReportText,reportLabels} from './compatibility-report.mjs';
export function firmwareActions(state={},confirmation=''){
 const idle=state.enabled===true&&!state.busy,prepared=['PREPARED','READY'].includes(state.state)&&typeof state.id==='string',changes=state.deviceChangesSupported!==false;
 return {
  report:idle,check:idle,prepare:idle&&['CHECKED','PREPARED','READY','COMPLETE'].includes(state.state),
  recovery:idle&&changes&&prepared,install:idle&&changes&&state.state==='READY'&&state.canInstall===true&&confirmation===state.serial,
  cancel:state.busy===true&&state.canCancel===true,configure:!state.busy,
  returnToAndroid:idle&&changes&&state.state==='ERROR'
 };
}

export function installFirmwareControls({client,notify}){
 const $=s=>document.querySelector(s),dialog=$('#firmware-dialog');
 let state={enabled:false,busy:false,state:'IDLE'},pending=false,reading=false,restart=false,timer=null,reportText='';
 const busy=()=>pending||state.busy===true;
 function sync(){
  client.firmwareBusy=busy();
  const controls=firmwareActions({...state,busy:busy(),enabled:state.enabled&&!restart},$('#fw-confirm').value);
  for(const [id,key]of [['fw-report','report'],['fw-check','check'],['fw-prepare','prepare'],['fw-recovery','recovery'],['fw-install','install'],['fw-cancel','cancel'],['fw-return','returnToAndroid'],['fw-scan','configure'],['fw-save-device','configure']])$('#'+id).disabled=!controls[key];
  $('#close-firmware').disabled=busy();
  $('#fw-mode').disabled=busy()||['PREPARED','READY'].includes(state.state);
  for(const id of ['fw-device','fw-adb','fw-fastboot'])$('#'+id).disabled=busy();
  $('#fw-confirm').disabled=!state.canInstall||busy()||restart;
  $('#fw-device-label').textContent=state.serial||'No cooler selected';
  $('#fw-state').textContent=state.state.replaceAll('_',' ');
  $('#fw-message').textContent=restart?'Connection saved. Close and reopen Studio to use it.':state.message||'Check the connection, then run the compatibility check.';
  $('#fw-error').textContent=state.error||'';$('#fw-error').hidden=!state.error;
  $('#fw-backup-folder').textContent=state.backupFolder||'Created during Back up & prepare';
  $('#fw-image-hash').textContent=state.imageSha256||'Created after compatibility and backup verification';
  $('#fw-target').textContent=state.mode==='stock'?'Exact ASUS stock product':'RYUO Studio Android receiver 0.11.0';
  $('#fw-confirm-label').textContent='Type '+(state.serial||'the cooler serial')+' to confirm';
  $('#fw-install').textContent=state.alreadyInstalled?'Verify installed image':'Install verified image';
  const progress=$('#fw-progress');progress.hidden=!Number.isFinite(state.bytesTotal)||state.state!=='BACKING_UP';progress.max=state.bytesTotal||1;progress.value=state.bytesDone||0;
  for(const [index,phases]of [['1',['CHECKING','CHECKED']],['2',['BACKING_UP','PREPARED']],['3',['ENTERING_RECOVERY','RETURNING','READY']],['4',['WRITING','VERIFYING','COMPLETE']]])$('#fw-step-'+index).classList.toggle('active',phases.includes(state.state));
  let next='';
  try{if(state.compatibilityReport)next=compatibilityReportText(state.compatibilityReport);}catch{}
  if(next!==reportText){reportText=next;$('#fw-report-reviewed').checked=false;}
  $('#fw-report-preview').value=reportText||'Collect a report to review its complete contents here.';
  $('#fw-report-summary').textContent=reportText?reportLabels[state.compatibilityReport.assessment]:'Model, build and partition sizes only. Full image and recovery checks are not run.';
  $('#fw-report-reviewed').disabled=!reportText||busy();
  for(const id of ['fw-report-copy','fw-report-download'])$('#'+id).disabled=!reportText||busy()||!$('#fw-report-reviewed').checked;
 }
 function schedule(){clearTimeout(timer);if(dialog.open||busy())timer=setTimeout(refresh,busy()?650:2500);}
 async function refresh(){
  if(reading)return;reading=true;
  try{state=await client.getFirmware();}catch(error){state={...state,error:'Cannot read installer status: '+error.message};}
  finally{reading=false;sync();schedule();}
 }
 async function scan(){
  try{
   const result=await client.firmwareDevices(),selected=result.configuration?.serial||state.serial;
   $('#fw-device').replaceChildren(new Option('Select a cm16 cooler',''));
   const devices=result.devices||[];
   if(selected&&!devices.some(v=>v.serial===selected))devices.unshift({serial:selected,state:'saved selection'});
   for(const device of devices)$('#fw-device').append(new Option(device.serial+' · '+device.state,device.serial));
   $('#fw-device').value=selected||'';$('#fw-adb').value=result.configuration?.adb||'adb';$('#fw-fastboot').value=result.configuration?.fastboot||'fastboot';
   $('#fw-connection-note').textContent=devices.length?'Only detected cm16 coolers are listed. Other Android devices are left alone.':'No cm16 cooler detected. Check USB, ADB authorization and platform tools.';
  }catch(error){$('#fw-connection-note').textContent=error.message;}
 }
 async function act(action,extra={}){
  if(busy())return;
  pending=true;sync();
  try{state=await client.firmwareAction({action,...extra});}
  catch(error){notify(error.message);state={...state,error:error.message};}
  finally{pending=false;sync();schedule();}
 }
 $('#open-firmware').addEventListener('click',async()=>{$('#settings-dialog').close();dialog.showModal();await refresh();await scan();});
 $('#close-firmware').addEventListener('click',()=>{if(!busy())dialog.close();});
 dialog.addEventListener('cancel',e=>{if(busy())e.preventDefault();});
 $('#fw-scan').addEventListener('click',scan);
 $('#fw-save-device').addEventListener('click',async()=>{
  if(busy())return;
  try{await client.setDevice({serial:$('#fw-device').value||null,adb:$('#fw-adb').value.trim()||'adb',fastboot:$('#fw-fastboot').value.trim()||'fastboot'});restart=true;sync();notify('Connection saved. Reopen Studio to connect.');}
  catch(error){notify(error.message);}
 });
 $('#fw-check').addEventListener('click',()=>act('check'));
 $('#fw-report').addEventListener('click',()=>act('report'));
 $('#fw-report-reviewed').addEventListener('change',sync);
 $('#fw-report-copy').addEventListener('click',async()=>{
  if(!reportText||busy()||!$('#fw-report-reviewed').checked)return;
  try{await navigator.clipboard.writeText(compatibilityReportText(state.compatibilityReport));notify('Redacted report copied. Review it again before posting publicly.');}catch{notify('Clipboard unavailable. Use Download JSON instead.');}
 });
 $('#fw-report-download').addEventListener('click',()=>{
  if(!reportText||busy()||!$('#fw-report-reviewed').checked)return;
  try{const text=compatibilityReportText(state.compatibilityReport),url=URL.createObjectURL(new Blob([text],{type:'application/json'})),a=document.createElement('a');a.href=url;a.download='ryuo-compatibility-report.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);notify('Download requested. Nothing has been sent to GitHub.');}catch(error){notify(error.message);}
 });
 $('#fw-prepare').addEventListener('click',()=>act('prepare',{mode:$('#fw-mode').value}));
 $('#fw-recovery').addEventListener('click',()=>act('recovery',{id:state.id}));
 $('#fw-install').addEventListener('click',()=>act('install',{id:state.id,confirmation:$('#fw-confirm').value}));
 $('#fw-return').addEventListener('click',()=>act('return'));
 $('#fw-cancel').addEventListener('click',async()=>{try{state=await client.firmwareAction({action:'cancel'});sync();schedule();}catch(error){notify(error.message);}});
 $('#fw-confirm').addEventListener('input',sync);
 client.firmwareGuard=async()=>{
  try{state=await client.getFirmware();sync();return {busy:busy()};}
  catch(error){if(busy())throw error;return {busy:false};}
 };
 sync();return {refresh,isBusy:busy};
}
