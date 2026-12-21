package local.ryuo.pinmon;

import android.content.Context;
import android.graphics.*;
import android.os.SystemClock;
import android.provider.Settings;
import android.util.Log;
import android.view.View;
import java.text.SimpleDateFormat;
import java.util.*;
import org.json.*;

/** Continuous unwrapped scene. The physical panel, not a rendered camera, supplies the fold. */
public final class DashboardView extends View {
    private static final float W=2240,H=1080;
    private static final int WHITE=Color.rgb(235,248,237),MUTED=Color.rgb(133,163,148),DIM=Color.rgb(113,151,130),CORAL=Color.rgb(255,174,152),AMBER=Color.rgb(245,203,139);
    private final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path path=new Path();
    private final Typeface regular=Typeface.create("sans-serif",Typeface.NORMAL),medium=Typeface.create("sans-serif-medium",Typeface.NORMAL);
    private final Typeface numeric=Typeface.create("monospace",Typeface.NORMAL);
    private final GpuHistory history=new GpuHistory();
    private final WeatherFrame.History weather=new WeatherFrame.History();
    private final WeatherEffects atmosphere=new WeatherEffects();
    private final WidgetPainter widgetPainter=new WidgetPainter();
    private SceneProfile profile;
    private HostFrame host;
    private boolean active;
    private boolean streamed;
    private long lastFrame;
    private double animationTime,weatherTime;
    private boolean reducedMotion;
    private String lastWeatherDescription="";
    private String lastDescription="";
    private String lastHostStatus="";
    public DashboardView(Context context,SceneProfile fallback){super(context);profile=fallback;setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_YES);}
    public void accept(Snapshot value){history.accept(value);invalidate();}
    public void disconnected(){history.disconnected();invalidate();}
    public void acceptHost(HostFrame value){host=value;invalidate();}
    public void acceptWeather(WeatherFrame value){weather.accept(value);invalidate();}
    public void hostDisconnected(){host=null;weather.disconnected();invalidate();}
    public void acceptProfile(SceneProfile value){profile=value;readMotionPreference();invalidate();}
    public void setStreamVisible(boolean value){streamed=value;invalidate();}
    private void readMotionPreference(){reducedMotion=Settings.Global.getFloat(getContext().getContentResolver(),Settings.Global.ANIMATOR_DURATION_SCALE,1)==0;}
    public void setActive(boolean value){active=value;lastFrame=SystemClock.elapsedRealtime();if(value){readMotionPreference();invalidate();}}
    private static int rgb(String hex){return Color.parseColor(hex);}
    private static int alpha(int color,double opacity){return(color&0xffffff)|((int)(Math.max(0,Math.min(1,opacity))*255)<<24);}
    private int accent(){return profile.accent.equals("blue")?rgb("#91baff"):profile.accent.equals("amber")?rgb("#ffc488"):rgb("#7de9cb");}
    private static String fmt(double value,int places){return Double.isFinite(value)?String.format(Locale.US,"%."+places+"f",value):"—";}
    private void fill(Canvas c,float x,float y,float w,float h,int color,float radius){paint.setShader(null);paint.setPathEffect(null);paint.setStyle(Paint.Style.FILL);paint.setColor(color);if(radius>0)c.drawRoundRect(x,y,x+w,y+h,radius,radius,paint);else c.drawRect(x,y,x+w,y+h,paint);}
    private void stroke(Canvas c,float x,float y,float w,float h,int color,float radius,float width){paint.setShader(null);paint.setStyle(Paint.Style.STROKE);paint.setColor(color);paint.setStrokeWidth(width);if(radius>0)c.drawRoundRect(x,y,x+w,y+h,radius,radius,paint);else c.drawRect(x,y,x+w,y+h,paint);paint.setStyle(Paint.Style.FILL);}
    private void line(Canvas c,float x1,float y1,float x2,float y2,int color,float width){paint.setShader(null);paint.setPathEffect(null);paint.setColor(color);paint.setStrokeWidth(width);c.drawLine(x1,y1,x2,y2,paint);}
    private void text(Canvas c,String s,float x,float baseline,float size,int color,boolean bold,float maxWidth){paint.setShader(null);paint.setPathEffect(null);paint.setStyle(Paint.Style.FILL);paint.setColor(color);paint.setTypeface(bold?medium:regular);paint.setTextAlign(Paint.Align.LEFT);paint.setTextSize(size);float measured=paint.measureText(s);if(maxWidth>0&&measured>maxWidth)paint.setTextSize(size*maxWidth/measured);c.drawText(s,x,baseline,paint);}
    private void readout(Canvas c,String value,float x,float baseline){paint.setShader(null);paint.setPathEffect(null);paint.setStyle(Paint.Style.FILL);paint.setColor(rgb("#edf7f2"));paint.setTypeface(numeric);paint.setTextAlign(Paint.Align.LEFT);paint.setTextSize(55);float width=paint.measureText(value);if(width>345)paint.setTextSize(55*345/width);c.drawText(value,x,baseline,paint);}
    private double gpu(JSONObject data,String key,double max,boolean live){return live?HostFrame.number(data,key,0,max):Double.NaN;}
    private void metric(Canvas c,float x,float y,String label,double value,String unit,float width){text(c,label,x,y,22,rgb("#9bafa7"),false,width);String v=fmt(value,0);text(c,v,x,y+65,58,WHITE,true,width-50);paint.setTextSize(58);paint.setTypeface(medium);float len=Math.min(width-50,paint.measureText(v));text(c,Double.isFinite(value)?unit:"",x+len+8,y+62,22,rgb("#a8c6b8"),false,50);line(c,x,y+87,x+width,y+87,alpha(MUTED,.2),1);}
    private void background(Canvas c,double t){
        String scene=profile.scene.startsWith("valve-")?"orbit":profile.scene;
        boolean rain=scene.equals("rain")||scene.equals("weather"),race=scene.equals("race"),crimson=scene.equals("crimson");float front=profile.frontPixels(),cx=profile.fold.equals("left")?W-front*.35f:front*.83f,cy=485;
        fill(c,0,0,W,H,rain?rgb("#0d1926"):race?rgb("#160f0d"):rgb("#061414"),0);
        paint.setColor(Color.WHITE);paint.setShader(new RadialGradient(cx,cy,1050,new int[]{rain?rgb("#345674"):race?rgb("#784126"):rgb("#245b48"),rain?rgb("#152d43"):race?rgb("#352018"):rgb("#10332c"),rgb("#040d12")},new float[]{0,.4f,1},Shader.TileMode.CLAMP));c.drawRect(0,0,W,H,paint);paint.setShader(null);
        if(crimson){
            fill(c,0,0,W,H,rgb("#12080f"),0);for(int j=0;j<7;j++){c.save();c.rotate((float)(-29+Math.sin(t*.15+j)*6),cx+300,550);paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(j%2==0?4:20);paint.setColor(alpha(rgb(j%2==0?"#ff8aa7":"#ed2356"),.25));float rx=500+j*90,ry=110+j*22,yy=(float)Math.sin(t*.2+j)*60;c.drawOval(cx+300-rx,550+yy-ry,cx+300+rx,550+yy+ry,paint);c.restore();}paint.setStyle(Paint.Style.FILL);
        }else if(scene.equals("orbit")){
            for(int j=0;j<4;j++){path.reset();for(int i=0;i<=180;i++){double a=i/180.0*Math.PI*2,rot=t*.13+j*.87,px=Math.cos(a)*(380+j*30),py=Math.sin(a)*(380+j*30),xx=px*Math.cos(rot)+py*Math.sin(rot)*.3,yy=py*.56,z=px*Math.sin(rot)-py*Math.cos(rot)*.3,scale=800/(800+z);float x=cx+(float)(xx*scale),y=cy+(float)(yy*scale);if(i==0)path.moveTo(x,y);else path.lineTo(x,y);}paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(j==0?3:1.3f);paint.setColor(alpha(j%2==0?rgb("#9becc4"):rgb("#6cd6ac"),j%2==0?.42:.19));c.drawPath(path,paint);}
            paint.setStyle(Paint.Style.FILL);paint.setColor(Color.WHITE);paint.setShader(new RadialGradient(cx-60,cy-70,270,new int[]{rgb("#b7e5bd"),rgb("#457d5c"),rgb("#123a30"),rgb("#051b20")},new float[]{0,.18f,.55f,1},Shader.TileMode.CLAMP));c.drawCircle(cx,cy,194,paint);paint.setShader(null);
        }else if(rain){if(!scene.equals("weather"))for(int i=0;i<100;i++){float x=(float)((i*173.31+t*34)%W),y=(float)((i*93.7+t*(85+i%7*13))%H);line(c,x,y,x-11,y+70,alpha(rgb("#b8d8f4"),.28),i%3==0?1.5f:.7f);}}
        else{for(int i=-9;i<=9;i++)line(c,cx+i*18,430,cx+i*340,H,alpha(rgb("#efa975"),i%3==0?.4:.2),i%3==0?3:1);for(int i=0;i<13;i++){double f=Math.pow((i/13.0+t*.09)%1,2);float y=430+(float)f*(H-430);line(c,0,y,W,y,alpha(rgb("#e5ac6a"),.24),1+(float)f*2);}}
        if(!race){line(c,0,800,W,800,alpha(rgb("#a7dcc0"),.2),1);for(int i=-10;i<=10;i++)line(c,cx+i*35,800,cx+i*280,H,alpha(rgb("#a0e5d3"),.09),1);for(int i=0;i<10;i++){float y=800+(float)Math.pow((i/10.0+t*.018)%1,2)*(H-800);line(c,0,y,W,y,alpha(rgb("#a0e5d3"),.1),1);}}
        for(int i=0;i<65;i++)fill(c,(float)(i*311.3%W),(float)(i*137.7%H),1.5f,1.5f,alpha(WHITE,.07+.13*(Math.sin(t*.5+i)+1)/2),0);
        paint.setColor(Color.WHITE);paint.setShader(new LinearGradient(0,0,0,H,new int[]{alpha(Color.BLACK,.13),Color.TRANSPARENT,alpha(Color.BLACK,.53)},new float[]{0,.45f,1},Shader.TileMode.CLAMP));c.drawRect(0,0,W,H,paint);paint.setShader(null);
    }
    private void front(Canvas c,long now){
        boolean live=history.isLive(now),hostLive=host!=null&&host.hostLive(now);Snapshot snap=history.snapshot();boolean gpuLive=live||host!=null&&host.gpuSensorsLive(now);JSONObject g=live?snap.gpu:host==null?new JSONObject():host.gpuData(now),comparison=live?snap.diagnostic:new JSONObject();String state=live?comparison.optString("state","UNAVAILABLE"):"UNAVAILABLE";
        boolean attention=state.equals("IMBALANCE"),pending=state.equals("DEVIATION_PENDING")||state.equals("RECOVERING");int col=attention?CORAL:pending?AMBER:live?accent():MUTED;
        c.save();c.clipRect(profile.frontStart(),0,profile.frontStart()+profile.frontPixels(),H);c.translate(profile.frontStart(),0);c.scale(profile.frontPixels()/1440,1);
        paint.setColor(Color.WHITE);paint.setShader(new LinearGradient(0,0,1440,0,new int[]{alpha(rgb("#030d0e"),profile.contrast/100*.9),alpha(rgb("#030d0e"),profile.contrast/100*.55),alpha(rgb("#030d0e"),.06)},new float[]{0,.65f,1},Shader.TileMode.CLAMP));c.drawRect(0,0,1440,H,paint);paint.setShader(null);
        text(c,"RYUO",68,81,24,accent(),true,110);text(c,profile.scene.equals("race")?"02 / GPU FOCUS":profile.scene.equals("rain")?"03 / QUIET SCENE":"01 / SYSTEM OVERVIEW",196,80,18,MUTED,false,730);
        fill(c,1175,53,10,10,col,5);text(c,"GPU "+history.status(now),1197,65,16,col,true,200);line(c,68,112,1368,112,alpha(MUTED,.17),1);
        text(c,live?"YOUR SYSTEM, AT A GLANCE":"GPU "+history.status(now),68,177,20,MUTED,false,900);text(c,hostLive?"CPU / BOARD LIVE":"CPU / BOARD UNAVAILABLE",1040,177,14,hostLive?rgb("#76b698"):rgb("#9f9c86"),false,328);
        if(profile.gpu){
            text(c,"GPU",68,250,22,MUTED,true,250);text(c,fmt(gpu(g,"temperatureC",150,gpuLive),0),60,421,174,WHITE,false,245);text(c,Double.isFinite(gpu(g,"temperatureC",150,gpuLive))?"°":"",262,328,74,accent(),false,70);text(c,"GPU TEMPERATURE",70,462,17,DIM,false,285);
            metric(c,70,530,"BOARD POWER",gpu(g,"powerW",3000,gpuLive),"W",260);
            JSONObject f1=live?snap.fan(1):HostFrame.fan(g,1),f2=live?snap.fan(2):HostFrame.fan(g,2);
            metric(c,70,681,"GPU FAN 1",f1==null?Double.NaN:gpu(f1,"rpm",100000,gpuLive),"RPM",260);text(c,"FAN 2   "+fmt(f2==null?Double.NaN:gpu(f2,"rpm",100000,gpuLive),0)+" RPM",70,808,18,DIM,false,285);
        }else{text(c,"YOUR VIEW",70,330,56,MUTED,false,300);text(c,"Only the readings you choose.",70,377,22,DIM,false,300);}
        if(profile.pins){
            float px=440,pw=914;fill(c,px,215,pw,580,alpha(rgb("#020f10"),.3+profile.contrast/100*.4),18);stroke(c,px,215,pw,580,alpha(MUTED,.23),18,1);
            text(c,"GPU CONNECTOR",px+26,258,18,MUTED,true,620);text(c,"6 × CURRENT",px+pw-191,257,15,DIM,false,170);
            double maxA=2;if(live)for(double a:snap.currents)maxA=Math.max(maxA,a*1.2);
            for(int i=0;i<6;i++){
                float x=SceneProfile.cardX(i),y=SceneProfile.cardY(i);boolean outlier=attention&&comparison.optInt("worstPin",-1)==i+1;int color=outlier?CORAL:accent();
                fill(c,x,y,275,161,alpha(outlier?rgb("#6a452e"):rgb("#41634d"),outlier?.18:.1),10);stroke(c,x,y,275,161,alpha(outlier?CORAL:MUTED,outlier?.44:.14),10,1);
                double a=live?snap.currents[i]:Double.NaN;String v=fmt(a,2);text(c,"PIN "+(i+1),x+18,y+31,16,MUTED,true,240);text(c,v,x+16,y+100,80,live?WHITE:rgb("#6f8381"),true,205);text(c,live?"A":"",x+235,y+97,21,DIM,false,25);
                fill(c,x+18,y+113,239,3,alpha(MUTED,.15),2);if(live)fill(c,x+18,y+113,(float)Math.min(239,a/maxA*239),3,color,2);
                text(c,fmt(live?snap.voltages[i]:Double.NaN,2)+" V / session "+fmt(live?snap.peaks[i]:Double.NaN,2)+" A",x+18,y+136,12,DIM,false,245);
                text(c,"Saved peak "+fmt(live?snap.historicalPeaks[i]:Double.NaN,2)+" A",x+18,y+153,12,DIM,false,245);
            }
            String label=state.equals("IMBALANCE")?"CURRENT IMBALANCE":state.equals("DEVIATION_PENDING")?"DEVIATION PENDING":state.equals("RECOVERING")?"RECOVERING":state.equals("LOW_LOAD")?"LOW LOAD":state.equals("BALANCED")?"BALANCED":"NO LIVE PIN DATA";
            fill(c,px+26,683,pw-52,78,alpha(attention?CORAL:accent(),.07),8);text(c,label,px+45,714,17,col,true,pw-90);
            String detail=!live?"Values cleared":state.equals("LOW_LOAD")?"Below comparison load / spread "+fmt(Snapshot.number(comparison,"spreadA"),2)+" A":"Spread "+fmt(Snapshot.number(comparison,"spreadA"),2)+" A / deviation "+fmt(Snapshot.number(comparison,"maxDeviationPct"),1)+"%";
            text(c,detail,px+45,741,14,DIM,false,610);text(c,fmt(live?Snapshot.number(comparison,"meanA"):Double.NaN,2)+" A avg",px+pw-225,731,22,MUTED,false,200);
        }
        line(c,68,850,1368,850,alpha(MUTED,.17),1);JSONObject system=hostLive?host.system:new JSONObject();ArrayList<String[]> footer=new ArrayList<>();
        if(profile.cpu){footer.add(new String[]{"CPU PACKAGE",fmt(HostFrame.number(HostFrame.object(system,"cpu"),"packageTemperatureC",0,150),0)+"°"});JSONObject water=HostFrame.pump(system);String name=water==null?"PUMP CHANNEL":water.optString("name","PUMP CHANNEL").toUpperCase(Locale.ROOT);footer.add(new String[]{name,fmt(water==null?Double.NaN:HostFrame.number(water,"rpm",0,100000),0)+" RPM"});}
        if(profile.board)footer.add(new String[]{"BOARD",fmt(HostFrame.number(HostFrame.object(system,"motherboard"),"temperatureC",0,150),0)+"°"});
        for(int i=0;i<footer.size();i++){float x=70+i*410;text(c,footer.get(i)[0],x,898,24,rgb("#bed1c8"),true,345);readout(c,footer.get(i)[1],x,956);if(i<footer.size()-1)line(c,x+350,888,x+350,967,alpha(MUTED,.17),1);}
        text(c,host!=null&&host.system.optString("source").startsWith("Linux")?"LIVE LINUX SOURCES":"LIVE WINDOWS SOURCES",70,1030,13,DIM,true,700);text(c,"FRONT FACE / CRITICAL READINGS",908,1030,13,DIM,false,470);
        if(profile.guides){paint.setPathEffect(new DashPathEffect(new float[]{10,7},0));stroke(c,35,30,1370,1020,alpha(accent(),.63),0,2);paint.setPathEffect(null);fill(c,510,20,400,32,rgb("#102a23"),0);text(c,"FRONT SAFE AREA",565,43,18,accent(),true,320);}
        c.restore();
    }
    private void side(Canvas c,long now){
        if(!profile.companion)return;c.save();c.clipRect(profile.sideStart(),0,profile.sideStart()+profile.sidePixels(),H);c.translate(profile.sideStart(),0);c.scale(profile.sidePixels()/580,1);
        if(profile.side.equals("weather")&&host!=null&&host.game.visible()){widgetPainter.drawSideGame(c,host.game,now,accent());c.restore();return;}
        paint.setColor(Color.WHITE);paint.setShader(new LinearGradient(0,0,0,H,alpha(rgb("#051717"),.2),alpha(rgb("#051717"),.75),Shader.TileMode.CLAMP));c.drawRect(0,0,580,H,paint);paint.setShader(null);
        if(profile.side.equals("storage")){
            JSONObject d=host==null?null:host.drive(now);double total=d==null?Double.NaN:Snapshot.number(d,"totalBytes"),free=d==null?Double.NaN:Snapshot.number(d,"freeBytes"),used=d==null?Double.NaN:Snapshot.number(d,"usedBytes");boolean tib=total>=Math.pow(2,40);double factor=Math.pow(2,tib?40:30);String unit=tib?"TiB":"GiB";
            text(c,"STORAGE",55,104,20,MUTED,true,460);text(c,d==null?"NO DRIVE DATA":d.optString("id","")+" DRIVE",52,236,43,WHITE,false,470);text(c,fmt(free/factor,1),49,373,100,WHITE,false,470);text(c,unit.toUpperCase(Locale.ROOT)+" FREE",59,422,21,MUTED,false,460);
            fill(c,57,473,460,8,alpha(MUTED,.17),4);if(d!=null)fill(c,57,473,(float)(460*used/total),8,accent(),4);text(c,"TOTAL CAPACITY",59,566,18,DIM,false,460);text(c,fmt(total/factor,1)+" "+unit,55,624,47,WHITE,false,470);
            text(c,"DISK ACTIVITY",59,711,18,DIM,false,460);double activity=host!=null&&host.hostLive(now)?HostFrame.number(HostFrame.object(host.system,"disk"),"activityPercent",0,100):Double.NaN;text(c,fmt(activity,0)+"%",55,777,58,WHITE,false,470);text(c,host!=null&&host.system.optString("source").startsWith("Linux")?"LINUX / HWMON SOURCES":"WINDOWS / ASUS SOURCES",59,1014,12,DIM,true,460);
        }else if(profile.side.equals("weather")){
            WeatherFrame f=weather.live(profile,now)?weather.frame():null;String status=weather.status(profile,now),unit=WeatherFrame.units(profile);
            text(c,"LOCAL WEATHER",55,84,18,MUTED,true,470);text(c,profile.weatherLocation==null?"Choose a location":profile.weatherLocation.optString("name"),53,149,43,WHITE,true,470);
            atmosphere.emblem(c,285,278,200,f,weatherTime);text(c,fmt(f==null?Double.NaN:f.temperature(profile),0)+unit,49,468,126,WHITE,false,480);
            String label=f!=null?f.condition():status.equals("NOT_CONFIGURED")?"Choose a location in Studio":status.equals("STALE")?"Weather out of date":status.equals("LOADING")?"Updating location…":"Weather unavailable";
            text(c,label,56,526,29,MUTED,true,465);text(c,f!=null?"Feels like "+fmt(f.convert(f.feelsLikeC,profile),0)+unit:"Open Studio to configure",58,573,24,MUTED,false,460);line(c,57,616,520,616,alpha(MUTED,.27),1);
            text(c,"HIGH / LOW",59,659,17,MUTED,true,460);text(c,fmt(f==null?Double.NaN:f.convert(f.highC,profile),0)+"°  /  "+fmt(f==null?Double.NaN:f.convert(f.lowC,profile),0)+"°",55,707,38,WHITE,false,465);
            text(c,"WIND",59,761,17,MUTED,true,250);text(c,fmt(f==null?Double.NaN:profile.weatherUnits.equals("fahrenheit")?f.windKph/1.609344:f.windKph,0)+(profile.weatherUnits.equals("fahrenheit")?" mph":" km/h"),55,804,32,WHITE,false,250);
            text(c,"HUMIDITY",335,761,17,MUTED,true,190);text(c,fmt(f==null?Double.NaN:f.humidity,0)+"%",332,804,32,WHITE,false,190);line(c,57,839,520,839,alpha(MUTED,.27),1);
            Date date=new Date();TimeZone zone=profile.weatherLocation==null?TimeZone.getDefault():TimeZone.getTimeZone(profile.weatherLocation.optString("timezone"));SimpleDateFormat clock=new SimpleDateFormat("HH:mm",Locale.UK),day=new SimpleDateFormat("EEE dd MMM",Locale.UK);clock.setTimeZone(zone);day.setTimeZone(zone);
            text(c,clock.format(date),53,919,65,WHITE,false,470);text(c,day.format(date).toUpperCase(Locale.UK),58,955,20,MUTED,false,470);
            text(c,f==null?status.replace('_',' '):"FORECAST · "+(long)(f.ageMs(now)/60000)+" MIN OLD",59,1009,15,MUTED,true,460);text(c,"Weather data by Open-Meteo.com",59,1040,13,MUTED,false,460);
        }else{text(c,"RYUO",70,130,39,MUTED,false,460);text(c,"STAY CURIOUS",64,1014,14,DIM,true,460);}c.restore();
    }
    @Override protected void onDraw(Canvas canvas){
        super.onDraw(canvas);long now=SystemClock.elapsedRealtime();double delta=Math.min(.1,Math.max(0,now-lastFrame)/1000.0);lastFrame=now;if(active&&!profile.paused&&!reducedMotion){animationTime+=delta*profile.motion/100*1.5;if(profile.weatherEffects&&profile.weatherVisible())weatherTime+=delta*profile.motion/100*1.5;}
        if(!streamed)canvas.drawColor(Color.BLACK);float scale=Math.min(getWidth()/W,getHeight()/H);canvas.save();canvas.translate((getWidth()-W*scale)/2,(getHeight()-H*scale)/2);canvas.scale(scale,scale);if(!streamed)background(canvas,animationTime);
        if(profile.layout.custom){if(profile.scene.equals("weather")&&!profile.layout.weatherVisible()&&profile.weatherEffects&&weather.live(profile,now))atmosphere.draw(canvas,profile.weatherBounds(),weather.frame(),weatherTime,profile.motion);widgetPainter.draw(canvas,profile,history,host,weather,now,weatherTime,!reducedMotion&&!profile.paused&&profile.motion>0);}
        else{if(profile.weatherVisible()&&profile.weatherEffects&&weather.live(profile,now))atmosphere.draw(canvas,profile.weatherBounds(),weather.frame(),weatherTime,profile.motion);front(canvas,now);side(canvas,now);}canvas.restore();
        String weatherDescription=profile.weatherVisible()?weather.description(profile,now):"";
        String hostStatus=host==null?"DISCONNECTED":host.hostLive(now)?"LIVE":"EXPIRED_OR_UNAVAILABLE";
        if(!hostStatus.equals(lastHostStatus)){Log.i("RyuoHost","status="+hostStatus+" sourceAgeMs="+(host==null?"unknown":host.hostAgeMs(now)));lastHostStatus=hostStatus;}
        if(!weatherDescription.equals(lastWeatherDescription)){Log.i("RyuoWeather",weatherDescription);lastWeatherDescription=weatherDescription;}
        String description=history.description(now)+" CPU/board "+(host!=null&&host.hostLive(now)?"LIVE":"UNAVAILABLE")+". Front "+profile.front+" percent; fold "+profile.fold+". "+profile.layout.description()+" "+weatherDescription;if(!description.equals(lastDescription)){setContentDescription(description);lastDescription=description;}
        if(active&&getWindowVisibility()==VISIBLE)postInvalidateDelayed(50);
    }
}
