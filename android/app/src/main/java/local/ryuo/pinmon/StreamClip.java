package local.ryuo.pinmon;
import org.json.*;

/** Only fixed immutable PC-hosted media paths are accepted; no external URL input. */
public final class StreamClip {
 public final String url;
 public final String playbackId;
 public final boolean local,program,loop;
 public final double startSeconds;
 private StreamClip(String url,boolean local,boolean program,boolean loop,double start,String playbackId){this.url=url;this.local=local;this.program=program;this.loop=loop;this.startSeconds=start;this.playbackId=playbackId;}
 static StreamClip local(java.io.File file){return new StreamClip(file.getAbsolutePath(),true,false,true,0,"");}
 boolean samePlayback(StreamClip next){return next!=null&&url.equals(next.url)&&playbackId.equals(next.playbackId);}
 float speed(float motion){return program?1:Math.max(.25f,Math.min(1.5f,motion/100*1.5f));}
 private static boolean number(JSONObject o,String key,double lo,double hi){Object v=o.opt(key);return v instanceof Number&&Double.isFinite(((Number)v).doubleValue())&&((Number)v).doubleValue()>=lo&&((Number)v).doubleValue()<=hi;}
 public static StreamClip choose(String json,String scene,int port){
  if(port<1024||port>65535||port==8765||json==null||json.length()>65536||scene==null||!scene.matches("(?:valve-[a-z0-9-]{1,40}|orbit|rain|race|crimson|weather)"))return null;
  try{
   JSONObject m=new JSONObject(json);JSONArray clips=m.optJSONArray("clips");
   if(!"ryuo-background-library".equals(m.optString("format"))||m.optInt("version")!=1||!"pc".equals(m.optString("storage"))||clips==null||clips.length()>32)return null;
   StreamClip found=null;
   for(int i=0;i<clips.length();i++){
    JSONObject c=clips.getJSONObject(i);String id=c.optString("scene"),sha=c.optString("sha256"),path="/api/backgrounds/"+sha+".webm";
    boolean program=Boolean.TRUE.equals(c.opt("program"));double duration=c.optDouble("durationSeconds",Double.NaN);
    if(!id.matches("(?:valve-[a-z0-9-]{1,40}|orbit|rain|race|crimson|weather)")||!sha.matches("[a-f0-9]{64}")||!path.equals(c.optString("url"))||!number(c,"bytes",1,program?1073741824:536870912)||c.optDouble("bytes")%1!=0||!number(c,"width",2240,2240)||!number(c,"height",1080,1080)||!number(c,"fps",1,60)||!number(c,"durationSeconds",1,program?3600:600)||c.has("program")&&!(c.opt("program") instanceof Boolean)||c.has("loop")&&!(c.opt("loop") instanceof Boolean)||c.has("startSeconds")&&!number(c,"startSeconds",0,duration)||c.has("playbackId")&&!(c.opt("playbackId") instanceof String&&c.getString("playbackId").matches("[a-f0-9]{32}")))return null;
    if(id.equals(scene)){if(found!=null)return null;found=new StreamClip("http://127.0.0.1:"+port+path,false,program,c.optBoolean("loop",true),Math.min(c.optDouble("startSeconds",0),duration-.04),c.optString("playbackId",""));}
   }
   return found;
  }catch(Exception ignored){return null;}
 }
}
