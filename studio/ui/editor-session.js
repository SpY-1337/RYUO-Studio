/* Preference state and close-time recovery, independent of DOM and HTTP. */
(function(root,factory){if(typeof module==='object'&&module.exports)module.exports=factory(require('./live-model.js'));else root.RyuoEditor=factory(root.RyuoLive);})(typeof globalThis!=='undefined'?globalThis:this,function(live){
 'use strict';const copy=value=>structuredClone(value);
 class EditorSession{
  constructor(record,write,onChange=()=>{}){this.revision=record.revision;this.settings=copy(record.settings);this.saved=copy(record.settings);this.write=write;this.onChange=onChange;this.generation=0;this.savedGeneration=0;this.status='ready';this.error=null;this.inflight=null;}
  snapshot(){return{revision:this.revision,settings:copy(this.settings),saved:copy(this.saved),dirty:this.generation!==this.savedGeneration,status:this.status,error:this.error,persistedCalibration:this.saved.calibrationConfirmed===true&&this.settings.calibrationConfirmed===true&&['front','bend','angle','pitch','fold'].every(k=>this.settings[k]===this.saved[k])};}
  notify(){this.onChange(this.snapshot());}
  edit(patch){this.settings=live.calibrationAfterEdit(this.settings,{...this.settings,...copy(patch)});this.generation++;if(!['conflict','error'].includes(this.status))this.status=this.inflight?'saving':'dirty';this.notify();}
  async flush(){
   if(this.status==='conflict')return false;
   if(this.inflight){const ok=await this.inflight;return ok&&this.generation!==this.savedGeneration?this.flush():ok;}
   if(this.generation===this.savedGeneration)return true;
   const generation=this.generation,request={revision:this.revision,settings:copy(this.settings)};
   this.status='saving';this.error=null;this.notify();
   this.inflight=(async()=>{try{const result=await this.write(request);if(!Number.isInteger(result.revision)||result.revision<=this.revision||!result.settings)throw new Error('Invalid settings acknowledgement');this.revision=result.revision;this.saved=copy(result.settings);this.savedGeneration=generation;if(this.generation===generation)this.settings=copy(result.settings);this.status=this.generation===this.savedGeneration?'ready':'dirty';this.error=null;this.notify();return true;}catch(error){this.status=error.status===409?'conflict':'error';this.error=error.message;this.notify();return false;}finally{this.inflight=null;}})();
   const ok=await this.inflight;return ok&&this.generation!==this.savedGeneration?this.flush():ok;
  }
  captureDraft(){return{format:'ryuo-studio-draft',version:1,pending:this.generation!==this.savedGeneration,revision:this.revision,settings:copy(this.settings)};}
  async flushForClose(){const ok=await this.flush();return{ok,draft:this.captureDraft()};}
 }
 function captureEditorDraft(session,recovery){return recovery?copy(recovery):session?session.captureDraft():{format:'ryuo-studio-not-ready',version:1};}
 return{EditorSession,captureEditorDraft};
});
