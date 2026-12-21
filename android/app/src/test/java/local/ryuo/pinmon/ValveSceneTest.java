package local.ryuo.pinmon;

import org.json.JSONObject;
import org.junit.Test;
import java.nio.charset.StandardCharsets;
import static org.junit.Assert.*;

public class ValveSceneTest {
    @Test public void sharedCatalogSupportsEverySceneAndPreservesFrontPins() throws Exception {
        String json=new String(getClass().getResourceAsStream("/valve-scenes.json").readAllBytes(),StandardCharsets.UTF_8);
        ValveSceneCatalog catalog=new ValveSceneCatalog(json);
        assertEquals(11,catalog.scenes.length());
        for(java.util.Iterator<String> ids=catalog.scenes.keys();ids.hasNext();) {
            String id=ids.next();
            JSONObject settings=new JSONObject("{\"scene\":\"orbit\",\"accent\":\"mint\",\"side\":\"weather\",\"front\":60,\"bend\":22,\"fold\":\"right\",\"contrast\":76,\"motion\":35,\"paused\":false,\"guides\":false,\"widgets\":{\"pins\":true,\"gpu\":true,\"cpu\":true,\"board\":true,\"side\":true}}");
            settings.put("scene",id);SceneProfile p=SceneProfile.parse(new JSONObject().put("format","ryuo-studio").put("version",1).put("settings",settings).toString());
            assertEquals(id,p.scene);for(int i=0;i<6;i++)assertTrue(p.pinBounds(i)[2]<p.frontPixels()-100);
        }
    }
    @Test public void motionFreezesAndRejectsInvalidCatalog() throws Exception {
        JSONObject layer=new JSONObject("{\"x\":5,\"y\":8,\"dx\":20,\"dy\":10,\"period\":12,\"phase\":0,\"opacity\":0.8,\"pulse\":0.1}");
        assertArrayEquals(ValveSceneCatalog.frame(layer,0,0,false),ValveSceneCatalog.frame(layer,100,0,false),0);
        assertArrayEquals(ValveSceneCatalog.frame(layer,0,35,true),ValveSceneCatalog.frame(layer,100,35,true),0);
        assertFalse(java.util.Arrays.equals(ValveSceneCatalog.frame(layer,0,100,false),ValveSceneCatalog.frame(layer,3,100,false)));
        assertThrows(IllegalArgumentException.class,()->new ValveSceneCatalog("{}"));
    }
}
