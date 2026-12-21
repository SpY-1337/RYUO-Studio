package local.ryuo.pinmon;
import android.graphics.*;
import java.util.Locale;
import org.json.JSONObject;

/** Six measured channels in one panel, matching the Studio preview styles. */
public final class PinGroupPainter {
 private final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
 private final Typeface regular=Typeface.create("sans-serif-medium",0),mono=Typeface.create("monospace",0);
 private final GaugeMotion motion=new GaugeMotion();
 private static final int WHITE=Color.rgb(241,245,248),MUTED=Color.rgb(188,200,210),DIM=Color.rgb(131,148,162),LINE=0x338094a3,PANEL=0xed111a24;
 private int accent;private float scale;
 private static String fmt(double v,int n){return Double.isFinite(v)?String.format(Locale.US,"%."+n+"f",v):"—";}
 private void rect(Canvas c,float x,float y,float w,float h,int color,float r){p.setStyle(Paint.Style.FILL);p.setColor(color);c.drawRoundRect(x,y,x+w,y+h,r,r,p);}
 private void line(Canvas c,float x,float y,float xx,float yy,int color,float width){p.setColor(color);p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(width);c.drawLine(x,y,xx,yy,p);p.setStyle(Paint.Style.FILL);}
 private void text(Canvas c,String s,float x,float y,float size,int color,float width,boolean numeric){p.setStyle(Paint.Style.FILL);p.setTypeface(numeric?mono:regular);p.setColor(color);p.setTextSize(size*scale);float w=p.measureText(s);if(width>0&&w>width)p.setTextSize(size*scale*width/w);c.drawText(s,x,y,p);}
 private int color(JSONObject comparison,boolean live,int index){return live&&comparison.optString("state").equals("IMBALANCE")&&comparison.optInt("worstPin")==index+1?0xffffb198:live?accent:DIM;}
 public void draw(Canvas c,WidgetLayout.Widget w,SceneProfile profile,Snapshot snap,JSONObject gpu,JSONObject cmp,String status,long now,boolean motionAllowed){
  boolean live=snap!=null;accent=Color.parseColor(profile.accent.equals("blue")?"#91baff":profile.accent.equals("amber")?"#ffc488":"#7de9cb");scale=w.textScale/100;
  c.save();c.translate(w.x,w.y);c.clipRect(0,0,w.w,w.h);c.scale(w.w/820,w.h/481);rect(c,0,0,820,481,0xed081019,12);line(c,0,0,820,0,accent,3);
  text(c,w.title,22,36,24,WHITE,520,false);text(c,"6 × CURRENT",635,35,17,MUTED,165,false);
  double max=2;double[] animated=new double[6];if(live)for(double v:snap.currents)max=Math.max(max,v*1.2);
  for(int i=0;i<6;i++)animated[i]=motion.value(w.id+"-"+i,live?snap.currents[i]/max:Double.NaN,now,motionAllowed);
  text(c,"0–"+fmt(max,1)+" A shared scale",620,55,12,DIM,180,false);
  if(w.style.equals("matrix")||w.style.equals("connector")){
   if(w.style.equals("connector")){rect(c,12,56,796,350,0xff172330,18);rect(c,340,48,140,14,0xff8799a4,3);text(c,"Channel schematic",24,416,12,DIM,400,false);}
   for(int i=0;i<6;i++){float x=22+i%3*262,y=66+i/3*171;int col=color(cmp,live,i);rect(c,x,y,252,158,w.style.equals("connector")?0xff090f16:PANEL,w.style.equals("connector")?18:6);
    if(w.style.equals("connector"))line(c,x+16,y+22,x+36,y+22,col,4);
    text(c,"PIN "+(i+1),x+(w.style.equals("connector")?54:16),y+28,20,MUTED,180,false);text(c,fmt(live?snap.currents[i]:Double.NaN,2),x+14,y+98,62,WHITE,201,true);text(c,"A",x+220,y+96,20,col,24,false);
    rect(c,x+16,y+108,220,4,LINE,2);if(Double.isFinite(animated[i]))rect(c,x+16,y+108,(float)(220*Math.min(1,animated[i])),4,col,2);
    text(c,fmt(live?snap.voltages[i]:Double.NaN,2)+" V  ·  peak "+fmt(live?snap.peaks[i]:Double.NaN,2)+" A",x+16,y+139,15,DIM,220,false);
   }
  }else if(w.style.equals("bars")){
   for(int i=0;i<6;i++){float y=84+i*52;int col=color(cmp,live,i);text(c,"PIN "+(i+1),24,y,19,MUTED,105,false);text(c,fmt(live?snap.currents[i]:Double.NaN,2)+" A",126,y+2,32,WHITE,190,true);rect(c,330,y-18,350,12,LINE,6);if(Double.isFinite(animated[i]))rect(c,330,y-18,(float)(350*Math.min(1,animated[i])),12,col,6);text(c,fmt(live?snap.voltages[i]:Double.NaN,2)+" V",700,y,17,DIM,100,true);}
  }else if(w.style.equals("dials")){
   for(int i=0;i<6;i++){float x=146+i%3*264,y=148+i/3*177;int col=color(cmp,live,i);p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(9);p.setColor(LINE);c.drawArc(x-67,y-67,x+67,y+67,144,252,false,p);if(Double.isFinite(animated[i])){p.setColor(col);c.drawArc(x-67,y-67,x+67,y+67,144,(float)(252*Math.min(1,animated[i])),false,p);}p.setStyle(Paint.Style.FILL);
    text(c,"PIN "+(i+1),x-35,y-22,18,MUTED,94,false);text(c,fmt(live?snap.currents[i]:Double.NaN,2),x-61,y+17,37,WHITE,125,true);text(c,"A",x-6,y+44,18,col,30,false);text(c,fmt(live?snap.voltages[i]:Double.NaN,2)+" V",x-47,y+83,16,DIM,105,true);
   }
  }else if(w.style.equals("columns")){
   for(int i=0;i<6;i++){float x=25+i*131;int col=color(cmp,live,i);text(c,"PIN "+(i+1),x+22,87,20,MUTED,105,false);rect(c,x+32,115,64,175,LINE,8);if(Double.isFinite(animated[i])){float h=(float)(175*Math.min(1,animated[i]));rect(c,x+32,290-h,64,h,col,6);}text(c,fmt(live?snap.currents[i]:Double.NaN,2),x,342,35,WHITE,122,true);text(c,"A",x+53,370,18,col,30,false);text(c,fmt(live?snap.voltages[i]:Double.NaN,2)+" V",x+4,402,16,DIM,123,true);}
  }else{
   rect(c,22,63,302,344,0xff101820,6);for(int i=0;i<8;i++){rect(c,37,85+i*34,26,22,0xff2b3945,2);rect(c,283,85+i*34,23,22,0xff2b3945,2);line(c,64,96+i*34,104,178+i*9,LINE,1);line(c,282,96+i*34,242,178+i*9,LINE,1);}
   rect(c,86,121,174,167,0xff71818e,8);rect(c,94,129,158,151,0xff192630,5);text(c,"GPU",144,160,20,MUTED,90,false);text(c,fmt(HostFrame.number(gpu,"temperatureC",0,150),0)+"°",114,231,58,WHITE,133,true);
   text(c,"Memory "+fmt(HostFrame.number(gpu,"memoryTemperatureC",0,150),0)+"°C",43,316,21,MUTED,260,false);text(c,"Hotspot "+fmt(HostFrame.number(gpu,"hotspotTemperatureC",0,150),0)+"°C",43,347,21,MUTED,260,false);text(c,"Sensor overview · schematic",39,399,15,DIM,274,false);
   JSONObject f=live?snap.fan(1):HostFrame.fan(gpu,1);text(c,"FAN 1  "+fmt(f==null?Double.NaN:HostFrame.number(f,"rpm",0,50000),0)+" RPM",43,376,18,MUTED,260,false);
   for(int i=0;i<6;i++){float x=346+i%2*226,y=69+i/2*115;int col=color(cmp,live,i);rect(c,x,y,212,104,PANEL,5);text(c,"PIN "+(i+1),x+10,y+26,18,MUTED,190,false);text(c,fmt(live?snap.currents[i]:Double.NaN,2),x+8,y+76,53,WHITE,174,true);text(c,"A",x+187,y+74,19,col,22,false);rect(c,x+11,y+92,190,4,LINE,2);if(Double.isFinite(animated[i]))rect(c,x+11,y+92,(float)(190*Math.min(1,animated[i])),4,col,2);}
  }
  String state=cmp.optString("state"),label=!live?(status.equals("STALE")?"Pin data stale":"Pin data unavailable"):state.equals("IMBALANCE")?"Current imbalance":state.equals("LOW_LOAD")?"Low load":state.equals("BALANCED")?"Balanced":state.equals("DEVIATION_PENDING")?"Deviation pending":state.equals("RECOVERING")?"Recovering":"Pin data unavailable";
  line(c,22,423,798,423,LINE,1);text(c,label,24,450,21,state.equals("IMBALANCE")?0xffffb198:accent,300,false);text(c,"Spread "+fmt(Snapshot.number(cmp,"spreadA"),2)+" A",338,450,18,MUTED,250,false);text(c,fmt(Snapshot.number(cmp,"meanA"),2)+" A avg",619,450,19,WHITE,180,true);text(c,"Current-sharing diagnostic · not an electrical safety limit",24,472,13,DIM,765,false);c.restore();
 }
}

