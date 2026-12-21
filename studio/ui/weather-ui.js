'use strict';
let weatherPacket=null,weatherReceivedAt=performance.now(),weatherTransitMs=0,weatherDemo='live',weatherSearchSequence=0,weatherBusy=false;
const weatherReducedMotion=matchMedia('(prefers-reduced-motion: reduce)');
const weatherMotion=RyuoWeather.createMotionClock();
function acceptWeather(packet,transit){weatherPacket=packet;weatherTransitMs=transit;weatherReceivedAt=performance.now();}
function weatherPresentation(){return weatherDemo==='live'?RyuoWeather.present(weatherPacket,state.weather.location,state.weather.units,performance.now()-weatherReceivedAt+weatherTransitMs):RyuoWeather.preview(weatherDemo,state.weather.location,state.weather.units);}
function weatherMotionTime(){return weatherMotion.tick(animationTime,!state.paused&&!weatherReducedMotion.matches&&state.weather.effects&&state.side==='weather'&&state.widgets.side);}
function syncWeather(){
 const p=weatherPresentation(),location=state.weather.location;
 $('#weather-controls').hidden=state.side!=='weather';
 $('#weather-units').value=state.weather.units;$('#weather-effects').checked=state.weather.effects;
 $('#weather-demo').value=weatherDemo;$('#weather-preview-note').hidden=weatherDemo==='live';
 $('#weather-selected').textContent=location?[location.name,location.region,location.country].filter(Boolean).join(' · '):'No location selected';
 $('#weather-status').textContent=p.statusLabel+(p.status==='LIVE'?' · '+Math.floor(p.ageMs/60000)+' min old':'');
 $('#weather-status').dataset.status=p.status;
 if(p.status==='LIVE'&&$('#weather-search-status').textContent==='Location saved. Updating weather…')$('#weather-search-status').textContent='Location saved.';
 $('#weather-refresh').disabled=weatherBusy||!location||!settingsReady||!!recoveryDraft;
 $('#weather-search-button').disabled=weatherBusy||!settingsReady||!!recoveryDraft;
 $('#weather-units').disabled=$('#weather-effects').disabled=!settingsReady||!!recoveryDraft;
 if(document.activeElement!==$('#weather-query')&&!$('#weather-query').value)$('#weather-query').placeholder=location?location.name:'Town, city or UK postcode';
 if(previewOnly){$('#preview-banner').hidden=false;$('#brightness-status').textContent='PC preview · cooler brightness unchanged';$('#brightness').disabled=true;$('#brightness-retry').disabled=true;}
}
function weatherClock(options){
 try{return new Intl.DateTimeFormat('en-GB',{...options,timeZone:state.weather.location?.timezone||'UTC'}).format(new Date());}catch{return '—';}
}
$('#weather-search').addEventListener('submit',async event=>{
 event.preventDefault();const query=$('#weather-query').value.trim(),sequence=++weatherSearchSequence;
 if(query.length<2)return $('#weather-search-status').textContent='Enter a town, city or full UK postcode.';
 weatherBusy=true;syncWeather();$('#weather-results').replaceChildren();$('#weather-search-status').textContent='Finding locations…';
 try{
  const data=await readJSON('/api/weather/locations?q='+encodeURIComponent(query),{headers:{'X-Ryuo-Session':sessionToken}},8000);
  if(sequence!==weatherSearchSequence||$('#weather-query').value.trim()!==query){$('#weather-search-status').textContent='Search changed. Press Find location to search again.';return;}
  const locations=data.locations||[];$('#weather-search-status').textContent=locations.length?'Choose the location below.':'No matches. Try a nearby town or full UK postcode.';
  const buttons=locations.map(location=>{
   const button=document.createElement('button');button.type='button';button.className='weather-location-result';
   const name=document.createElement('strong'),detail=document.createElement('small');name.textContent=location.name;detail.textContent=[location.region,location.country].filter(Boolean).join(' · ');button.append(name,detail);
   button.addEventListener('click',async()=>{
    weatherDemo='live';edit({side:'weather',weather:{...state.weather,location},widgets:{...state.widgets,side:true}});
    const saved=await flushSettings();$('#weather-results').replaceChildren();$('#weather-search-status').textContent=saved?'Location saved. Updating weather…':'Location not saved. Use the save Retry control.';
   });return button;
  });$('#weather-results').replaceChildren(...buttons);
 }catch(error){$('#weather-search-status').textContent=error.message==='The operation was aborted.'?'Location search timed out. Try again.':error.message;}
 finally{weatherBusy=false;syncWeather();}
});
$('#weather-units').addEventListener('change',event=>edit({weather:{...state.weather,units:event.target.value}}));
$('#weather-effects').addEventListener('change',event=>edit({weather:{...state.weather,effects:event.target.checked}}));
$('#weather-demo').addEventListener('change',event=>{weatherDemo=event.target.value;syncWeather();});
$('#weather-refresh').addEventListener('click',async()=>{
 weatherBusy=true;syncWeather();
 try{await readJSON('/api/weather/refresh',{method:'POST',headers:{'Content-Type':'application/json','X-Ryuo-Session':sessionToken},body:'{}'});$('#weather-search-status').textContent='Refresh requested.';}
 catch(error){$('#weather-search-status').textContent=error.message;}
 finally{weatherBusy=false;syncWeather();}
});
