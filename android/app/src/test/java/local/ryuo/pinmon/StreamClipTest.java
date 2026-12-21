package local.ryuo.pinmon;
import org.json.*;
import org.junit.Test;
import static org.junit.Assert.*;
public class StreamClipTest {
 private JSONObject clip()throws Exception{return new JSONObject().put("scene","valve-portal").put("sha256","a".repeat(64)).put("url","/api/backgrounds/"+"a".repeat(64)+".webm").put("bytes",1000).put("width",2240).put("height",1080).put("fps",30).put("durationSeconds",12);}
 private String manifest(JSONObject c)throws Exception{return new JSONObject().put("format","ryuo-background-library").put("version",1).put("storage","pc").put("clips",new JSONArray().put(c)).toString();}
 @Test public void localUrlAndNativeDimensions()throws Exception{
  StreamClip c=StreamClip.choose(manifest(clip()),"valve-portal",51010);assertNotNull(c);assertEquals("http://127.0.0.1:51010/api/backgrounds/"+"a".repeat(64)+".webm",c.url);
  assertNull(StreamClip.choose(manifest(clip()),"orbit",51010));assertNull(StreamClip.choose(manifest(clip()),"valve-portal",8765));
 }
 @Test public void rejectsExternalUrlsAndUnboundedMedia()throws Exception{
  for(JSONObject c:new JSONObject[]{clip().put("url","https://example.com/movie.webm"),clip().put("bytes",536870913),clip().put("width",4096),clip().put("fps",1000),clip().put("durationSeconds",601),clip().put("sha256","oops"),clip().put("url",clip().getString("url")+"?x=1")})assertNull(StreamClip.choose(manifest(c),"valve-portal",51010));
 }
 @Test public void malformedCatalogFailsClosed(){assertNull(StreamClip.choose("{}","valve-portal",51010));assertNull(StreamClip.choose("not json","valve-portal",51010));}
 @Test public void acceptsLongPreparedProgramsAndPersonalClips()throws Exception{
  assertNotNull(StreamClip.choose(manifest(clip().put("program",true).put("bytes",800000000).put("durationSeconds",2400).put("loop",false).put("startSeconds",1500).put("playbackId","1".repeat(32))),"valve-portal",51010));
  assertNotNull(StreamClip.choose(manifest(clip().put("durationSeconds",600).put("bytes",536870912)),"valve-portal",51010));
 }
 @Test public void rejectsMalformedPlaybackMetadata()throws Exception{
  for(JSONObject c:new JSONObject[]{clip().put("loop","yes"),clip().put("program","true"),clip().put("startSeconds",-1),clip().put("startSeconds",13),clip().put("playbackId","../bad"),clip().put("program",true).put("durationSeconds",3601),clip().put("program",true).put("bytes",1073741825)})assertNull(StreamClip.choose(manifest(c),"valve-portal",51010));
 }
}
