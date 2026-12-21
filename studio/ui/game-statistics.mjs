import {readJSON} from './studio-client.mjs';

export function installStatisticsControls(container,client,notify){
 container.innerHTML='<div class="game-list-heading"><h3>Live game statistics</h3><label><input type="checkbox" id="statistics-enabled"> Show on side weather widget</label></div><p class="game-hint">CS2 and Dota 2 use their local Game State Integration feed. Other games keep weather. Your saved layout and six front pin cards stay in place.</p><div id="statistics-providers"></div><p id="statistics-state" role="status">Loading integration status…</p>';
 let busy=false,state=null,errorMessage=null;
 const field=container.querySelector('#statistics-enabled'),providers=container.querySelector('#statistics-providers'),message=container.querySelector('#statistics-state');
 function render(){
  field.disabled=busy||!state;field.checked=state?.enabled===true;providers.replaceChildren();
  if(!state)return;
  for(const p of state.providers||[]){
   const row=document.createElement('div');row.className='statistics-provider';const description=document.createElement('span');
   description.textContent=p.name+' · '+(!p.installed?'Not installed':p.configured?'Configuration installed':'Setup required');row.append(description);
   const button=document.createElement('button');button.className='button small';button.textContent=p.configured?'Refresh setup':'Install setup';button.disabled=busy||!p.installed||!state.receiverReady;
   button.onclick=()=>act({install:p.appId});row.append(button);providers.append(row);
   if(p.launchOption){const hint=document.createElement('p');hint.className='game-hint';hint.textContent='Dota 2: add '+p.launchOption+' in Steam → Properties → Launch Options, then restart the game.';providers.append(hint);}
  }
  message.textContent=errorMessage||state.error||(!state.receiverReady?'Receiver unavailable':state.enabled?'Ready for game data · restart games after setup':'Game statistics are off');
 }
 async function act(body){
  if(busy)return;busy=true;errorMessage=null;render();
  try{state=await client.post('/api/game-statistics',body);notify(body.install?'Integration configured. Restart the game; Dota 2 also needs its launch option.':'Game statistics preference saved.');}
  catch(error){errorMessage=error.message;}
  finally{busy=false;render();}
 }
 field.onchange=()=>act({enabled:field.checked});
 return {async load(){try{state=await readJSON('/api/game-statistics');render();}catch(error){state=null;render();message.textContent=error.message;}},get busy(){return busy;}};
}

export function paintGameStatistics(ctx,game,scale=1,accent='#7de9cb'){
 if(!game?.enabled||![730,570].includes(game.appId)||['DISABLED','INACTIVE','UNSUPPORTED'].includes(game.status))return false;
 ctx.save();ctx.fillStyle='#07181ad9';ctx.fillRect(0,0,580,1080);
 const text=(value,x,y,size,color='#e6f4eb',weight=500)=>{ctx.fillStyle=color;ctx.font=weight+' '+size*scale+'px "Segoe UI","Ubuntu",sans-serif';ctx.textBaseline='alphabetic';ctx.fillText(String(value),x,y,480);};
 text('LIVE GAME DASHBOARD',49,83,18,accent);text(game.game,46,146,36);text(game.subtitle||'LOCAL GAME STATE',49,191,21,'#a8cbbb');
 if(game.status==='LIVE'){
  for(const [index,row] of game.rows.entries()){const y=268+index*105;text(row.label,51,y,16,'#a8cbbb');text(row.value+(row.unit?' '+row.unit:''),48,y+48,38);}
 }else{text(game.status==='STALE'?'GAME DATA STALE':game.status==='UNAVAILABLE'?'RECEIVER UNAVAILABLE':'WAITING FOR GAME DATA',49,362,27,'#f5cb8b');text('Open Studio → Game profiles',49,422,20,'#b4cbbf');text('to check integration setup.',49,454,20,'#b4cbbf');}
 text(game.status==='LIVE'?'GAME FEED · '+(game.sourceAgeMs/1000).toFixed(1)+'s':game.status.replaceAll('_',' '),49,985,18,game.status==='LIVE'?accent:'#f5cb8b');
 text('SIX GPU PIN READINGS STAY ON THE FRONT',49,1034,12,'#a3bbae');ctx.restore();return true;
}
