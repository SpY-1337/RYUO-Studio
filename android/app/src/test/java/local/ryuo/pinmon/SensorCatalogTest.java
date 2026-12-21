package local.ryuo.pinmon;
import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;
import static org.junit.Assert.*;
public class SensorCatalogTest {
 @Test public void sourceFieldsAndExactFanLabelsRemainDistinct() throws Exception {
  JSONObject system=new JSONObject().put("cpu",new JSONObject().put("temperatureC",49).put("loadPercent",19).put("usagePercent",13).put("voltageV",1.355));
  JSONObject gpu=new JSONObject();assertEquals(19,SensorCatalog.value("cpu-load",system,gpu),0);assertEquals(13,SensorCatalog.value("cpu-usage",system,gpu),0);assertEquals(1.355,SensorCatalog.value("cpu-voltage",system,gpu),0);
  assertTrue(Double.isNaN(SensorCatalog.value("gpu-hotspot",system,gpu)));assertEquals("V",SensorCatalog.unit("cpu-voltage"));
  JSONObject fan=new JSONObject().put("name","AIO Pump").put("rpm",0);system.put("fans",new JSONArray().put(fan));assertEquals(0,SensorCatalog.fan("AIO Pump",system),0);assertTrue(Double.isNaN(SensorCatalog.fan("CPU",system)));
  system.getJSONArray("fans").put(fan);assertTrue(Double.isNaN(SensorCatalog.fan("AIO Pump",system)));
 }
 @Test public void hostExpiryRemainsThreeSecondsIncludingTransportAndElapsedTime() throws Exception {
  JSONObject root=new JSONObject().put("studioSchemaVersion",1).put("system",new JSONObject().put("status","LIVE").put("sourceAgeMs",2400).put("cpu",new JSONObject().put("voltageV",1.355)));
  HostFrame frame=HostFrame.parse(root.toString(),1000,10);assertTrue(frame.hostLive(1589));assertFalse(frame.hostLive(1591));assertEquals(3010,frame.hostAgeMs(1600));
 }
}
