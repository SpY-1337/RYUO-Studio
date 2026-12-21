package local.ryuo.pinmon;

import android.graphics.*;

/** The approved layered atmosphere, drawn only beyond the calibrated front boundary. */
public final class WeatherEffects {
    private final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path path=new Path();
    private static final double TAU=Math.PI*2;
    private static double fract(double x){return x-Math.floor(x);}
    private static double seed(int i){return fract(Math.sin(i*127.1+311.7)*43758.5453);}
    static float rainX(int i,float w,double t){double depth=.4+seed(i+61)*.9;return(float)(fract(seed(i+1)-t*(22+depth*14)/w)*w);}
    private static int rgba(int color,double a){return(color&0xffffff)|((int)(Math.max(0,Math.min(1,a))*255)<<24);}
    private void circle(Canvas c,float x,float y,float r,int color){paint.setShader(null);paint.setStyle(Paint.Style.FILL);paint.setColor(color);c.drawCircle(x,y,r,paint);}
    private void line(Canvas c,float x,float y,float xx,float yy,int color,float width){paint.setShader(null);paint.setStyle(Paint.Style.STROKE);paint.setColor(color);paint.setStrokeWidth(width);c.drawLine(x,y,xx,yy,paint);paint.setStyle(Paint.Style.FILL);}
    private void cloud(Canvas c,float x,float y,float w,float h,double alpha){
        c.save();c.translate(x,y);c.scale(w,h);paint.setStyle(Paint.Style.FILL);paint.setColor(Color.WHITE);
        paint.setShader(new LinearGradient(0,-1,0,.6f,rgba(0xffdcebf5,alpha),rgba(0xff5d7e99,alpha*.2),Shader.TileMode.CLAMP));
        path.reset();path.moveTo(-.6f,.22f);path.cubicTo(-.85f,.2f,-.83f,-.16f,-.52f,-.2f);path.cubicTo(-.43f,-.62f,-.06f,-.7f,.13f,-.36f);path.cubicTo(.39f,-.59f,.67f,-.3f,.61f,-.07f);path.cubicTo(.95f,-.06f,.87f,.27f,.57f,.29f);path.cubicTo(.2f,.34f,-.23f,.32f,-.6f,.22f);c.drawPath(path,paint);paint.setShader(null);c.restore();
    }
    private void sun(Canvas c,float x,float y,float r,double t,double alpha){
        c.save();c.translate(x,y);c.rotate((float)Math.toDegrees(t*.035));paint.setStyle(Paint.Style.FILL);paint.setColor(Color.WHITE);
        paint.setShader(new RadialGradient(0,0,r*3.4f,new int[]{rgba(0xffffcb6d,alpha*.4),0x00ffbd5b},new float[]{.18f,1},Shader.TileMode.CLAMP));c.drawRect(-r*3.4f,-r*3.4f,r*3.4f,r*3.4f,paint);paint.setShader(null);
        for(int i=0;i<12;i++){c.rotate(30);paint.setColor(rgba(0xffffd996,alpha*.19));path.reset();path.moveTo(r*1.2f,-r*.06f);path.lineTo(r*2.3f,-r*.035f);path.lineTo(r*2.3f,r*.035f);path.lineTo(r*1.2f,r*.06f);path.close();c.drawPath(path,paint);}
        paint.setColor(Color.WHITE);paint.setShader(new RadialGradient(-r*.3f,-r*.3f,r*1.3f,new int[]{rgba(0xffffeebe,alpha),rgba(0xffeeab51,alpha*.8)},null,Shader.TileMode.CLAMP));c.drawCircle(0,0,r,paint);paint.setShader(null);c.restore();
    }
    public void draw(Canvas c,float[] bounds,WeatherFrame frame,double t,float intensity){
        if(frame==null)return;String effect=frame.effect();float w=bounds[2]-bounds[0],h=bounds[3]-bounds[1];
        c.save();c.clipRect(bounds[0],bounds[1],bounds[2],bounds[3]);c.translate(bounds[0],bounds[1]);
        int tint=effect.equals("sun")?0x2eb18438:effect.equals("partly")?0x24829fac:effect.equals("clouds")?0x28829eaf:effect.equals("rain")?0x30497eab:effect.equals("snow")?0x38729ab3:effect.equals("storm")?0x404e547d:effect.equals("fog")?0x25a7b9bb:0x25374d86;
        paint.setColor(Color.WHITE);paint.setStyle(Paint.Style.FILL);paint.setShader(new LinearGradient(0,0,w,h,new int[]{0x00081917,tint,0x1008191f},new float[]{0,.6f,1},Shader.TileMode.CLAMP));c.drawRect(0,0,w,h,paint);paint.setShader(null);
        if((effect.equals("sun")||effect.equals("partly"))&&frame.isDay)sun(c,w*.68f,h*.23f,Math.min(w*.14f,115),t,.6);
        if(effect.equals("night")||(effect.equals("partly")&&!frame.isDay)){
            for(int i=0;i<38;i++)circle(c,(float)(seed(i+3)*w),(float)((seed(i+7)*h+t*(.4+seed(i)))%h),(float)(.7+seed(i+9)*1.5),rgba(0xffcde0ff,.14+seed(i)*.28));
            circle(c,w*.72f,h*.2f,50,0xffd3e2f0);circle(c,w*.72f+22,h*.2f-10,48,0xff132731);
        }
        if(!effect.equals("sun")&&!effect.equals("night")){
            int layers=effect.equals("fog")?7:5;
            for(int i=0;i<layers;i++){double depth=.5+seed(i+33)*.9,span=w+650,drift=(seed(i+17)*span+t*(4+depth*9))%span-325;
                float cy=effect.equals("fog")?(float)(h*(.15+i*.13)+Math.sin(t*.09+i)*15):(float)(h*(.12+seed(i+88)*.37)+Math.sin(t*.14+i)*12);
                cloud(c,(float)drift,cy,(float)(360*depth),(float)(110*depth),(effect.equals("storm")?.18:.13)*depth);
            }
        }
        if(effect.equals("rain")||effect.equals("storm")){
            int count=effect.equals("storm")?100:62;
            for(int i=0;i<count;i++){double depth=.4+seed(i+61)*.9;float x=rainX(i,w,t),y=(float)((seed(i+12)*h+t*(240+depth*210))%(h+90)-45);
                line(c,x,y,x-(float)(8*depth),y+(float)(30*depth),rgba(0xffafd7ed,.1+depth*.2),(float)(.8+depth));
            }
            for(int i=0;i<6;i++){double phase=fract(t*.35+seed(i+45));paint.setStyle(Paint.Style.STROKE);paint.setColor(rgba(0xffacd2e6,(1-phase)*.12));paint.setStrokeWidth(1);float x=(float)(seed(i+54)*w),y=(float)(h*(.82+seed(i+62)*.15)),rx=(float)(phase*48),ry=(float)(phase*9);c.drawOval(x-rx,y-ry,x+rx,y+ry,paint);paint.setStyle(Paint.Style.FILL);}
        }
        if(effect.equals("snow")){
            for(int i=0;i<64;i++){double depth=.35+seed(i+25);float x=(float)((seed(i)*w+Math.sin(t*.35+seed(i+6)*TAU)*22*depth+t*5*depth+w)%w),y=(float)((seed(i+10)*h+t*(18+depth*30))%(h+35)-18);int color=rgba(0xffe2f2fb,.22+depth*.25);circle(c,x,y,(float)(1+depth*3),color);
                if(i%13==0)for(int j=0;j<3;j++){double a=j*Math.PI/3+t*.04,xx=Math.cos(a)*7*depth,yy=Math.sin(a)*7*depth;line(c,x-(float)xx,y-(float)yy,x+(float)xx,y+(float)yy,color,1);}
            }
        }
        if(effect.equals("storm")&&intensity>0){double phase=t%9,pulse=phase<.28?Math.exp(-phase*16):0;if(pulse>.02){paint.setStyle(Paint.Style.STROKE);paint.setColor(rgba(0xffd6d7ff,pulse*.7));paint.setStrokeWidth(2.4f);path.reset();path.moveTo(w*.61f,h*.11f);path.lineTo(w*.56f,h*.24f);path.lineTo(w*.65f,h*.22f);path.lineTo(w*.59f,h*.36f);c.drawPath(path,paint);paint.setStyle(Paint.Style.FILL);cloud(c,w*.62f,h*.17f,240,110,pulse*.14);}}
        paint.setShader(null);paint.setStyle(Paint.Style.FILL);c.restore();
    }
    public void emblem(Canvas c,float x,float y,float size,WeatherFrame frame,double t){
        c.save();c.translate(x,y);String effect=frame==null?"none":frame.effect();
        if((effect.equals("sun")||effect.equals("partly"))&&frame.isDay)sun(c,effect.equals("partly")?-size*.15f:0,-size*.06f,size*.26f,t,.95);
        if(effect.matches("clouds|fog|rain|snow|storm|partly")){cloud(c,(float)Math.sin(t*.16)*size*.025f,0,size*.8f,size*.38f,.9);cloud(c,-size*.2f+(float)Math.sin(t*.13+1)*size*.03f,size*.12f,size*.62f,size*.26f,.6);}
        if(effect.equals("rain")||effect.equals("storm")){for(int i=0;i<3;i++)line(c,-size*.2f+i*size*.2f,size*.25f,-size*.25f+i*size*.2f,size*.4f,effect.equals("storm")?0xffadb8ea:0xff9fd3e4,3);}
        if(effect.equals("snow"))for(int i=0;i<3;i++)circle(c,(i-1)*size*.22f,size*.32f+(float)Math.sin(t+i)*size*.03f,3.5f,0xffd2e8f5);
        if(effect.equals("storm")){paint.setColor(0xffe9d39b);path.reset();path.moveTo(size*.06f,size*.15f);path.lineTo(-size*.1f,size*.4f);path.lineTo(size*.02f,size*.37f);path.lineTo(-size*.07f,size*.56f);path.lineTo(size*.22f,size*.29f);path.lineTo(size*.08f,size*.3f);path.close();c.drawPath(path,paint);}
        if(effect.equals("night")||(effect.equals("partly")&&!frame.isDay)){circle(c,0,0,size*.28f,0xffd2ddeb);circle(c,size*.13f,-size*.07f,size*.26f,0xff0e222a);}
        if(effect.equals("none")){paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(2);paint.setColor(0xff85a69e);c.drawCircle(0,0,size*.23f,paint);paint.setStyle(Paint.Style.FILL);line(c,-size*.08f,0,size*.08f,0,0xff85a69e,2);}
        c.restore();
    }
}
