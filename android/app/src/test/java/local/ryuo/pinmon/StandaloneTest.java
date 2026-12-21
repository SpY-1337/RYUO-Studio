package local.ryuo.pinmon;
import org.json.*;
import org.junit.Test;
import static org.junit.Assert.*;

public class StandaloneTest {
 @Test public void legacySecondsHiddenAndExplicitOptionValidated()throws Exception{
  assertFalse(StandaloneConfig.parse(settings()).showSeconds);
  assertTrue(StandaloneConfig.parse(settings().put("showSeconds",true)).showSeconds);
  for(JSONObject invalid:new JSONObject[]{settings().put("showSeconds",1),settings().put("unknown",true)})try{StandaloneConfig.parse(invalid);fail("unknown or invalid option accepted");}catch(IllegalArgumentException expected){}
 }
 private JSONObject settings()throws Exception{return new JSONObject().put("style","digital").put("brightness",30).put("clock24",true).put("timezone","Europe/London").put("mascot",true).put("showDate",true).put("graceSeconds",15).put("timeSource","computer").put("timeOffsetMs",0).put("night",new JSONObject().put("enabled",false).put("start","23:00").put("end","07:00"));}
 @Test public void defaultsAndBounds()throws Exception{
  StandaloneConfig c=StandaloneConfig.parse(settings());assertEquals(30,c.brightness);assertEquals(15,c.graceSeconds);assertFalse(c.night);
  for(JSONObject invalid:new JSONObject[]{settings().put("brightness",0),settings().put("brightness",true),settings().put("graceSeconds",1),settings().put("timezone","Bogus/Zone"),settings().put("style","execute"),settings().put("mascot",1)})try{StandaloneConfig.parse(invalid);fail("invalid preferences accepted");}catch(IllegalArgumentException expected){}
 }
 @Test public void overnightScheduleUsesDisplayLocalTime()throws Exception{
  JSONObject s=settings();s.getJSONObject("night").put("enabled",true);StandaloneConfig c=StandaloneConfig.parse(s);
  assertTrue(c.nightAt(23*60));assertTrue(c.nightAt(6*60+59));assertFalse(c.nightAt(7*60));assertFalse(c.nightAt(12*60));
 }
 @Test public void clockTicksMonotonicallyAndRejectsInvalidSync(){
  StandaloneClock c=new StandaloneClock(1800000000000L,100);c.sync(1800000000000L,100);
  assertEquals(1800000005000L,c.now(5100));assertTrue(c.synced);
  try{c.sync(0,5200);fail("invalid time accepted");}catch(IllegalArgumentException expected){}
  assertEquals(1800000006000L,c.now(6100));
 }
 @Test public void restoredClockIsEstimatedUntilNewSync(){
  StandaloneClock c=StandaloneClock.restore(1800000000000L,1700000000000L,1700000060000L,50);
  assertEquals(1800000061000L,c.now(1050));assertFalse(c.synced);
  StandaloneClock invalid=StandaloneClock.restore(1800000000000L,1700000000000L,1000,50);assertFalse(invalid.synced);
 }
 @Test public void connectionFlappingRequiresFreshSuccessAndRetainsGrace(){
  StandaloneConnection c=new StandaloneConnection(1000);assertFalse(c.offline(15999,15));assertTrue(c.offline(16000,15));
  c.success(17000);assertFalse(c.offline(18000,15));assertFalse(c.offline(31999,15));assertTrue(c.offline(32000,15));
 }
 @Test public void customClipUsesOnlyImmutableLocalRoute()throws Exception{
  JSONObject clip=new JSONObject().put("scene","orbit").put("sha256","a".repeat(64)).put("url","/api/backgrounds/"+"a".repeat(64)+".webm").put("bytes",1000).put("width",2240).put("height",1080).put("fps",30).put("durationSeconds",12);
  String catalog=new JSONObject().put("format","ryuo-background-library").put("version",1).put("storage","pc").put("clips",new JSONArray().put(clip)).toString();
  assertNotNull(StreamClip.choose(catalog,"orbit",51010));
 }
}
