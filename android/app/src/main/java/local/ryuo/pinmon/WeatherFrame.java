package local.ryuo.pinmon;

import java.util.Locale;
import java.util.TimeZone;
import java.util.ArrayList;
import org.json.JSONObject;

/** Forecast age is independent of hardware telemetry and cannot be refreshed by replay. */
public final class WeatherFrame {
    public static final double MAX_AGE=2700000;
    public final String status;
    public final JSONObject location;
    public final long receivedAt;
    public final double observedAt,temperatureC,feelsLikeC,highC,lowC,humidity,windKph;
    public final int code;
    public final boolean isDay;
    private double origin;
    private final boolean metadata,usable;

    private WeatherFrame(JSONObject root,long receipt,long transit) {
        if(!Snapshot.integer(root.opt("studioSchemaVersion"))||((Number)root.opt("studioSchemaVersion")).longValue()!=1||receipt<0||transit<0||transit>86400000)throw new IllegalArgumentException("Invalid weather envelope");
        JSONObject packet=root.optJSONObject("weather");
        if(packet==null||!Snapshot.integer(packet.opt("schemaVersion"))||((Number)packet.opt("schemaVersion")).longValue()!=1)throw new IllegalArgumentException("Unsupported weather");
        status=packet.optString("status","");
        if(!status.matches("LIVE|OFF|NOT_CONFIGURED|LOADING|UNAVAILABLE|STALE"))throw new IllegalArgumentException("Invalid weather state");
        Object rawLocation=packet.opt("location");location=rawLocation instanceof JSONObject?checkedLocation((JSONObject)rawLocation):null;
        receivedAt=receipt;double age=Snapshot.number(packet,"ageMs");observedAt=Snapshot.number(packet,"observedAtMs");
        metadata=location!=null&&Double.isFinite(age)&&age>=0&&age<=1e12&&Double.isFinite(observedAt)&&observedAt>=0&&observedAt<=1e15;
        origin=metadata?receipt-age-transit:Double.NEGATIVE_INFINITY;
        JSONObject data=packet.optJSONObject("data");usable=status.equals("LIVE");
        if(usable){
            if(!metadata||data==null)throw new IllegalArgumentException("Missing forecast data");
            temperatureC=required(data,"temperatureC",-100,80);feelsLikeC=required(data,"feelsLikeC",-120,100);
            highC=required(data,"highC",-100,80);lowC=required(data,"lowC",-100,80);humidity=required(data,"humidityPct",0,100);windKph=required(data,"windKph",0,500);
            Object c=data.opt("weatherCode"),day=data.opt("isDay");
            if(!Snapshot.integer(c)||!(day instanceof Boolean))throw new IllegalArgumentException("Invalid weather code/day");
            long rawCode=((Number)c).longValue();if(rawCode<0||rawCode>99)throw new IllegalArgumentException("Invalid weather code");code=(int)rawCode;isDay=(Boolean)day;
            if(effect().equals("none")||lowC>highC)throw new IllegalArgumentException("Unknown forecast condition/range");
        }else{temperatureC=feelsLikeC=highC=lowC=humidity=windKph=Double.NaN;code=-1;isDay=true;}
    }
    public static WeatherFrame parse(String json,long receipt,long transit){try{return new WeatherFrame(new JSONObject(json),receipt,transit);}catch(Exception e){throw new IllegalArgumentException("Invalid weather frame",e);}}
    private static double required(JSONObject data,String key,double low,double high){double v=Snapshot.number(data,key);if(!Double.isFinite(v)||v<low||v>high)throw new IllegalArgumentException("Invalid weather "+key);return v;}
    public static JSONObject checkedLocation(JSONObject location){
        if(location==null||location.length()!=6)throw new IllegalArgumentException("Invalid weather location");
        for(String key:new String[]{"name","region","country","timezone"}){Object raw=location.opt(key);if(!(raw instanceof String)||((String)raw).length()>100||((String)raw).chars().anyMatch(c->c<32))throw new IllegalArgumentException("Invalid location "+key);}
        String zone=location.optString("timezone");if(location.optString("name").trim().isEmpty()||!TimeZone.getTimeZone(zone).getID().equals(zone))throw new IllegalArgumentException("Invalid location name/timezone");
        required(location,"latitude",-90,90);required(location,"longitude",-180,180);return location;
    }
    static boolean sameLocation(JSONObject a,JSONObject b){
        if(a==null||b==null)return false;
        for(String key:new String[]{"name","region","country","timezone"})if(!a.optString(key).equals(b.optString(key)))return false;
        return Snapshot.number(a,"latitude")==Snapshot.number(b,"latitude")&&Snapshot.number(a,"longitude")==Snapshot.number(b,"longitude");
    }
    public double ageMs(long now){return now<receivedAt?Double.POSITIVE_INFINITY:Math.max(0,now-origin);}
    public boolean live(SceneProfile profile,long now){return usable&&sameLocation(location,profile.weatherLocation)&&ageMs(now)<=MAX_AGE;}
    public double convert(double value,SceneProfile profile){return profile.weatherUnits.equals("fahrenheit")?value*9/5+32:value;}
    public double temperature(SceneProfile profile){return convert(temperatureC,profile);}
    public static String units(SceneProfile profile){return profile.weatherUnits.equals("fahrenheit")?"°F":"°C";}
    public String effect(){
        switch(code){case 0:case 1:return isDay?"sun":"night";case 2:return "partly";case 3:return "clouds";case 45:case 48:return "fog";case 51:case 53:case 55:case 56:case 57:case 61:case 63:case 65:case 66:case 67:case 80:case 81:case 82:return "rain";case 71:case 73:case 75:case 77:case 85:case 86:return "snow";case 95:case 96:case 97:case 99:return "storm";default:return "none";}
    }
    public String condition(){
        switch(code){case 0:return isDay?"Clear sky":"Clear night";case 1:return isDay?"Mainly clear":"Clear night";case 2:return "Partly cloudy";case 3:return "Overcast";case 45:return "Fog";case 48:return "Freezing fog";case 51:return "Light drizzle";case 53:return "Drizzle";case 55:return "Dense drizzle";case 56:case 57:return "Freezing drizzle";case 61:return "Light rain";case 63:return "Rain";case 65:return "Heavy rain";case 66:return "Freezing rain";case 67:return "Heavy freezing rain";case 71:return "Light snow";case 73:return "Snow";case 75:return "Heavy snow";case 77:return "Snow grains";case 80:case 81:return "Rain showers";case 82:return "Heavy showers";case 85:return "Snow showers";case 86:return "Heavy snow showers";case 95:return "Thunderstorm";case 96:case 99:return "Thunderstorm & hail";case 97:return "Heavy thunderstorm";default:return "Weather unavailable";}
    }
    public static final class History {
        private WeatherFrame current;
        private final ArrayList<WeatherFrame> frontiers=new ArrayList<>();
        private double forgottenThrough=-1;
        public void accept(WeatherFrame frame){
            if(frame!=null&&frame.metadata){
                int index=-1;
                for(int i=0;i<frontiers.size();i++)if(sameLocation(frame.location,frontiers.get(i).location)){index=i;break;}
                if(index>=0){
                    WeatherFrame previous=frontiers.get(index);
                    if(frame.observedAt<previous.observedAt)frame.origin=Double.NEGATIVE_INFINITY;
                    else{
                        if(frame.observedAt==previous.observedAt)frame.origin=Math.min(frame.origin,previous.origin);
                        frontiers.set(index,frame);
                    }
                }else{
                    // Bounded history must fail closed after eviction, never give old data a new age.
                    if(frontiers.size()==32)forgottenThrough=Math.max(forgottenThrough,frontiers.remove(0).observedAt);
                    if(frame.observedAt<=forgottenThrough)frame.origin=Double.NEGATIVE_INFINITY;
                    else frontiers.add(frame);
                }
            }
            current=frame;
        }
        public void disconnected(){current=null;}
        public WeatherFrame frame(){return current;}
        public boolean live(SceneProfile profile,long now){return current!=null&&current.live(profile,now);}
        public String status(SceneProfile profile,long now){if(profile.weatherLocation==null)return "NOT_CONFIGURED";if(current==null)return "UNAVAILABLE";if(!sameLocation(current.location,profile.weatherLocation))return "LOADING";if(current.usable&&current.ageMs(now)>MAX_AGE)return "STALE";return current.status;}
        public String description(SceneProfile profile,long now){return live(profile,now)?"Weather LIVE "+profile.weatherLocation.optString("name")+" "+String.format(Locale.US,"%.1f",current.temperature(profile))+" "+units(profile)+" "+current.condition()+".":"Weather "+status(profile,now)+". Forecast values cleared.";}
    }
}
