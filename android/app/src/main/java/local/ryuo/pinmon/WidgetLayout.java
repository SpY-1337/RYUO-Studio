package local.ryuo.pinmon;

import org.json.JSONArray;
import org.json.JSONObject;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** The same bounded panel-pixel contract as the host; no commands or sensor guesses. */
public final class WidgetLayout {
    public final boolean custom;
    public final List<Widget> widgets;
    public static final class Widget {
        public final String id,type,title,style,sensor,channel;
        public final float x,y,w,h,textScale;
        public final int pin;
        private Widget(JSONObject item) {
            type=string(item,"type");int[] minimum=minimum(type);
            if(item.length()!=(type.equals("pin")||type.equals("pin-group")||type.equals("metric")||type.equals("system-fan")?9:8))throw new IllegalArgumentException("Invalid widget fields");
            for(String key:new String[]{"id","type","title","x","y","w","h","textScale"})if(!item.has(key))throw new IllegalArgumentException("Missing widget field");
            // Eight common fields, plus a pin channel for pin cards.
            id=string(item,"id");title=string(item,"title");
            if(!id.matches("[a-z0-9-]{1,60}")||title.codePointCount(0,title.length())<1||title.codePointCount(0,title.length())>45||title.chars().anyMatch(c->c<32||c==127))throw new IllegalArgumentException("Invalid widget text");
            double dx=required(item,"x",0,2240),dy=required(item,"y",0,1080),dw=required(item,"w",minimum[0],2240),dh=required(item,"h",minimum[1],1080);
            if(dx+dw>2240.001||dy+dh>1080.001)throw new IllegalArgumentException("Widget outside panel");
            x=(float)dx;y=(float)dy;w=(float)dw;h=(float)dh;textScale=(float)required(item,"textScale",70,160);
            Object pinChannel=item.opt("pin");
            if(type.equals("pin")){if(!Snapshot.integer(pinChannel)||((Number)pinChannel).longValue()<1||((Number)pinChannel).longValue()>6)throw new IllegalArgumentException("Invalid pin");pin=((Number)pinChannel).intValue();}
            else{if(item.has("pin"))throw new IllegalArgumentException("Unexpected pin");pin=0;}
            if(type.equals("pin-group")){style=string(item,"style");if(!style.matches("matrix|bars|connector|dials|columns|thermal"))throw new IllegalArgumentException("Invalid pin style");}
            else{if(item.has("style"))throw new IllegalArgumentException("Unexpected style");style="";}
            if(type.equals("metric")){sensor=string(item,"sensor");if(!SensorCatalog.valid(sensor))throw new IllegalArgumentException("Invalid sensor");}else{if(item.has("sensor"))throw new IllegalArgumentException("Unexpected sensor");sensor="";}
            if(type.equals("system-fan")){channel=string(item,"channel");if(channel.codePointCount(0,channel.length())<1||channel.codePointCount(0,channel.length())>80||channel.chars().anyMatch(c->c<32||c==127))throw new IllegalArgumentException("Invalid fan channel");}else{if(item.has("channel"))throw new IllegalArgumentException("Unexpected channel");channel="";}
        }
        public float[] bounds(){return new float[]{x,y,x+w,y+h};}
    }
    private WidgetLayout(boolean custom,List<Widget> widgets){this.custom=custom;this.widgets=Collections.unmodifiableList(widgets);}
    public static WidgetLayout defaults(){return new WidgetLayout(false,new ArrayList<>());}
    public static WidgetLayout parse(JSONObject value){
        if(value==null||value.length()!=3||!Snapshot.integer(value.opt("version"))||((Number)value.opt("version")).longValue()!=1)throw new IllegalArgumentException("Invalid layout version");
        String mode=string(value,"mode");if(!mode.equals("default")&&!mode.equals("custom"))throw new IllegalArgumentException("Invalid layout mode");
        JSONArray array=value.optJSONArray("widgets");if(array==null||array.length()>40||mode.equals("default")&&array.length()>0)throw new IllegalArgumentException("Invalid widgets");
        ArrayList<Widget> widgets=new ArrayList<>();Set<String> ids=new HashSet<>();
        for(int i=0;i<array.length();i++){JSONObject item=array.optJSONObject(i);if(item==null)throw new IllegalArgumentException("Invalid widget");Widget w=new Widget(item);if(!ids.add(w.id))throw new IllegalArgumentException("Duplicate widget");widgets.add(w);}
        return new WidgetLayout(mode.equals("custom"),widgets);
    }
    private static String string(JSONObject obj,String key){Object value=obj.opt(key);if(!(value instanceof String))throw new IllegalArgumentException("Invalid "+key);return(String)value;}
    private static double required(JSONObject obj,String key,double min,double max){double n=Snapshot.number(obj,key);if(!Double.isFinite(n)||n<min||n>max)throw new IllegalArgumentException("Invalid "+key);return n;}
    private static int[] minimum(String type){switch(type){
        case "metric":return new int[]{180,110};case "system-fan":return new int[]{230,110};case "pin-group":return new int[]{540,340};case "pin":return new int[]{150,120};case "temperature":return new int[]{180,130};case "power":return new int[]{180,110};case "fans":return new int[]{190,110};case "connector":return new int[]{350,70};case "cpu":case "board":return new int[]{180,95};case "pump":return new int[]{230,95};case "weather":return new int[]{180,300};case "storage":return new int[]{180,130};case "clock":return new int[]{180,110};default:throw new IllegalArgumentException("Unknown widget type");}}
    public float[] pinBounds(int index){if(index<0||index>5)throw new IllegalArgumentException("Invalid pin index");for(Widget w:widgets)if(w.type.equals("pin-group")||w.type.equals("pin")&&w.pin==index+1)return w.bounds();return null;}
    public boolean weatherVisible(){for(Widget w:widgets)if(w.type.equals("weather"))return true;return false;}
    public String description(){if(!custom)return "Layout default.";StringBuilder out=new StringBuilder("Layout custom, ").append(widgets.size()).append(" widgets.");for(Widget w:widgets)out.append(' ').append(w.id).append('[').append(w.x).append(',').append(w.y).append(',').append(w.w).append(',').append(w.h).append("]");return out.toString();}
}
