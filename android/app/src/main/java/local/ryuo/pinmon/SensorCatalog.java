package local.ryuo.pinmon;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;
public final class SensorCatalog {
 private static final Set<String> NAMES=new HashSet<>(Arrays.asList("cpu-temperature","cpu-load","cpu-usage","cpu-power","cpu-frequency","cpu-voltage","chipset","memory-load","memory-temperature","disk-activity","disk-temperature","gpu-load","gpu-memory-temperature","gpu-hotspot"));
 public static boolean valid(String name){return NAMES.contains(name);}
 public static String unit(String name){if(name.equals("cpu-voltage"))return "V";if(name.equals("cpu-power"))return "W";if(name.equals("cpu-frequency"))return "MHz";if(name.endsWith("load")||name.equals("cpu-usage")||name.equals("disk-activity"))return "%";return "°C";}
 public static double value(String name,JSONObject system,JSONObject gpu){
  String group="cpu",key;double max=150;
  switch(name){
   case "cpu-temperature":key="temperatureC";break;case "cpu-load":key="loadPercent";max=100;break;case "cpu-usage":key="usagePercent";max=100;break;case "cpu-power":key="powerW";max=2000;break;case "cpu-frequency":key="speedMHz";max=15000;break;case "cpu-voltage":key="voltageV";max=5;break;
   case "chipset":group="motherboard";key="chipsetTemperatureC";break;case "memory-load":group="memory";key="loadPercent";max=100;break;case "memory-temperature":group="memory";key="temperatureC";break;case "disk-activity":group="disk";key="activityPercent";max=100;break;case "disk-temperature":group="disk";key="temperatureC";break;
   case "gpu-load":return HostFrame.number(gpu,"utilizationPercent",0,100);case "gpu-memory-temperature":return HostFrame.number(gpu,"memoryTemperatureC",0,150);case "gpu-hotspot":return HostFrame.number(gpu,"hotspotTemperatureC",0,150);default:return Double.NaN;
  }
  return HostFrame.number(HostFrame.object(system,group),key,0,max);
 }
 public static double fan(String channel,JSONObject system){
  JSONArray fans=system.optJSONArray("fans");if(fans==null)return Double.NaN;double value=Double.NaN;int matches=0;
  for(int i=0;i<fans.length();i++){JSONObject fan=fans.optJSONObject(i);if(fan!=null&&fan.optString("name").equals(channel)){matches++;value=HostFrame.number(fan,"rpm",0,50000);}}
  return matches==1?value:Double.NaN;
 }
}
