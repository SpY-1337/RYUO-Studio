export function installSettingsControls({client,getSettings,getSnapshot,notify,save}){
 const $=s=>document.querySelector(s);let busy=false,search=0,startup=null,startupBusy=false;
 const edit=patch=>{try{client.edit(patch);}catch(error){notify(error.message);}};
 const set=(selector,value)=>{const input=$(selector);if(document.activeElement!==input)input.value=value;};
 $('#open-settings').addEventListener('click',()=>{$('#settings-dialog').showModal();refreshStartup();sync();});$('#close-settings').addEventListener('click',()=>$('#settings-dialog').close());
 function syncStartup(){
  $('#login-startup').checked=startup?.enabled===true;
  $('#login-startup').disabled=startupBusy||startup?.supported!==true||['CONFLICT','ERROR'].includes(startup?.status);
  $('#startup-status').textContent=startupBusy?'Checking Windows startup…':startup?.message||'Open settings to check login startup.';
 }
 async function refreshStartup(){
  startupBusy=true;syncStartup();
  try{startup=await client.getStartup();}catch(error){startup={supported:false,message:error.message};}finally{startupBusy=false;syncStartup();}
 }
 $('#login-startup').addEventListener('change',async e=>{
  const enabled=e.target.checked;startupBusy=true;syncStartup();
  try{startup=await client.setStartup(enabled);notify(enabled?'Windows login startup enabled.':'Windows login startup disabled.');}
  catch(error){notify(error.message);try{startup=await client.getStartup();}catch{startup={supported:false,message:error.message};}}
  finally{startupBusy=false;syncStartup();}
 });
 $('#apply-settings').addEventListener('click',async()=>{if(await save())$('#settings-dialog').close();});
 $('#export-settings').addEventListener('click',()=>{const link=document.createElement('a');link.href='/api/export';link.download='ryuo-studio-settings.json';document.body.append(link);link.click();link.remove();});
 for(const[id,key]of[['scene-choice','scene'],['screen-accent','accent']])$('#'+id).addEventListener('change',e=>edit({[key]:e.target.value}));
 for(const[id,key]of[['screen-contrast','contrast'],['motion-intensity','motion']])$('#'+id).addEventListener('input',e=>edit({[key]:Number(e.target.value)}));
 $('#weather-units').addEventListener('change',e=>edit({weather:{...getSettings().weather,units:e.target.value}}));
 $('#weather-effects').addEventListener('change',e=>edit({weather:{...getSettings().weather,effects:e.target.checked}}));
 $('#weather-search').addEventListener('submit',async e=>{
  e.preventDefault();const query=$('#weather-query').value.trim(),sequence=++search;if(query.length<2){$('#weather-search-status').textContent='Enter a town, city or full UK postcode.';return;}
  busy=true;sync();$('#weather-results').replaceChildren();$('#weather-search-status').textContent='Finding locations…';
  try{const data=await client.findWeather(query);if(sequence!==search||query!==$('#weather-query').value.trim()){$('#weather-search-status').textContent='Search changed. Find the new location again.';return;}
   const results=(Array.isArray(data.locations)?data.locations:[]).slice(0,12);$('#weather-search-status').textContent=results.length?'Choose a location, then apply changes.':'No matches. Try a nearby town or full UK postcode.';
   for(const location of results){const b=document.createElement('button');b.type='button';b.className='weather-result';b.textContent=[location.name,location.region,location.country].filter(Boolean).join(' · ');b.addEventListener('click',()=>{edit({weather:{...getSettings().weather,location}});$('#weather-results').replaceChildren();$('#weather-search-status').textContent='Location selected. Apply changes to update the forecast.';});$('#weather-results').append(b);}
  }catch(error){$('#weather-search-status').textContent=error.message;}finally{busy=false;sync();}
 });
 $('#weather-refresh').addEventListener('click',async()=>{busy=true;sync();try{await client.refreshWeather();$('#weather-search-status').textContent='Refresh requested for the saved location.';}catch(error){$('#weather-search-status').textContent=error.message;}finally{busy=false;sync();}});
 const ranges={front:[52,76],bend:[4,24],angle:[0,75],pitch:[0,45]};
 for(const key of Object.keys(ranges)){
  const input=$('#cal-'+key);input.addEventListener('input',()=>{const n=input.valueAsNumber;if(Number.isFinite(n)&&n>=ranges[key][0]&&n<=ranges[key][1])edit({[key]:n});});input.addEventListener('blur',()=>set('#cal-'+key,getSettings()[key]));
 }
 $('#cal-fold').addEventListener('change',e=>edit({fold:e.target.value}));$('#confirm-calibration').addEventListener('click',()=>{edit({calibrationConfirmed:true});notify('Calibration confirmed in the preview. Apply changes to save it.');});
 function sync(){
  const s=getSettings(),state=getSnapshot(),blocked=!state?.ready||!!state.recovery||!!state.settingsError||state.status==='conflict';
  for(const input of $('#settings-dialog').querySelectorAll('input,select'))input.disabled=blocked;
  set('#scene-choice',s.scene);set('#screen-accent',s.accent);set('#screen-contrast',s.contrast);set('#motion-intensity',s.motion);set('#weather-units',s.weather.units);$('#weather-effects').checked=s.weather.effects;
  $('#weather-selected').textContent=s.weather.location?[s.weather.location.name,s.weather.location.region,s.weather.location.country].filter(Boolean).join(' · '):'No location selected';
  $('#weather-find').disabled=busy||blocked;$('#weather-refresh').disabled=busy||blocked||!state?.saved?.weather?.location;
  for(const key of Object.keys(ranges))set('#cal-'+key,s[key]);set('#cal-fold',s.fold);
  $('#geometry-state').textContent=state?.persistedCalibration?'confirmed':s.calibrationConfirmed?'confirmation pending':'needs checking';
  const geometrySaved=state?.saved&&['front','bend','fold','angle','pitch'].every(key=>s[key]===state.saved[key]);$('#confirm-calibration').disabled=blocked||s.calibrationConfirmed||!geometrySaved;
  syncStartup();
 }
 return {sync};
}
