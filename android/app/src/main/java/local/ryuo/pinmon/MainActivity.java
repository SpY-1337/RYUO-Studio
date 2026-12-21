package local.ryuo.pinmon;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.*;
import android.util.Log;
import android.view.View;
import android.view.WindowManager;
import android.widget.FrameLayout;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.*;
import org.json.JSONObject;

public final class MainActivity extends Activity {
    private DashboardView dashboard;
    private StreamBackdrop movie;
    private TelemetryPolling polling;
    private final Handler ui=new Handler(Looper.getMainLooper());
    private final PollEpoch epoch=new PollEpoch();
    private int studioPort;
    private boolean visible;
    private StandaloneView standalone;
    private StandaloneConfig standbyConfig=StandaloneConfig.defaults();
    private StandaloneClock standbyClock;
    private StandaloneConnection connection;
    private StandaloneCache companion;
    private SharedPreferences preferences;
    private SceneProfile geometry;
    private String standbyJson,geometryJson;
    private long persisted;
    private boolean offline;
    private final Runnable standbyWatch=new Runnable(){public void run(){
        if(!visible)return;long now=SystemClock.elapsedRealtime();boolean next=connection.offline(now,standbyConfig.graceSeconds);
        standalone.configure(standbyConfig,geometry,companion.file());standalone.setActive(next);
        WindowManager.LayoutParams attributes=getWindow().getAttributes();float brightness=next?(standalone.blank()?0:standbyConfig.brightness/100f):-1;
        if(Math.abs(attributes.screenBrightness-brightness)>.001f){attributes.screenBrightness=brightness;getWindow().setAttributes(attributes);}
        if(next!=offline){offline=next;dashboard.setActive(!next);movie.setActive(!next);}
        if(now-persisted>=60000)persistStandby();ui.postDelayed(this,500);
    }};
    @Override public void onCreate(Bundle state){
        super.onCreate(state);getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_FULLSCREEN|View.SYSTEM_UI_FLAG_HIDE_NAVIGATION|View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY|View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN|View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION|View.SYSTEM_UI_FLAG_LAYOUT_STABLE);
        SceneProfile fallback=SceneProfile.defaults();
        try(InputStream input=getAssets().open("calibration.json")){fallback=SceneProfile.parse(read(input,16384,0));}catch(Exception error){Log.w("RyuoStudio","Using calibrated fallback profile",error);}
        preferences=getSharedPreferences("standalone",MODE_PRIVATE);
        geometryJson=preferences.getString("geometry",null);try{if(geometryJson!=null)fallback=SceneProfile.parse(geometryJson);}catch(Exception ignored){geometryJson=null;}
        geometry=fallback;standbyJson=preferences.getString("settings",null);try{if(standbyJson!=null)standbyConfig=StandaloneConfig.parse(new JSONObject(standbyJson));}catch(Exception ignored){standbyJson=null;}
        standbyClock=StandaloneClock.restore(preferences.getLong("utc",0),preferences.getLong("wall",0),System.currentTimeMillis(),SystemClock.elapsedRealtime());connection=new StandaloneConnection(SystemClock.elapsedRealtime());
        companion=new StandaloneCache(this);companion.restore(preferences.getString("companion",null));standalone=new StandaloneView(this,standbyClock);
        dashboard=new DashboardView(this,fallback);movie=new StreamBackdrop(this,dashboard::setStreamVisible);
        FrameLayout layers=new FrameLayout(this);layers.addView(movie,new FrameLayout.LayoutParams(-1,-1));layers.addView(dashboard,new FrameLayout.LayoutParams(-1,-1));layers.addView(standalone,new FrameLayout.LayoutParams(-1,-1));setContentView(layers);studioPort=port(getIntent());
    }
    private static int port(Intent intent){int p=intent==null?0:intent.getIntExtra("studio_port",0);return p>=1024&&p<=65535&&p!=8765?p:0;}
    @Override protected void onStart(){super.onStart();visible=true;startPolling();dashboard.setActive(true);movie.setActive(true);ui.post(standbyWatch);}
    @Override protected void onStop(){visible=false;ui.removeCallbacks(standbyWatch);persistStandby();standalone.setActive(false);epoch.end();if(polling!=null)polling.shutdownNow();dashboard.setActive(false);movie.setActive(false);super.onStop();}
    @Override protected void onNewIntent(Intent intent){super.onNewIntent(intent);setIntent(intent);studioPort=port(intent);dashboard.hostDisconnected();movie.sourceLost();if(visible){epoch.end();if(polling!=null)polling.shutdownNow();startPolling();}}
    private void startPolling(){long generation=epoch.begin();int selectedPort=studioPort;polling=new TelemetryPolling(()->pollGpu(generation),selectedPort==0?null:()->pollHost(generation,selectedPort),selectedPort==0?null:()->pollConfiguration(generation,selectedPort));}
    private void pollGpu(long generation){long start=SystemClock.elapsedRealtime();try{String json=request(8765,"/api/snapshot");long received=SystemClock.elapsedRealtime();Snapshot value=Snapshot.parse(json,received,received-start);ui.post(()->{if(epoch.accepts(generation))dashboard.accept(value);});}catch(Exception error){ui.post(()->{if(epoch.accepts(generation))dashboard.disconnected();});}}
    private void pollHost(long generation,int selectedPort){
        long start=SystemClock.elapsedRealtime();try{String json=request(selectedPort,"/api/snapshot");long received=SystemClock.elapsedRealtime();HostFrame h=null;WeatherFrame w=null;
            if(new JSONObject(json).optInt("studioSchemaVersion")!=1)throw new IOException("Invalid Studio source");
            try{h=HostFrame.parse(json,received,received-start);}catch(IllegalArgumentException ignored){}
            try{w=WeatherFrame.parse(json,received,received-start);}catch(IllegalArgumentException ignored){}
            HostFrame frame=h;WeatherFrame weather=w;ui.post(()->{if(epoch.accepts(generation)){connection.success(received);dashboard.acceptHost(frame);dashboard.acceptWeather(weather);}});
        }catch(Exception error){ui.post(()->{if(epoch.accepts(generation))dashboard.hostDisconnected();});}
    }
    private void pollConfiguration(long generation,int selectedPort){
        try{String exported=request(selectedPort,"/api/export");SceneProfile profile=SceneProfile.parse(exported);String encoded=new JSONObject().put("format","ryuo-studio").put("version",1).put("settings",new JSONObject(exported).getJSONObject("settings")).toString();StreamClip selected=null;try{selected=StreamClip.choose(request(selectedPort,"/api/backgrounds"),profile.scene,selectedPort);}catch(Exception ignored){}StreamClip clip=selected;ui.post(()->{if(epoch.accepts(generation)){geometry=profile;if(!encoded.equals(geometryJson)){geometryJson=encoded;persistStandby();}dashboard.acceptProfile(profile);movie.configure(profile,clip);}});}catch(Exception ignored){/* Keep validated appearance; stream watchdog returns to the local background. */}
        try{long began=SystemClock.elapsedRealtime();JSONObject packet=new JSONObject(request(selectedPort,"/api/standalone/device"));if(!"ryuo-standalone".equals(packet.optString("format"))||packet.optInt("version")!=1||!packet.isNull("error"))throw new IOException("Invalid standby packet");JSONObject settings=packet.getJSONObject("settings");StandaloneConfig checked=StandaloneConfig.parse(settings);String encoded=settings.toString();long received=SystemClock.elapsedRealtime(),utc=packet.getLong("utcMs")+(received-began)/2;JSONObject mascot=packet.optJSONObject("mascot");ui.post(()->{if(epoch.accepts(generation)){try{standbyClock.sync(utc,received);standbyConfig=checked;if(!encoded.equals(standbyJson)){standbyJson=encoded;persistStandby();}if(mascot!=null&&checked.mascot)companion.ensure(mascot,selectedPort);}catch(IllegalArgumentException ignored){}}});}catch(Exception ignored){/* Local preferences and clock continue without the PC. */}
    }
    private void persistStandby(){if(preferences==null||standbyClock==null)return;persisted=SystemClock.elapsedRealtime();SharedPreferences.Editor edit=preferences.edit().putLong("utc",standbyClock.now(persisted)).putLong("wall",System.currentTimeMillis());if(standbyJson!=null)edit.putString("settings",standbyJson);if(geometryJson!=null)edit.putString("geometry",geometryJson);if(companion!=null&&companion.hash()!=null)edit.putString("companion",companion.hash());edit.apply();}
    private String request(int p,String path)throws Exception{
        HttpURLConnection connection=(HttpURLConnection)new URL("http://127.0.0.1:"+p+path).openConnection();long start=SystemClock.elapsedRealtime();
        try{connection.setConnectTimeout(1000);connection.setReadTimeout(900);connection.setInstanceFollowRedirects(false);connection.setUseCaches(false);if(connection.getResponseCode()!=200)throw new IOException("PC source unavailable");try(InputStream input=connection.getInputStream()){return read(input,65536,start);}}finally{connection.disconnect();}
    }
    private static String read(InputStream input,int limit,long started)throws IOException{
        ByteArrayOutputStream output=new ByteArrayOutputStream();byte[] bytes=new byte[2048];int count;
        while((count=input.read(bytes))!=-1){if(output.size()+count>limit||Thread.currentThread().isInterrupted()||(started>0&&SystemClock.elapsedRealtime()-started>2500))throw new IOException("Source response exceeds bounds");output.write(bytes,0,count);}
        return output.toString(StandardCharsets.UTF_8.name());
    }
}
