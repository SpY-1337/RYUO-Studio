package local.ryuo.pinmon;

import org.json.JSONObject;

/** Validated saved appearance and unwrapped panel geometry; no device commands. */
public final class SceneProfile {
    public static final float WIDTH=2240, HEIGHT=1080;
    public final String scene,accent,side,fold;
    public final float front,bend,contrast,motion;
    public final boolean paused,guides,pins,gpu,cpu,board,companion;
    public final String weatherUnits;
    public final boolean weatherEffects;
    public final JSONObject weatherLocation;
    public final WidgetLayout layout;

    private SceneProfile(JSONObject s) {
        scene=choice(s,"scene","orbit","rain","race","crimson","weather","valve-half-life","valve-half-life2","valve-counter-strike","valve-portal","valve-team-fortress","valve-left4dead","valve-day-of-defeat","valve-dota","valve-alien-swarm","valve-ricochet","valve-deathmatch");accent=choice(s,"accent","mint","blue","amber");
        side=choice(s,"side","storage","weather","ambient");fold=choice(s,"fold","right","left");
        front=number(s,"front",52,76);bend=number(s,"bend",4,24);
        if(front+bend>88)throw new IllegalArgumentException("Side must retain 12 percent");
        contrast=number(s,"contrast",35,95);motion=number(s,"motion",0,100);paused=flag(s,"paused");guides=flag(s,"guides");
        JSONObject w=s.optJSONObject("widgets");if(w==null)throw new IllegalArgumentException("Missing widgets");
        pins=flag(w,"pins");gpu=flag(w,"gpu");cpu=flag(w,"cpu");board=flag(w,"board");companion=flag(w,"side");
        layout=s.has("layout")?WidgetLayout.parse(s.optJSONObject("layout")):WidgetLayout.defaults();
        if(s.has("weather")){
            JSONObject weather=s.optJSONObject("weather");if(weather==null||weather.length()!=3||!weather.has("location"))throw new IllegalArgumentException("Invalid weather settings");
            weatherUnits=choice(weather,"units","celsius","fahrenheit");weatherEffects=flag(weather,"effects");
            Object raw=weather.opt("location");if(raw==JSONObject.NULL)weatherLocation=null;else if(raw instanceof JSONObject)weatherLocation=WeatherFrame.checkedLocation((JSONObject)raw);else throw new IllegalArgumentException("Invalid weather location");
        }else{weatherUnits="celsius";weatherEffects=true;weatherLocation=null;}
    }
    public static SceneProfile parse(String json) {
        try {
            JSONObject r=new JSONObject(json);Object version=r.opt("version");Object error=r.opt("settingsError");
            if(!"ryuo-studio".equals(r.opt("format"))||!Snapshot.integer(version)||((Number)version).longValue()!=1||r.optJSONObject("settings")==null)
                throw new IllegalArgumentException("Unsupported Studio settings");
            if(error!=null&&error!=JSONObject.NULL&&(!(error instanceof String)||!((String)error).isEmpty()))throw new IllegalArgumentException("Studio settings need attention");
            return new SceneProfile(r.getJSONObject("settings"));
        }catch(Exception e){throw new IllegalArgumentException("Invalid Studio profile",e);}
    }
    public static SceneProfile defaults() {
        return parse("{\"format\":\"ryuo-studio\",\"version\":1,\"settings\":{\"scene\":\"orbit\",\"accent\":\"mint\",\"side\":\"storage\",\"front\":60,\"bend\":22,\"fold\":\"right\",\"contrast\":76,\"motion\":35,\"paused\":false,\"guides\":true,\"widgets\":{\"pins\":true,\"gpu\":true,\"cpu\":true,\"board\":true,\"side\":true}}}");
    }
    private static float number(JSONObject s,String key,float low,float high){double n=Snapshot.number(s,key);if(!Double.isFinite(n)||n<low||n>high)throw new IllegalArgumentException("Invalid "+key);return(float)n;}
    private static boolean flag(JSONObject s,String key){Object value=s.opt(key);if(!(value instanceof Boolean))throw new IllegalArgumentException("Invalid "+key);return(Boolean)value;}
    private static String choice(JSONObject s,String key,String... choices){Object v=s.opt(key);for(String c:choices)if(c.equals(v))return c;throw new IllegalArgumentException("Invalid "+key);}
    public float frontPixels(){return WIDTH*front/100;}
    public float[] weatherBounds(){float width=WIDTH-frontPixels(),start=fold.equals("left")?0:frontPixels();return new float[]{start,0,start+width,HEIGHT};}
    public float frontStart(){return fold.equals("left")?WIDTH-frontPixels():0;}
    public float sideStart(){return fold.equals("left")?0:WIDTH*(front+bend)/100;}
    public float sidePixels(){return WIDTH*(100-front-bend)/100;}
    public static float cardX(int i){return 466+(i%3)*293;}
    public static float cardY(int i){return 287+(i/3)*181;}
    public boolean weatherVisible(){return scene.equals("weather")||(layout.custom?layout.weatherVisible():companion&&side.equals("weather"));}
    public float[] pinBounds(int i){if(i<0||i>5)throw new IllegalArgumentException("Invalid pin index");if(layout.custom)return layout.pinBounds(i);float scale=frontPixels()/1440;return new float[]{frontStart()+cardX(i)*scale,cardY(i),frontStart()+(cardX(i)+275)*scale,cardY(i)+161};}
}
