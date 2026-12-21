package local.ryuo.pinmon;
import android.content.Context;
import android.graphics.*;
import android.os.*;
import android.view.View;
import android.widget.FrameLayout;
import java.io.File;
import java.text.SimpleDateFormat;
import java.util.*;

/** Locally rendered clock, with an optional locally cached companion behind it. */
final class StandaloneView extends FrameLayout {
 private final StreamBackdrop movie;
 private final Face face;
 private final StandaloneClock clock;
 private StandaloneConfig config=StandaloneConfig.defaults();
 private SceneProfile profile=SceneProfile.defaults();
 private boolean streaming;
 private boolean active;
 private File clip;
 StandaloneView(Context context,StandaloneClock clock){super(context);this.clock=clock;movie=new StreamBackdrop(context,value->{streaming=value;invalidate();});face=new Face(context);addView(movie,new FrameLayout.LayoutParams(-1,-1));addView(face,new FrameLayout.LayoutParams(-1,-1));setVisibility(GONE);}
 void configure(StandaloneConfig next,SceneProfile geometry,File local){config=next;profile=geometry;clip=local;}
 boolean blank(){Calendar c=Calendar.getInstance(TimeZone.getTimeZone(config.timezone));c.setTimeInMillis(clock.now(SystemClock.elapsedRealtime()));return config.style.equals("off")||config.nightAt(c.get(Calendar.HOUR_OF_DAY)*60+c.get(Calendar.MINUTE));}
 void setActive(boolean value){boolean changed=active!=value;active=value;setVisibility(value?VISIBLE:GONE);movie.setActive(value&&config.mascot&&!blank());if(value){movie.configure(profile,clip==null?null:StreamClip.local(clip));face.invalidate();}if(changed)android.util.Log.i("RyuoStandby",value?"Standalone display active":"Online dashboard restored");}
 private final class Face extends View {
  private final Paint p=new Paint(3);
  Face(Context c){super(c);setLayerType(View.LAYER_TYPE_SOFTWARE,null);}
  private void text(Canvas c,String text,float x,float y,float size,int color){p.setShader(null);p.setColor(color);p.setTextSize(size);p.setStyle(Paint.Style.FILL);p.setTypeface(Typeface.create("sans-serif-light",Typeface.NORMAL));c.drawText(text,x,y,p);}
  private void hand(Canvas c,float x,float y,double angle,float length,float width,int color){p.setColor(color);p.setStrokeWidth(width);p.setStrokeCap(Paint.Cap.ROUND);c.drawLine(x,y,x+(float)Math.sin(angle)*length,y-(float)Math.cos(angle)*length,p);}
  @Override protected void onDraw(Canvas c){
   if(!active)return;if(blank()){c.drawColor(Color.BLACK);postInvalidateDelayed(1000);return;}
   if(!streaming)c.drawColor(Color.rgb(4,7,11));float scale=Math.min(getWidth()/2240f,getHeight()/1080f);c.save();c.translate((getWidth()-2240*scale)/2,(getHeight()-1080*scale)/2);c.scale(scale,scale);
   float x=profile.frontStart(),width=profile.frontPixels();p.setShader(new LinearGradient(profile.fold.equals("left")?2240:0,0,profile.fold.equals("left")?0:2240,0,new int[]{0xfa050a12,0xf4071120,0xdc071120,0x9e071120,0x38071120,0x00071120},new float[]{0,.30f,.50f,.67f,.82f,1},Shader.TileMode.CLAMP));c.drawRect(0,0,2240,1080,p);p.setShader(null);
   Date now=new Date(clock.now(SystemClock.elapsedRealtime()));TimeZone zone=TimeZone.getTimeZone(config.timezone);Calendar cal=Calendar.getInstance(zone);cal.setTime(now);
   text(c,"RYUO  /  AFTER HOURS",x+90,116,24,0xff72c8ed);
   if(config.style.equals("analog")){
    float cx=x+width*.49f,cy=465,r=230;p.setColor(0xff5bc4f0);p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(3);c.drawCircle(cx,cy,r,p);
    for(int i=0;i<60;i++){double a=i*Math.PI/30;float inner=r-(i%5==0?22:9);c.drawLine(cx+(float)Math.sin(a)*inner,cy-(float)Math.cos(a)*inner,cx+(float)Math.sin(a)*r,cy-(float)Math.cos(a)*r,p);}
    hand(c,cx,cy,((cal.get(Calendar.HOUR)%12)+cal.get(Calendar.MINUTE)/60d)*Math.PI/6,130,11,0xffeff8ff);hand(c,cx,cy,(cal.get(Calendar.MINUTE)+cal.get(Calendar.SECOND)/60d)*Math.PI/30,182,7,0xffeff8ff);if(config.showSeconds)hand(c,cx,cy,cal.get(Calendar.SECOND)*Math.PI/30,198,2,0xff6ccdf5);
   }else{SimpleDateFormat format=new SimpleDateFormat(config.clock24?"HH:mm":"hh:mm a",Locale.UK);format.setTimeZone(zone);text(c,format.format(now),x+85,560,config.clock24?222:168,0xfff4faff);if(config.showSeconds)text(c,String.format(Locale.UK,"%02d",cal.get(Calendar.SECOND)),x+1000,555,54,0xff6bbfe9);}
   if(config.showDate){SimpleDateFormat date=new SimpleDateFormat("EEEE d MMMM yyyy",Locale.UK);date.setTimeZone(zone);text(c,date.format(now),x+95,790,35,0xffc0d9e9);}
   text(c,config.timezone.replace('_',' ')+"  ·  "+(clock.synced?(config.source.equals("manual")?"Manual time":"Synced from computer"):"Clock needs sync"),x+95,860,23,0xff82a4bd);
   text(c,"STANDALONE  /  No live PC sensor readings",x+95,990,21,0xff5d829b);c.restore();postInvalidateDelayed(100);
  }
 }
}
