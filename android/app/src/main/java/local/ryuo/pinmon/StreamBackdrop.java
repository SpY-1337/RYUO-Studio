package local.ryuo.pinmon;
import android.content.Context;
import android.graphics.Matrix;
import android.graphics.SurfaceTexture;
import android.media.MediaPlayer;
import android.media.PlaybackParams;
import android.os.*;
import android.provider.Settings;
import android.util.Log;
import android.view.Surface;
import android.view.TextureView;

/** Platform decoding into a separate background texture; no file cache or sensor work. */
public final class StreamBackdrop extends TextureView implements TextureView.SurfaceTextureListener {
 public interface Listener{void visible(boolean ready);}
 private final Handler ui=new Handler(Looper.getMainLooper());
 private final Listener listener;
 private MediaPlayer player;
 private Surface surface;
 private SceneProfile profile=SceneProfile.defaults();
 private StreamClip clip;
 private boolean active,ready,playing,ended;
 private long configured,progress,started,retry;
 private int position=-1;
 private final Runnable watch=new Runnable(){public void run(){
  if(!active)return;long now=SystemClock.elapsedRealtime();
  if((clip==null||!clip.local)&&now-configured>4500){close();clip=null;}
  else if(player==null){if(now>=retry)open();}
  else try{
   if(ready){int p=player.getCurrentPosition();if(p!=position||!moving()){position=p;progress=now;}if(now-progress>3000)failed();else motion();}
   else if(now-started>3500)failed();
  }catch(RuntimeException error){failed();}
  ui.postDelayed(this,250);
 }};
 public StreamBackdrop(Context context,Listener listener){super(context);this.listener=listener;setSurfaceTextureListener(this);setOpaque(false);setAlpha(0);}
 public void configure(SceneProfile profile,StreamClip next){
  boolean changed=clip==null?next!=null:!clip.samePlayback(next);this.profile=profile;configured=SystemClock.elapsedRealtime();
  Matrix transform=new Matrix();if(profile.fold.equals("left"))transform.setScale(-1,1,getWidth()/2f,getHeight()/2f);setTransform(transform);
  if(changed){close();retry=0;}clip=next;if(active&&player==null&&SystemClock.elapsedRealtime()>=retry)open();else if(ready)motion();
 }
 public void sourceLost(){clip=null;close();}
 public void setActive(boolean value){active=value;ui.removeCallbacks(watch);if(value){ui.post(watch);}else close();}
 private boolean moving(){return active&&!ended&&!profile.paused&&profile.motion>0&&Settings.Global.getFloat(getContext().getContentResolver(),Settings.Global.ANIMATOR_DURATION_SCALE,1)!=0;}
 private void visible(boolean value){if(ready!=value){ready=value;animate().cancel();if(value){if(Settings.Global.getFloat(getContext().getContentResolver(),Settings.Global.ANIMATOR_DURATION_SCALE,1)==0)setAlpha(1);else animate().alpha(1).setDuration(900).setInterpolator(new android.view.animation.AccelerateDecelerateInterpolator()).start();}else setAlpha(0);listener.visible(value);}}
 private void open(){
  if(!active||!isAvailable()||clip==null||player!=null||!clip.local&&SystemClock.elapsedRealtime()-configured>4500)return;
  try{
   started=SystemClock.elapsedRealtime();progress=started;position=-1;ended=false;surface=new Surface(getSurfaceTexture());MediaPlayer p=new MediaPlayer();player=p;p.setSurface(surface);p.setVolume(0,0);p.setLooping(clip.loop);
   p.setOnPreparedListener(mp->{if(player!=mp)return;try{if(clip.startSeconds>0){mp.setOnSeekCompleteListener(seeked->{if(player!=seeked)return;seeked.setOnSeekCompleteListener(null);start(seeked);});mp.seekTo(Math.max(0,Math.min(Math.round(clip.startSeconds*1000),mp.getDuration()-40)),MediaPlayer.SEEK_CLOSEST);}else start(mp);}catch(RuntimeException error){failed();}});
   p.setOnCompletionListener(mp->{if(player==mp&&clip!=null&&!clip.loop){ended=true;playing=false;progress=SystemClock.elapsedRealtime();}});
   p.setOnInfoListener((mp,what,extra)->{if(player==mp&&what==MediaPlayer.MEDIA_INFO_VIDEO_RENDERING_START){progress=SystemClock.elapsedRealtime();visible(true);motion();}return false;});
   p.setOnErrorListener((mp,what,extra)->{if(player==mp)failed();return true;});
   p.setDataSource(clip.url);p.prepareAsync();
  }catch(Exception error){failed();}
 }
 private void start(MediaPlayer mp){try{mp.start();playing=true;progress=SystemClock.elapsedRealtime();}catch(RuntimeException error){failed();}}
 private void motion(){
  if(player==null||!ready)return;
  try{
   if(moving()){
    float speed=clip.speed(profile.motion);
    if(Math.abs(player.getPlaybackParams().getSpeed()-speed)>.001)player.setPlaybackParams(new PlaybackParams().setSpeed(speed));
    if(!playing){player.start();playing=true;progress=SystemClock.elapsedRealtime();}
   }else if(playing){player.pause();playing=false;progress=SystemClock.elapsedRealtime();}
  }catch(RuntimeException error){failed();}
 }
 private void failed(){Log.w("RyuoStream","PC movie unavailable; using local background");retry=SystemClock.elapsedRealtime()+5000;close();}
 private void close(){
  MediaPlayer old=player;player=null;playing=false;ended=false;visible(false);
  if(old!=null){old.setOnPreparedListener(null);old.setOnSeekCompleteListener(null);old.setOnCompletionListener(null);old.setOnInfoListener(null);old.setOnErrorListener(null);old.release();}
  if(surface!=null){surface.release();surface=null;}
 }
 @Override public void onSurfaceTextureAvailable(SurfaceTexture texture,int width,int height){configure(profile,clip);}
 @Override public void onSurfaceTextureSizeChanged(SurfaceTexture texture,int width,int height){configure(profile,clip);}
 @Override public boolean onSurfaceTextureDestroyed(SurfaceTexture texture){close();return true;}
 @Override public void onSurfaceTextureUpdated(SurfaceTexture texture){}
}
