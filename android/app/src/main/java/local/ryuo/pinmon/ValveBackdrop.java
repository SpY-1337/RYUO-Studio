package local.ryuo.pinmon;

import android.content.Context;
import android.graphics.*;
import org.json.*;
import java.io.*;
import java.nio.charset.StandardCharsets;

/** Artwork only: sensor widgets and their confirmed geometry are drawn afterwards. */
public final class ValveBackdrop {
    private ValveSceneCatalog catalog;
    private final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path path=new Path();
    private final Typeface face=Typeface.create("sans-serif-medium",Typeface.NORMAL);
    public ValveBackdrop(Context context) {
        try(InputStream in=context.getAssets().open("valve-scenes.json");ByteArrayOutputStream out=new ByteArrayOutputStream()) {
            byte[] buffer=new byte[8192];int count;
            while((count=in.read(buffer))!=-1){if(out.size()+count>131072)throw new IOException("Artwork too large");out.write(buffer,0,count);}
            catalog=new ValveSceneCatalog(new String(out.toByteArray(),StandardCharsets.UTF_8));
        }catch(Exception ex){catalog=null;}
    }
    public boolean draw(Canvas c,SceneProfile profile,double time) {
        JSONObject scene=catalog==null?null:catalog.scenes.optJSONObject(profile.scene);if(scene==null)return false;
        int checkpoint=c.save();boolean left=profile.fold.equals("left");if(left){c.translate(2240,0);c.scale(-1,1);}
        try {
            JSONArray sky=scene.getJSONArray("sky");paint.setStyle(Paint.Style.FILL);paint.setColor(Color.WHITE);paint.setShader(new LinearGradient(0,0,0,1080,Color.parseColor(sky.getString(0)),Color.parseColor(sky.getString(1)),Shader.TileMode.CLAMP));c.drawRect(0,0,2240,1080,paint);paint.setShader(null);
            JSONArray layers=scene.getJSONArray("layers");
            for(int i=0;i<layers.length();i++) {
                JSONObject layer=layers.getJSONObject(i);float[] f=ValveSceneCatalog.frame(layer,time,profile.motion,false);c.save();c.translate(f[0],f[1]);
                JSONArray shapes=layer.getJSONArray("shapes");
                for(int j=0;j<shapes.length();j++) {
                    JSONObject q=shapes.getJSONObject(j);JSONArray p=q.getJSONArray("p");String op=q.getString("op");float x=(float)p.getDouble(0),y=(float)p.getDouble(1),w=(float)p.getDouble(2);
                    paint.setColor(Color.parseColor(q.getString("color")));paint.setAlpha((int)(255*f[2]*q.optDouble("a",1)));paint.setStrokeWidth((float)q.optDouble("width",1));paint.setStyle(q.optBoolean("stroke",false)?Paint.Style.STROKE:Paint.Style.FILL);
                    if(op.equals("text")){paint.setTypeface(face);paint.setTextAlign(Paint.Align.CENTER);paint.setTextSize(w);c.save();if(left)c.scale(-1,1,x,y);c.drawText(q.getString("text"),x,y,paint);c.restore();}
                    else if(op.equals("rect"))c.drawRect(x,y,x+w,y+(float)p.getDouble(3),paint);
                    else if(op.equals("ellipse")){float h=(float)p.getDouble(3);c.drawOval(x-w,y-h,x+w,y+h,paint);}
                    else if(op.equals("line"))c.drawLine(x,y,w,(float)p.getDouble(3),paint);
                    else{path.reset();path.moveTo(x,y);for(int k=2;k<p.length();k+=2)path.lineTo((float)p.getDouble(k),(float)p.getDouble(k+1));path.close();c.drawPath(path,paint);}
                }c.restore();
            }
            paint.setStyle(Paint.Style.FILL);paint.setColor(Color.WHITE);paint.setShader(new LinearGradient(0,0,0,1080,new int[]{0x20000000,0x00000000,0xb8000000},new float[]{0,.55f,1},Shader.TileMode.CLAMP));c.drawRect(0,0,2240,1080,paint);paint.setShader(null);return true;
        }catch(JSONException ex){return false;}finally{c.restoreToCount(checkpoint);}
    }
}
