const test=require('node:test');
const assert=require('node:assert/strict');
const weather=require('../ui/weather-model.js');
const place={name:'Bromsgrove',region:'England',country:'United Kingdom',latitude:52.365839,longitude:-2.063775,timezone:'Europe/London'};
function packet(){return {schemaVersion:1,status:'LIVE',location:place,locationName:place.name,timezone:place.timezone,ageMs:600000,observedAtMs:1800000000000,data:{temperatureC:8.3,feelsLikeC:6.7,highC:10,lowC:4,humidityPct:87,windKph:11.5,weatherCode:3,isDay:true}};}

test('forecast presentation keeps measured zero and converts units together',()=>{
 const p=packet();p.data.temperatureC=0;
 assert.equal(weather.present(p,place,'celsius',0).temperature,0);
 const f=weather.present(p,place,'fahrenheit',0);assert.equal(f.temperature,32);assert.equal(f.high,50);assert.equal(f.unit,'°F');
});
test('all requested weather families use their own conditions and night stays night',()=>{
 for(const[code,effect]of[[0,'sun'],[2,'partly'],[3,'clouds'],[45,'fog'],[55,'rain'],[65,'rain'],[75,'snow'],[86,'snow'],[95,'storm'],[97,'storm'],[99,'storm']])assert.equal(weather.condition(code,true).effect,effect);
 assert.equal(weather.condition(0,false).effect,'night');assert.equal(weather.condition(999,true),null);
});
test('location identity includes coordinates even when the place name is the same',()=>{
 const p=weather.present(packet(),{...place,latitude:53},'celsius',0);assert.notEqual(p.status,'LIVE');assert.equal(p.temperature,null);assert.equal(p.effect,'none');
});
test('weather age includes provider, transport and local receipt time',()=>{
 assert.equal(weather.present(packet(),place,'celsius',2000).ageMs,602000);
 const p=weather.present(packet(),place,'celsius',45*60*1000);assert.equal(p.status,'STALE');assert.equal(p.temperature,null);assert.equal(p.effect,'none');
});
test('malformed and unavailable weather never leaves old numbers or moving sunshine',()=>{
 for(const change of[{status:'UNAVAILABLE'},{status:'STALE'},{schemaVersion:9},{ageMs:-1},{data:{...packet().data,temperatureC:NaN}},{data:{...packet().data,isDay:1}}]){
  const p=weather.present({...packet(),...change},place,'celsius',0);assert.notEqual(p.status,'LIVE');assert.equal(p.temperature,null);assert.equal(p.effect,'none');
 }
 assert.equal(weather.present(null,null,'celsius',0).status,'NOT_CONFIGURED');
});
test('effect demonstrations are explicit simulations with no forecast numbers',()=>{
 for(const effect of['sun','clouds','rain','snow','storm']){
  const p=weather.preview(effect,place,'celsius');assert.equal(p.status,'PREVIEW');assert.equal(p.effect,effect);assert.equal(p.temperature,null);assert.match(p.statusLabel,/Effect preview/);
 }
 assert.equal(weather.preview('invalid',place,'celsius').effect,'none');
});
test('invalid units and elapsed times cannot produce current data',()=>{
 for(const[units,elapsed]of[['kelvin',0],['celsius',NaN],['celsius',-1]])assert.notEqual(weather.present(packet(),place,units,elapsed).status,'LIVE');
});
test('hidden weather is OFF even with a saved location',()=>{
 const p=weather.present({...packet(),status:'OFF',location:null},place,'celsius',0);assert.equal(p.status,'OFF');assert.equal(p.statusLabel,'Weather hidden');assert.equal(p.temperature,null);
});
test('pausing or reducing motion freezes the current frame without rewinding',()=>{
 const clock=weather.createMotionClock();assert.equal(clock.tick(0,true),0);assert.equal(clock.tick(12,true),12);assert.equal(clock.tick(13,false),12);assert.equal(clock.tick(20,false),12);assert.equal(clock.tick(21,true),13);
});
