package local.ryuo.pinmon;

import org.json.JSONArray;
import org.json.JSONObject;
import java.util.Locale;

/** Independent host/storage cache ages include USB transit and elapsed receipt time. */
public final class HostFrame {
    public final JSONObject system;
    public final JSONArray storage;
    public final GameFrame game;
    private final long receivedAt,hostAge,storageAge,gpuAge;
    private final JSONObject conventional;
    private final boolean usableHost;
    private HostFrame(JSONObject root,long receipt,long transit){
        Object schema=root.opt("studioSchemaVersion");if(!Snapshot.integer(schema)||((Number)schema).longValue()!=1)throw new IllegalArgumentException("Unsupported Studio telemetry");
        receivedAt=receipt;system=object(root,"system");storage=root.optJSONArray("storage")==null?new JSONArray():root.optJSONArray("storage");
        game=new GameFrame(object(root,"gameStatistics"),receipt,transit);
        hostAge=age(system.opt("sourceAgeMs"),transit);storageAge=age(root.opt("storageAgeMs"),transit);
        conventional=object(root,"gpuSensors");gpuAge=age(conventional.opt("sourceAgeMs"),transit);
        usableHost="LIVE".equals(system.opt("status"))&&hasMetrics();
    }
    public static HostFrame parse(String json,long receipt,long transit){try{return new HostFrame(new JSONObject(json),receipt,transit);}catch(Exception e){throw new IllegalArgumentException("Invalid host telemetry",e);}}
    private static long age(Object raw,long transit){if(!Snapshot.integer(raw)||transit<0||transit>86400000)return Long.MAX_VALUE;long a=((Number)raw).longValue();return a<0||a>86400000?Long.MAX_VALUE:a+transit;}
    private boolean fresh(long age,long now){return age<=3000&&now>=receivedAt&&now-receivedAt<=3000-age;}
    public boolean hostLive(long now){return usableHost&&fresh(hostAge,now);}
    public long hostAgeMs(long now){return hostAge==Long.MAX_VALUE||now<receivedAt?Long.MAX_VALUE:hostAge+now-receivedAt;}
    public boolean storageLive(long now){return fresh(storageAge,now)&&validDrive()!=null;}
    public JSONObject drive(long now){return storageLive(now)?validDrive():null;}
    public boolean gpuSensorsLive(long now){if(!"LIVE".equals(conventional.opt("status"))||!fresh(gpuAge,now))return false;JSONObject gpu=object(conventional,"gpu");return Double.isFinite(number(gpu,"temperatureC",0,150))||Double.isFinite(number(gpu,"powerW",0,3000))||Double.isFinite(number(gpu,"utilizationPercent",0,100))||Double.isFinite(number(gpu,"fanPercent",0,100));}
    public JSONObject gpuData(long now){return gpuSensorsLive(now)?object(conventional,"gpu"):new JSONObject();}
    public static JSONObject fan(JSONObject gpu,int channel){JSONArray array=gpu.optJSONArray("fans");if(array!=null)for(int i=0;i<Math.min(array.length(),64);i++){JSONObject f=array.optJSONObject(i);if(f!=null&&Snapshot.integer(f.opt("fan"))&&((Number)f.opt("fan")).intValue()==channel)return f;}return null;}
    public static JSONObject pump(JSONObject system){JSONObject fallback=null;JSONArray fans=system.optJSONArray("fans");if(fans!=null)for(int i=0;i<Math.min(128,fans.length());i++){JSONObject f=fans.optJSONObject(i);if(f==null)continue;String name=f.optString("name","").toLowerCase(Locale.ROOT);if(name.matches(".*water\\s*pump.*"))return f;if(fallback==null&&name.contains("pump"))fallback=f;}return fallback;}
    private JSONObject validDrive(){JSONObject first=null;for(int i=0;i<Math.min(32,storage.length());i++){JSONObject d=storage.optJSONObject(i);if(d==null)continue;double total=number(d,"totalBytes",1,1e16),used=number(d,"usedBytes",0,1e16),free=number(d,"freeBytes",0,1e16);Object id=d.opt("id");if(!(id instanceof String)||((String)id).length()>128||!Double.isFinite(total)||!Double.isFinite(used)||!Double.isFinite(free)||used>total||free>total||used+free>total+1)continue;if(first==null)first=d;if("C:".equals(id))return d;}return first;}
    private boolean hasMetrics(){
        for(String group:new String[]{"cpu","motherboard","memory","disk"}){JSONObject g=object(system,group);for(String key:new String[]{"temperatureC","packageTemperatureC","chipsetTemperatureC","loadPercent","usagePercent","voltageV","powerW","speedMHz","activityPercent"})if(Double.isFinite(number(g,key,0,1e7)))return true;}
        JSONArray fans=system.optJSONArray("fans");if(fans!=null)for(int i=0;i<Math.min(128,fans.length());i++){JSONObject f=fans.optJSONObject(i);if(f!=null&&Double.isFinite(number(f,"rpm",0,100000)))return true;}return false;
    }
    public static JSONObject object(JSONObject o,String key){JSONObject v=o.optJSONObject(key);return v==null?new JSONObject():v;}
    public static double number(JSONObject o,String key,double low,double high){double v=Snapshot.number(o,key);return Double.isFinite(v)&&v>=low&&v<=high?v:Double.NaN;}
}
