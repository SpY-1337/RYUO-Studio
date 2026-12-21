import {validateLayout} from './layout-model.mjs';

export function coolerLinkLabel(link,elapsed=0){
 if(!link)return 'cooler syncs when connected';
 if(link.status==='CONNECTING')return 'connecting cooler';
 if(link.status==='STALE')return 'cooler link stale';
 if(!['READY','RESTORING'].includes(link.status)||!Number.isFinite(link.ageMs)||link.ageMs<0)return 'cooler link unavailable';
 return link.ageMs+Math.max(0,elapsed)>6500?'cooler link stale':link.status==='RESTORING'?'restoring cooler':'cooler link ready';
}

export async function readJSON(path,options={},timeout=2000){
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),timeout);
 try{const response=await fetch(path,{cache:'no-store',...options,signal:controller.signal});const body=await response.json();if(!response.ok){const error=new Error(body.error||'Studio service unavailable');error.status=response.status;throw error;}return body;}finally{clearTimeout(timer);}
}
export async function flushStudioClose(client,profiles=null){
 if(client.firmwareBusy)return {ok:false,firmwareBusy:true,draft:client.captureDraft()};
 if(client.firmwareGuard){
  try{if((await client.firmwareGuard()).busy)return {ok:false,firmwareBusy:true,draft:client.captureDraft()};}
  catch{return {ok:false,firmwareBusy:true,draft:client.captureDraft()};}
 }
 const results=await Promise.allSettled([Promise.resolve().then(()=>client.save()),Promise.resolve().then(()=>profiles?profiles.flush():true)]);
 return {ok:results.every(r=>r.status==='fulfilled'&&r.value===true),draft:client.captureDraft()};
}
export class StudioClient {
 constructor({request=readJSON,onChange=()=>{},makeSession=(...args)=>new globalThis.RyuoEditor.EditorSession(...args)}={}){this.request=request;this.changed=onChange;this.makeSession=makeSession;this.session=null;this.token='';this.recovery=null;this.settingsError=null;this.previewOnly=false;this.completion=null;}
 install(record){
  if(record?.format!=='ryuo-studio'||record.version!==1||!Number.isInteger(record.revision)||record.revision<0||!record.settings)throw new Error('Unsupported settings record');
  validateLayout(record.settings.layout);this.token=record.sessionToken||this.token;if(!this.token)throw new Error('Private Studio session is unavailable');
  this.settingsError=record.settingsError||null;this.recovery=record.recoveryDraft||null;if(typeof record.previewOnly==='boolean')this.previewOnly=record.previewOnly;
  this.session=this.makeSession(record,body=>this.post('/api/settings',body),()=>this.changed(this.snapshot()));this.changed(this.snapshot());
 }
 async load(){this.install(await this.request('/api/bootstrap'));return this.snapshot();}
 snapshot(){const state=this.session?.snapshot()||{settings:null,dirty:false,status:'loading',revision:null};return {...state,ready:!!this.session,recovery:this.recovery,recoveryConflict:!!this.recovery&&this.recovery.revision!==state.revision,settingsError:this.settingsError,previewOnly:this.previewOnly};}
 edit(patch){if(!this.session)throw new Error('Wait for settings to load.');if(this.recovery)throw new Error('Restore or discard the recovered draft first.');if(this.settingsError)throw new Error(this.settingsError);if(patch.layout)validateLayout(patch.layout);this.session.edit(patch);}
 async save(){if(!this.session||this.recovery||this.settingsError)return false;return this.session.flush();}
 post(path,body,timeout){return this.request(path,{method:'POST',headers:{'Content-Type':'application/json','X-Ryuo-Session':this.token},body:JSON.stringify(body)},timeout);}
 async recover(action){const current=this.snapshot();if(action==='restore'&&current.recoveryConflict)throw new Error('Newer saved settings exist. Confirm replacement or discard the recovered draft.');this.install(await this.post('/api/recovery',{revision:current.revision,action}));}
 captureDraft(){if(this.recovery)return structuredClone(this.recovery);return this.session?this.session.captureDraft():{format:'ryuo-studio-not-ready',version:1};}
 beginClose(){this.completion=null;this.save().then(ok=>{this.completion={ok,draft:this.captureDraft()};}).catch(error=>{this.completion={ok:false,error:error.message,draft:this.captureDraft()};});return true;}
 closeResult(){return this.completion;}
 async findWeather(query){return this.request('/api/weather/locations?q='+encodeURIComponent(query),{headers:{'X-Ryuo-Session':this.token}},8500);}
 async refreshWeather(){return this.post('/api/weather/refresh',{},8500);}
 async getStartup(){return this.request('/api/startup',{headers:{'X-Ryuo-Session':this.token}});}
 async setStartup(enabled){return this.post('/api/startup',{enabled});}
 async getFirmware(){return this.request('/api/firmware',{headers:{'X-Ryuo-Session':this.token}});}
 async firmwareAction(value){return this.post('/api/firmware',value,8500);}
 async firmwareDevices(){return this.request('/api/firmware/devices',{headers:{'X-Ryuo-Session':this.token}},8500);}
 async setDevice(value){return this.post('/api/device',value);}
}
