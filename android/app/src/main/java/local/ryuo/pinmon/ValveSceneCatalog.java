package local.ryuo.pinmon;

import org.json.*;
import java.util.Iterator;

/** Validated declarative illustrations shared with the desktop, without external media. */
public final class ValveSceneCatalog {
    public final JSONObject scenes;
    public ValveSceneCatalog(String json) {
        try {
            if(json.length()>131072)throw new IllegalArgumentException("Artwork too large");
            JSONObject root=new JSONObject(json);
            if(root.getInt("version")!=1||root.getInt("width")!=2240||root.getInt("height")!=1080)throw new IllegalArgumentException("Artwork version");
            scenes=root.getJSONObject("scenes");if(scenes.length()!=11)throw new IllegalArgumentException("Artwork count");
            for(Iterator<String> it=scenes.keys();it.hasNext();) {
                String id=it.next();if(!id.matches("valve-(half-life2?|counter-strike|portal|team-fortress|left4dead|day-of-defeat|dota|alien-swarm|ricochet|deathmatch)"))throw new IllegalArgumentException("Artwork scene");
                JSONObject scene=scenes.getJSONObject(id);JSONArray sky=scene.getJSONArray("sky"),layers=scene.getJSONArray("layers");
                if(sky.length()!=2||layers.length()>32)throw new IllegalArgumentException("Artwork layers");
                for(int i=0;i<2;i++)color(sky.getString(i));
                for(int i=0;i<layers.length();i++) {
                    JSONObject layer=layers.getJSONObject(i);
                    for(String key:new String[]{"x","y","dx","dy","period","phase","opacity","pulse"})number(layer,key,key.equals("period")?.1:key.equals("opacity")||key.equals("pulse")?0:-5000,key.equals("opacity")||key.equals("pulse")?1:5000);
                    JSONArray shapes=layer.getJSONArray("shapes");if(shapes.length()>512)throw new IllegalArgumentException("Artwork shapes");
                    for(int j=0;j<shapes.length();j++) {
                        JSONObject q=shapes.getJSONObject(j);String op=q.getString("op");JSONArray p=q.getJSONArray("p");int count=op.equals("text")?3:op.equals("rect")||op.equals("ellipse")||op.equals("line")?4:op.equals("poly")?0:-1;
                        if(count<0||p.length()>256||(count>0?p.length()!=count:p.length()<6||p.length()%2!=0))throw new IllegalArgumentException("Artwork command");
                        for(int k=0;k<p.length();k++){Object v=p.get(k);if(!(v instanceof Number)||!Double.isFinite(((Number)v).doubleValue())||Math.abs(((Number)v).doubleValue())>5000)throw new IllegalArgumentException("Artwork point");}
                        color(q.getString("color"));if(q.has("a"))number(q,"a",0,1);if(q.has("width"))number(q,"width",.1,100);
                        if(op.equals("text")&&q.getString("text").length()>100)throw new IllegalArgumentException("Artwork label");
                    }
                }
            }
        }catch(Exception ex){throw new IllegalArgumentException("Invalid game artwork",ex);}
    }
    private static void color(String value){if(!value.matches("#[0-9a-fA-F]{6}"))throw new IllegalArgumentException("Artwork color");}
    private static void number(JSONObject object,String key,double min,double max) throws JSONException {Object value=object.get(key);if(!(value instanceof Number))throw new IllegalArgumentException("Artwork number");double d=((Number)value).doubleValue();if(!Double.isFinite(d)||d<min||d>max)throw new IllegalArgumentException("Artwork bounds");}
    public static float[] frame(JSONObject layer,double time,float motion,boolean paused) {
        double t=paused||!Double.isFinite(time)?0:Math.max(0,time),strength=Float.isFinite(motion)?Math.max(0,Math.min(100,motion))/100.0:0;
        double phase=t*Math.PI*2/layer.optDouble("period",31)+layer.optDouble("phase",0),s=Math.sin(phase);
        return new float[]{(float)(layer.optDouble("x",0)+s*layer.optDouble("dx",0)*strength),(float)(layer.optDouble("y",0)+Math.sin(phase*.83)*layer.optDouble("dy",0)*strength),(float)Math.max(0,Math.min(1,layer.optDouble("opacity",1)+s*layer.optDouble("pulse",0)*strength))};
    }
}
