package local.ryuo.pinmon;

import org.json.*;
import java.util.Arrays;

/** Sanitized auxiliary HUD; receipt/transit/source ages cannot be renewed by drawing. */
public final class GameFrame {
    public final int appId;
    public final String title,subtitle;
    private final boolean visible;
    private final String reported;
    private final long receivedAt,sourceAge;
    private final JSONArray values=new JSONArray();
    public GameFrame(JSONObject root,long receipt,long transit){
        receivedAt=receipt;
        Object id=root.opt("appId"),schema=root.opt("schemaVersion"),age=root.opt("sourceAgeMs");
        long rawId=Snapshot.integer(id)?((Number)id).longValue():0;appId=rawId==730||rawId==570?(int)rawId:0;
        boolean valid=Snapshot.integer(schema)&&((Number)schema).longValue()==1&&(appId==730||appId==570);
        String status=root.optString("status","WAITING");
        visible=valid&&Boolean.TRUE.equals(root.opt("enabled"))&&!Arrays.asList("DISABLED","INACTIVE","UNSUPPORTED").contains(status);
        title=appId==730?"Counter-Strike 2":"Dota 2";
        String sub=root.optString("subtitle","");subtitle=sub.length()<=40&&sub.matches("[A-Za-z0-9_ /.-]*")?sub:"";
        long rawAge=Snapshot.integer(age)?((Number)age).longValue():-1;
        sourceAge=rawAge>=0&&rawAge<=86400000&&transit>=0&&transit<=86400000?rawAge+transit:Long.MAX_VALUE;
        JSONArray rows=root.optJSONArray("rows");boolean good=rows!=null&&rows.length()>0&&rows.length()<=6;
        if(good)for(int i=0;i<rows.length();i++){
            JSONObject row=rows.optJSONObject(i);
            if(row==null||!Arrays.asList("HEALTH","ARMOUR","MANA","LEVEL","K / D / A","AMMO","GOLD","LAST HITS").contains(row.opt("label"))||!(row.opt("value") instanceof String)||!row.optString("value").matches("[0-9 /.-]{1,28}")||!Arrays.asList("","HP","AP","MP","CLIP").contains(row.opt("unit"))){good=false;break;}
        }
        if(good)for(int i=0;i<rows.length();i++)values.put(rows.optJSONObject(i));
        reported="LIVE".equals(status)&&!good?"WAITING":Arrays.asList("LIVE","WAITING","STALE","UNAVAILABLE").contains(status)?status:"WAITING";
    }
    public boolean visible(){return visible;}
    public String status(long now){return "LIVE".equals(reported)&&(now<receivedAt||sourceAge>3000||now-receivedAt>3000-sourceAge)?"STALE":reported;}
    public JSONArray rows(long now){return "LIVE".equals(status(now))?values:new JSONArray();}
    public long age(long now){return sourceAge==Long.MAX_VALUE?sourceAge:sourceAge+Math.max(0,now-receivedAt);}
}
