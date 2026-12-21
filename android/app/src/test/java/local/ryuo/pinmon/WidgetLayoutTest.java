package local.ryuo.pinmon;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;
import static org.junit.Assert.*;

public class WidgetLayoutTest {
    @Test public void eachGroupStyleCarriesAllSixBoundsAndRejectsUnknownFields() throws Exception {
        JSONObject group=pin();group.remove("pin");group.put("id","gpu-pins").put("type","pin-group").put("x",420).put("y",280).put("w",820).put("h",481);
        for(String style:new String[]{"matrix","bars","connector","dials","columns","thermal"}){
            group.put("style",style);WidgetLayout layout=WidgetLayout.parse(custom(group));
            for(int n=0;n<6;n++)assertArrayEquals(new float[]{420,280,1240,761},layout.pinBounds(n),.001f);
        }
        group.put("style","unknown");assertThrows(IllegalArgumentException.class,()->WidgetLayout.parse(custom(group)));
        group.put("style","matrix").put("pin",1);assertThrows(IllegalArgumentException.class,()->WidgetLayout.parse(custom(group)));
    }
    private JSONObject pin() throws Exception {
        return new JSONObject().put("id","pin-1").put("type","pin").put("title","Pin 1").put("pin",1)
            .put("x",1500).put("y",287).put("w",275).put("h",161).put("textScale",100);
    }
    private JSONObject custom(JSONObject widget) throws Exception {
        return new JSONObject().put("version",1).put("mode","custom").put("widgets",new JSONArray().put(widget));
    }
    @Test public void legacyAndCanonicalDefaultsRetainOriginalRenderer() throws Exception {
        assertFalse(SceneProfile.defaults().layout.custom);
        WidgetLayout d=WidgetLayout.parse(new JSONObject().put("version",1).put("mode","default").put("widgets",new JSONArray()));
        assertFalse(d.custom);assertEquals(0,d.widgets.size());
        assertEquals(1238.533,SceneProfile.defaults().pinBounds(5)[2],.02);
    }
    @Test public void customBoundsAllowUserPlacementOnBend() throws Exception {
        WidgetLayout l=WidgetLayout.parse(custom(pin()));assertTrue(l.custom);assertEquals(1,l.widgets.size());
        assertEquals(1500,l.widgets.get(0).x,0);assertEquals(1775,l.pinBounds(0)[2],0);
        assertNull(l.pinBounds(1));assertTrue(l.description().contains("pin-1"));
        assertThrows(UnsupportedOperationException.class,()->l.widgets.clear());
    }
    @Test public void invalidTypesBoundsIdsAndExtraFieldsAreRejected() throws Exception {
        for(String key:new String[]{"x","y","w","h","textScale","pin"}){
            JSONObject w=pin().put(key,true);assertThrows(IllegalArgumentException.class,()->WidgetLayout.parse(custom(w)));
        }
        for(Object[] patch:new Object[][]{{"x",2200},{"x",-1},{"w",149},{"pin",7},{"textScale",161},{"title","bad\nlabel"},{"id","../bad"},{"type","shell"},{"extra",1}}){
            JSONObject w=pin().put((String)patch[0],patch[1]);assertThrows(IllegalArgumentException.class,()->WidgetLayout.parse(custom(w)));
        }
        JSONObject missing=pin();missing.remove("pin");assertThrows(IllegalArgumentException.class,()->WidgetLayout.parse(custom(missing)));
        JSONObject bad=custom(pin()).put("mode","default");assertThrows(IllegalArgumentException.class,()->WidgetLayout.parse(bad));
        JSONObject duplicate=custom(pin());duplicate.getJSONArray("widgets").put(pin());assertThrows(IllegalArgumentException.class,()->WidgetLayout.parse(duplicate));
        JSONObject many=custom(pin());for(int i=0;i<40;i++)many.getJSONArray("widgets").put(pin().put("id","pin-"+(i+2)));assertThrows(IllegalArgumentException.class,()->WidgetLayout.parse(many));
    }
}
