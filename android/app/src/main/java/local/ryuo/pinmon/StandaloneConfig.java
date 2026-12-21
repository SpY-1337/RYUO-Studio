package local.ryuo.pinmon;
import org.json.*;
import java.util.*;

/** Validated independent standby preferences; contains no hardware telemetry. */
public final class StandaloneConfig {
 public final String style,timezone,source;
 public final int brightness,graceSeconds,start,end;
 public final boolean clock24,mascot,showDate,showSeconds,night;
 private StandaloneConfig(JSONObject s)throws Exception{
  if(s.length()!=(s.has("showSeconds")?11:10))throw new IllegalArgumentException("Standalone fields");
  showSeconds=s.has("showSeconds")&&flag(s,"showSeconds");
  style=choice(s,"style","digital","analog","off");timezone=s.getString("timezone");source=choice(s,"timeSource","computer","manual");
  if(!Arrays.asList(TimeZone.getAvailableIDs()).contains(timezone))throw new IllegalArgumentException("Unknown time zone");
  brightness=number(s,"brightness",5,100);graceSeconds=number(s,"graceSeconds",5,120);
  Object offset=s.get("timeOffsetMs");if(!(offset instanceof Number)||!Double.isFinite(((Number)offset).doubleValue())||Math.abs(((Number)offset).doubleValue())>315576000000L||((Number)offset).doubleValue()!=((Number)offset).longValue()||source.equals("computer")&&((Number)offset).longValue()!=0)throw new IllegalArgumentException("Clock offset");
  clock24=flag(s,"clock24");mascot=flag(s,"mascot");showDate=flag(s,"showDate");JSONObject n=s.getJSONObject("night");if(n.length()!=3)throw new IllegalArgumentException("Night fields");night=flag(n,"enabled");start=minute(n.getString("start"));end=minute(n.getString("end"));if(night&&start==end)throw new IllegalArgumentException("Night interval");
 }
 public static StandaloneConfig parse(JSONObject s){try{return new StandaloneConfig(s);}catch(Exception e){throw new IllegalArgumentException("Invalid standalone settings",e);}}
 public static StandaloneConfig defaults(){try{return parse(new JSONObject("{\"style\":\"digital\",\"brightness\":30,\"clock24\":true,\"timezone\":\"Europe/London\",\"mascot\":true,\"showDate\":true,\"graceSeconds\":15,\"timeSource\":\"computer\",\"timeOffsetMs\":0,\"night\":{\"enabled\":false,\"start\":\"23:00\",\"end\":\"07:00\"}}"));}catch(Exception e){throw new IllegalStateException(e);}}
 private static String choice(JSONObject s,String key,String... options)throws Exception{Object value=s.get(key);for(String v:options)if(v.equals(value))return v;throw new IllegalArgumentException(key);}
 private static int number(JSONObject s,String key,int lo,int hi)throws Exception{Object v=s.get(key);if(!(v instanceof Number)||((Number)v).doubleValue()!=((Number)v).intValue()||((Number)v).intValue()<lo||((Number)v).intValue()>hi)throw new IllegalArgumentException(key);return ((Number)v).intValue();}
 private static boolean flag(JSONObject s,String key)throws Exception{Object v=s.get(key);if(!(v instanceof Boolean))throw new IllegalArgumentException(key);return (Boolean)v;}
 private static int minute(String s){if(!s.matches("(?:[01][0-9]|2[0-3]):[0-5][0-9]"))throw new IllegalArgumentException("Night time");return Integer.parseInt(s.substring(0,2))*60+Integer.parseInt(s.substring(3));}
 public boolean nightAt(int minute){return night&&(start<end?minute>=start&&minute<end:minute>=start||minute<end);}
}
