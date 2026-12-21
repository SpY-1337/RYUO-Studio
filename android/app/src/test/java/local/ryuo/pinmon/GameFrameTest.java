package local.ryuo.pinmon;
import org.json.*;
import org.junit.Test;
import static org.junit.Assert.*;

public class GameFrameTest {
    private JSONObject game()throws Exception{return new JSONObject().put("schemaVersion",1).put("appId",730).put("enabled",true).put("status","LIVE").put("sourceAgeMs",1000).put("subtitle","de_dust2").put("rows",new JSONArray().put(new JSONObject().put("label","HEALTH").put("value","83").put("unit","HP")));}
    @Test public void sourceTransitAndElapsedTimeAllExpireRows()throws Exception{
        GameFrame frame=new GameFrame(game(),10000,200);
        assertTrue(frame.visible());assertEquals("LIVE",frame.status(11000));assertEquals("83",frame.rows(11000).getJSONObject(0).getString("value"));
        assertEquals("STALE",frame.status(12000));assertEquals(0,frame.rows(12000).length());
    }
    @Test public void malformedAndInactiveFramesNeverDisplayLiveStatistics()throws Exception{
        JSONObject raw=game();raw.getJSONArray("rows").getJSONObject(0).put("value","bad data");
        assertEquals("WAITING",new GameFrame(raw,10,0).status(10));
        assertFalse(new GameFrame(new JSONObject(),10,0).visible());raw.put("enabled",false);assertFalse(new GameFrame(raw,10,0).visible());
    }
}
