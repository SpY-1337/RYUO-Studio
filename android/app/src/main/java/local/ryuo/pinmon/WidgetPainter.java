package local.ryuo.pinmon;

import android.graphics.*;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.TimeZone;
import org.json.JSONArray;
import org.json.JSONObject;

/** Custom widgets consume the same validated histories as the unchanged default. */
public final class WidgetPainter {
    private final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Typeface regular=Typeface.create("sans-serif",Typeface.NORMAL),medium=Typeface.create("sans-serif-medium",Typeface.NORMAL);
    private final WeatherEffects atmosphere=new WeatherEffects();
    private final PinGroupPainter pinGroup=new PinGroupPainter();
    private final GaugeMotion gaugeMotion=new GaugeMotion();
    private final Typeface mono=Typeface.create("monospace",Typeface.NORMAL);
    private static final int WHITE=Color.rgb(235,248,237),MUTED=Color.rgb(133,163,148),DIM=Color.rgb(113,151,130),CORAL=Color.rgb(255,174,152),AMBER=Color.rgb(245,203,139);
    private float textScale=1;
    private static int rgb(String value){return Color.parseColor(value);}
    private static int alpha(int color,double opacity){return(color&0xffffff)|((int)(Math.max(0,Math.min(1,opacity))*255)<<24);}
    private static String fmt(double value,int places){return Double.isFinite(value)?String.format(Locale.US,"%."+places+"f",value):"—";}
    private void fill(Canvas c,float x,float y,float w,float h,int color,float radius){paint.setShader(null);paint.setStyle(Paint.Style.FILL);paint.setColor(color);c.drawRoundRect(x,y,x+w,y+h,radius,radius,paint);}
    private void line(Canvas c,float x,float y,float endX,float endY,int color,float width){paint.setShader(null);paint.setStyle(Paint.Style.STROKE);paint.setColor(color);paint.setStrokeWidth(width);c.drawLine(x,y,endX,endY,paint);paint.setStyle(Paint.Style.FILL);}
    private void text(Canvas c,String value,float x,float y,float size,int color,boolean bold,float width){paint.setShader(null);paint.setStyle(Paint.Style.FILL);paint.setColor(color);paint.setTypeface(bold?medium:regular);paint.setTextSize(size*textScale);float measured=paint.measureText(value);if(width>0&&measured>width)paint.setTextSize(size*textScale*width/measured);c.drawText(value,x,y,paint);}
    private void number(Canvas c,String value,float x,float y,float size,int color,float width){paint.setShader(null);paint.setStyle(Paint.Style.FILL);paint.setColor(color);paint.setTypeface(mono);paint.setTextSize(size*textScale);float measured=paint.measureText(value);if(width>0&&measured>width)paint.setTextSize(size*textScale*width/measured);c.drawText(value,x,y,paint);}
    private static JSONObject fan(JSONObject system){JSONObject f=HostFrame.pump(system);return f==null?new JSONObject():f;}
    public void draw(Canvas canvas,SceneProfile profile,GpuHistory history,HostFrame host,WeatherFrame.History weather,long now,double weatherTime,boolean motionAllowed){
        boolean live=history.isLive(now),hostLive=host!=null&&host.hostLive(now);Snapshot snap=history.snapshot();JSONObject gpu=live?snap.gpu:host==null?new JSONObject():host.gpuData(now),comparison=live?snap.diagnostic:new JSONObject(),system=hostLive?host.system:new JSONObject();
        int accent=profile.accent.equals("blue")?rgb("#91baff"):profile.accent.equals("amber")?rgb("#ffc488"):rgb("#7de9cb");
        float start=profile.frontStart(),end=start+profile.frontPixels();paint.setShader(new LinearGradient(start,0,end,0,new int[]{alpha(rgb("#030d0e"),profile.contrast/100*.9),alpha(rgb("#030d0e"),profile.contrast/100*.55),alpha(rgb("#030d0e"),.06)},new float[]{0,.65f,1},Shader.TileMode.CLAMP));paint.setColor(Color.WHITE);canvas.drawRect(start,0,end,1080,paint);paint.setShader(null);
        textScale=1;text(canvas,"RYUO",profile.frontStart()+63,81,24,accent,true,130);text(canvas,"CUSTOM LAYOUT",profile.frontStart()+190,80,18,MUTED,false,700);
        text(canvas,"Pins "+history.status(now),profile.frontStart()+Math.max(700,profile.frontPixels()-230),65,16,live?accent:MUTED,true,210);
        for(WidgetLayout.Widget widget:profile.layout.widgets){
            if(widget.type.equals("pin-group")){pinGroup.draw(canvas,widget,profile,live?snap:null,gpu,comparison,history.status(now),now,motionAllowed);continue;}
            canvas.save();canvas.translate(widget.x,widget.y);canvas.clipRect(0,0,widget.w,widget.h);
            float bw=330,bh=110;
            switch(widget.type){case "pin":bw=275;bh=161;break;case "temperature":bw=300;bh=265;break;case "power":bw=280;bh=130;break;case "fans":bw=280;bh=151;break;case "connector":bw=862;bh=78;break;case "weather":bw=580;bh=1080;break;case "storage":bw=350;bh=160;break;case "clock":bw=350;bh=150;break;}
            if(widget.type.equals("storage")&&widget.h>450){bw=580;bh=1080;}if(widget.type.equals("metric")||widget.type.equals("system-fan"))bh=130;canvas.scale(widget.w/bw,widget.h/bh);textScale=widget.textScale/100;
            if(widget.type.equals("pin")){
                int index=widget.pin-1;boolean outlier=live&&comparison.optString("state").equals("IMBALANCE")&&comparison.optInt("worstPin")==widget.pin;
                double current=live?snap.currents[index]:Double.NaN,max=2;if(live)for(double a:snap.currents)max=Math.max(max,a*1.2);
                fill(canvas,0,0,bw,bh,alpha(outlier?rgb("#6a452e"):rgb("#17312e"),.78),8);
                text(canvas,widget.title,18,31,19,rgb("#b9cec6"),true,240);number(canvas,fmt(current,2),16,100,71,live?WHITE:rgb("#6f8381"),205);text(canvas,live?"A":"",235,97,21,DIM,false,25);
                double bar=gaugeMotion.value(widget.id,live?current/max:Double.NaN,now,motionAllowed);fill(canvas,18,113,239,3,alpha(MUTED,.15),2);if(Double.isFinite(bar))fill(canvas,18,113,(float)Math.min(239,bar*239),3,outlier?CORAL:accent,2);
                text(canvas,fmt(live?snap.voltages[index]:Double.NaN,2)+" V / session "+fmt(live?snap.peaks[index]:Double.NaN,2)+" A",18,136,12,DIM,false,245);
                text(canvas,"Saved peak "+fmt(live?snap.historicalPeaks[index]:Double.NaN,2)+" A",18,153,12,DIM,false,245);
            }else if(widget.type.equals("temperature")){
                double v=HostFrame.number(gpu,"temperatureC",0,150);text(canvas,widget.title,8,20,22,MUTED,true,284);text(canvas,fmt(v,0),0,191,174,WHITE,false,245);text(canvas,Double.isFinite(v)?"°":"",202,98,74,accent,false,70);text(canvas,"GPU TEMPERATURE",8,232,17,DIM,false,284);
            }else if(widget.type.equals("connector")){
                String state=comparison.optString("state","UNAVAILABLE"),label=state.equals("IMBALANCE")?"CURRENT IMBALANCE":state.equals("DEVIATION_PENDING")?"DEVIATION PENDING":state.equals("RECOVERING")?"RECOVERING":state.equals("LOW_LOAD")?"LOW LOAD":state.equals("BALANCED")?"BALANCED":"NO LIVE PIN DATA";
                int color=state.equals("IMBALANCE")?CORAL:state.equals("DEVIATION_PENDING")||state.equals("RECOVERING")?AMBER:accent;fill(canvas,0,0,bw,bh,alpha(color,.09),8);
                text(canvas,label,19,31,17,color,true,620);text(canvas,"Spread "+fmt(Snapshot.number(comparison,"spreadA"),2)+" A / deviation "+fmt(Snapshot.number(comparison,"maxDeviationPct"),1)+"%",19,58,14,DIM,false,610);text(canvas,fmt(Snapshot.number(comparison,"meanA"),2)+" A avg",bw-199,48,22,MUTED,false,190);
            }else if(widget.type.equals("weather")){
                if(host!=null&&host.game.visible())drawGame(canvas,host.game,now,accent);else drawWeather(canvas,widget,profile,weather,now,weatherTime);
            }else if(widget.type.equals("storage")&&widget.h>450){
                storage(canvas,widget.title,host,system,now,accent);
            }else if(widget.type.equals("storage")){
                JSONObject d=host==null?null:host.drive(now);double total=d==null?Double.NaN:Snapshot.number(d,"totalBytes"),used=d==null?Double.NaN:Snapshot.number(d,"usedBytes"),free=d==null?Double.NaN:Snapshot.number(d,"freeBytes");
                fill(canvas,0,0,bw,bh,alpha(rgb("#17312e"),.78),8);text(canvas,widget.title,18,30,17,MUTED,true,bw-36);text(canvas,fmt(used/total*100,0)+"%",18,87,46,WHITE,true,bw-36);fill(canvas,18,105,bw-36,4,alpha(MUTED,.17),2);if(d!=null)fill(canvas,18,105,(float)((bw-36)*used/total),4,accent,2);text(canvas,(d==null?"Drive unavailable":d.optString("id"))+" / "+fmt(free/Math.pow(2,40),2)+" TiB free",18,142,14,DIM,false,bw-36);
            }else if(widget.type.equals("clock")){
                text(canvas,widget.title,8,25,17,MUTED,true,bw-16);text(canvas,new SimpleDateFormat("HH:mm",Locale.UK).format(new Date()),8,100,67,WHITE,false,bw-16);text(canvas,new SimpleDateFormat("EEE dd MMM",Locale.UK).format(new Date()),8,138,18,DIM,false,bw-16);
            }else{
                JSONObject channel=widget.type.equals("pump")?fan(system):new JSONObject();double value;
                String unit="°C";int places=0;
                switch(widget.type){case "power":value=HostFrame.number(gpu,"powerW",0,3000);unit="W";break;case "fans":JSONObject f=live?snap.fan(1):HostFrame.fan(gpu,1);value=f==null?Double.NaN:HostFrame.number(f,"rpm",0,100000);unit="RPM";break;case "cpu":value=HostFrame.number(HostFrame.object(system,"cpu"),"packageTemperatureC",0,150);break;case "pump":value=HostFrame.number(channel,"rpm",0,100000);unit="RPM";break;default:value=HostFrame.number(HostFrame.object(system,"motherboard"),"temperatureC",0,150);}
                if(widget.type.equals("metric")){value=SensorCatalog.value(widget.sensor,system,gpu);unit=SensorCatalog.unit(widget.sensor);places=widget.sensor.equals("cpu-voltage")?3:0;}
                if(widget.type.equals("system-fan")){value=SensorCatalog.fan(widget.channel,system);unit="RPM";}
                text(canvas,widget.title,7,28,24,rgb("#bed1c8"),true,bw-14);String number=fmt(value,places);float size=widget.type.equals("fans")?51:55;number(canvas,number,7,83,size,WHITE,bw-70);text(canvas,unit,bw-62,81,20,rgb("#b5ccbf"),false,65);
                if(widget.type.equals("fans")){JSONObject f=live?snap.fan(2):HostFrame.fan(gpu,2);text(canvas,"Fan 2  "+fmt(f==null?Double.NaN:HostFrame.number(f,"rpm",0,100000),0)+" RPM",7,128,15,DIM,false,bw-14);}
                if(widget.type.equals("pump"))text(canvas,channel.optString("name","Channel unavailable"),7,105,18,rgb("#a1bfb0"),false,bw-14);
                if(widget.type.equals("metric")||widget.type.equals("system-fan"))text(canvas,!Double.isFinite(value)?"Unavailable":widget.type.equals("system-fan")?widget.channel:"Reported sensor value",7,122,18,rgb("#a1bfb0"),false,bw-14);
            }
            canvas.restore();
        }
        textScale=1;
    }
    public void drawSideGame(Canvas c,GameFrame game,long now,int accent){float previous=textScale;textScale=1;drawGame(c,game,now,accent);textScale=previous;}
    private void drawGame(Canvas c,GameFrame game,long now,int accent){
        fill(c,0,0,580,1080,alpha(rgb("#07181a"),.85),0);
        text(c,"LIVE GAME DASHBOARD",49,83,18,accent,true,480);text(c,game.title,46,146,36,WHITE,true,480);text(c,game.subtitle.isEmpty()?"LOCAL GAME STATE":game.subtitle,49,191,21,MUTED,false,480);
        String status=game.status(now);JSONArray rows=game.rows(now);
        if(status.equals("LIVE"))for(int i=0;i<rows.length();i++){JSONObject row=rows.optJSONObject(i);float y=268+i*105;String unit=row.optString("unit");text(c,row.optString("label"),51,y,16,MUTED,true,480);text(c,row.optString("value")+(unit.isEmpty()?"":" "+unit),48,y+48,38,WHITE,true,480);}
        else{String message=status.equals("STALE")?"GAME DATA STALE":status.equals("UNAVAILABLE")?"RECEIVER UNAVAILABLE":"WAITING FOR GAME DATA";text(c,message,49,362,27,AMBER,true,480);text(c,"Open Studio / Game profiles",49,422,20,MUTED,false,480);text(c,"to check integration setup.",49,454,20,MUTED,false,480);}
        text(c,status.equals("LIVE")?"GAME FEED / "+fmt(game.age(now)/1000.,1)+"s":status,49,985,18,status.equals("LIVE")?accent:AMBER,true,480);
        text(c,"SIX GPU PIN READINGS STAY ON THE FRONT",49,1034,12,MUTED,false,480);
    }
    private void storage(Canvas c,String title,HostFrame host,JSONObject system,long now,int accent){
        JSONObject d=host==null?null:host.drive(now);double total=d==null?Double.NaN:Snapshot.number(d,"totalBytes"),free=d==null?Double.NaN:Snapshot.number(d,"freeBytes"),used=d==null?Double.NaN:Snapshot.number(d,"usedBytes");boolean tib=total>=Math.pow(2,40);double factor=Math.pow(2,tib?40:30);String unit=tib?"TiB":"GiB";
        text(c,title,55,104,20,MUTED,true,460);text(c,d==null?"NO DRIVE DATA":d.optString("id")+" DRIVE",52,236,43,WHITE,false,470);text(c,fmt(free/factor,1),49,373,100,WHITE,false,470);text(c,unit.toUpperCase(Locale.ROOT)+" FREE",59,422,21,MUTED,false,460);fill(c,57,473,460,8,alpha(MUTED,.17),4);if(d!=null)fill(c,57,473,(float)(460*used/total),8,accent,4);text(c,"TOTAL CAPACITY",59,566,18,DIM,false,460);text(c,fmt(total/factor,1)+" "+unit,55,624,47,WHITE,false,470);text(c,"DISK ACTIVITY",59,711,18,DIM,false,460);text(c,fmt(HostFrame.number(HostFrame.object(system,"disk"),"activityPercent",0,100),0)+"%",55,777,58,WHITE,false,470);text(c,"LIVE SYSTEM SOURCES",59,1014,12,DIM,true,460);
    }
    private void drawWeather(Canvas c,WidgetLayout.Widget widget,SceneProfile profile,WeatherFrame.History history,long now,double time){
        WeatherFrame f=history.live(profile,now)?history.frame():null;String status=history.status(profile,now),unit=WeatherFrame.units(profile);
        if(profile.weatherEffects&&f!=null)atmosphere.draw(c,new float[]{0,0,580,1080},f,time,profile.motion);
        text(c,widget.title,55,84,18,MUTED,true,470);text(c,profile.weatherLocation==null?"Choose a location":profile.weatherLocation.optString("name"),53,149,43,WHITE,true,470);
        atmosphere.emblem(c,285,278,200,f,time);text(c,fmt(f==null?Double.NaN:f.temperature(profile),0)+unit,49,468,126,WHITE,false,480);
        text(c,f!=null?f.condition():status.equals("STALE")?"Weather out of date":"Weather unavailable",56,526,29,MUTED,true,465);text(c,f!=null?"Feels like "+fmt(f.convert(f.feelsLikeC,profile),0)+unit:"Open Studio to configure",58,573,24,MUTED,false,460);line(c,57,616,520,616,alpha(MUTED,.27),1);
        text(c,"HIGH / LOW",59,659,17,MUTED,true,460);text(c,fmt(f==null?Double.NaN:f.convert(f.highC,profile),0)+"° / "+fmt(f==null?Double.NaN:f.convert(f.lowC,profile),0)+"°",55,707,38,WHITE,false,465);
        text(c,"WIND",59,761,17,MUTED,true,250);text(c,fmt(f==null?Double.NaN:profile.weatherUnits.equals("fahrenheit")?f.windKph/1.609344:f.windKph,0)+(profile.weatherUnits.equals("fahrenheit")?" mph":" km/h"),55,804,32,WHITE,false,250);text(c,"HUMIDITY",335,761,17,MUTED,true,190);text(c,fmt(f==null?Double.NaN:f.humidity,0)+"%",332,804,32,WHITE,false,190);
        SimpleDateFormat clock=new SimpleDateFormat("HH:mm",Locale.UK),day=new SimpleDateFormat("EEE dd MMM",Locale.UK);TimeZone zone=profile.weatherLocation==null?TimeZone.getDefault():TimeZone.getTimeZone(profile.weatherLocation.optString("timezone"));clock.setTimeZone(zone);day.setTimeZone(zone);text(c,clock.format(new Date()),53,919,65,WHITE,false,470);text(c,day.format(new Date()),58,955,20,MUTED,false,470);
        text(c,f==null?status.replace('_',' '):"Forecast / "+(long)(f.ageMs(now)/60000)+" min old",59,1009,15,MUTED,true,460);text(c,"Weather data by Open-Meteo.com",59,1040,13,MUTED,false,460);
    }
}
