package local.ryuo.pinmon;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;
import static org.junit.Assert.*;

public class NativeSceneTest {
    @Test public void pumpKeepsConfirmedWaterChannelAndPreservesRealZero() throws Exception {
        JSONObject aio=new JSONObject().put("name","AIO Pump").put("rpm",0),water=new JSONObject().put("name","Water Pump+ 1").put("rpm",3146);
        JSONObject system=new JSONObject().put("fans",new JSONArray().put(aio).put(water));
        assertSame(water,HostFrame.pump(system));water.put("rpm",0);aio.put("rpm",3100);assertSame(water,HostFrame.pump(system));
        JSONObject generic=new JSONObject().put("name","Cooler pump").put("rpm",2900);
        assertSame(generic,HostFrame.pump(new JSONObject().put("fans",new JSONArray().put(generic))));
        assertNull(HostFrame.pump(new JSONObject().put("fans",new JSONArray().put(new JSONObject().put("name","CPU fan").put("rpm",1000)))));
    }
    private JSONObject profile() throws Exception {
        return new JSONObject("{\"format\":\"ryuo-studio\",\"version\":1,\"settings\":{\"scene\":\"orbit\",\"accent\":\"mint\",\"side\":\"storage\",\"front\":60,\"bend\":22,\"fold\":\"right\",\"contrast\":76,\"motion\":35,\"paused\":false,\"guides\":true,\"widgets\":{\"pins\":true,\"gpu\":true,\"cpu\":true,\"board\":true,\"side\":true}}}");
    }
    private JSONObject host() throws Exception {
        return new JSONObject("{\"studioSchemaVersion\":1,\"system\":{\"status\":\"LIVE\",\"sourceAgeMs\":1000,\"cpu\":{\"packageTemperatureC\":59},\"fans\":[{\"name\":\"Water Pump+ 1\",\"rpm\":0}]},\"storageAgeMs\":200,\"storage\":[{\"id\":\"C:\",\"totalBytes\":8000000000000,\"usedBytes\":3000000000000,\"freeBytes\":5000000000000}]}");
    }
    private Snapshot gpu(long sequence,String session,long receipt) throws Exception {
        JSONObject root=new JSONObject().put("schemaVersion",1).put("status","LIVE").put("pinSourceOk",true).put("sourceAgeMs",0)
            .put("collectorPid",22176).put("sessionId",session).put("sequence",sequence);
        JSONArray pins=new JSONArray();
        for(int i=1;i<=6;i++)pins.put(new JSONObject().put("pin",i).put("currentA",i+.25).put("voltageV",12).put("peakA",i+1));
        return Snapshot.parse(root.put("pins",pins).toString(),receipt,0);
    }
    @Test public void allSixCardsHavePhotoFrontMargin() throws Exception {
        SceneProfile p=SceneProfile.parse(profile().toString());
        for(int i=0;i<6;i++){float[] b=p.pinBounds(i);assertTrue(b[0]>=p.frontStart());assertTrue(b[2]<p.frontStart()+p.frontPixels()-100);assertTrue(b[1]>0&&b[3]<1080);}
        assertEquals(105.4667, p.frontPixels()-p.pinBounds(5)[2],.01);
        assertEquals(60,SceneProfile.defaults().front,0);assertEquals(22,SceneProfile.defaults().bend,0);
    }
    @Test public void leftProfileKeepsCardsInItsFront() throws Exception {
        JSONObject r=profile();r.getJSONObject("settings").put("fold","left");SceneProfile p=SceneProfile.parse(r.toString());
        assertEquals(896,p.frontStart(),.01);assertTrue(p.pinBounds(0)[0]>=896);assertTrue(p.pinBounds(5)[2]<2240);
    }
    @Test public void malformedProfilesCannotReplaceValidGeometry() throws Exception {
        for(String key:new String[]{"front","paused"}){JSONObject r=profile();r.getJSONObject("settings").put(key,"invalid");assertThrows(IllegalArgumentException.class,()->SceneProfile.parse(r.toString()));}
        JSONObject r=profile();r.getJSONObject("settings").put("front",76);final String badGeometry=r.toString();assertThrows(IllegalArgumentException.class,()->SceneProfile.parse(badGeometry));
        r=profile();r.getJSONObject("settings").put("scene","unknown");final String bad=r.toString();assertThrows(IllegalArgumentException.class,()->SceneProfile.parse(bad));
    }
    @Test public void hostAndStorageIncludeTransitAndReceiptAges() throws Exception {
        HostFrame f=HostFrame.parse(host().toString(),1000,1000);
        assertTrue(f.hostLive(1999));assertFalse(f.hostLive(2001));assertTrue(f.storageLive(2700));assertFalse(f.storageLive(2801));
        assertFalse(f.hostLive(999));assertFalse(f.storageLive(999));
    }
    @Test public void zeroIsRealButEmptyOrBooleanMetricsAreNotLive() throws Exception {
        JSONObject r=host();r.getJSONObject("system").remove("cpu");HostFrame f=HostFrame.parse(r.toString(),1000,0);
        assertTrue(f.hostLive(1001));assertEquals(0,HostFrame.number(f.system.getJSONArray("fans").getJSONObject(0),"rpm",0,100000),0);
        r.getJSONObject("system").remove("fans");r.getJSONObject("system").put("cpu",new JSONObject().put("packageTemperatureC",true));
        assertFalse(HostFrame.parse(r.toString(),1000,0).hostLive(1001));
    }
    @Test public void failedHostDoesNotEraseFreshStorage() throws Exception {
        JSONObject r=host();r.getJSONObject("system").put("status","UNAVAILABLE");HostFrame f=HostFrame.parse(r.toString(),1000,0);
        assertFalse(f.hostLive(1001));assertTrue(f.storageLive(1001));
    }
    @Test public void replayCannotRefreshAcrossFailuresAndOldSequences() throws Exception {
        GpuHistory h=new GpuHistory();assertTrue(h.accept(gpu(42,"one",1000)));assertTrue(h.isLive(1001));
        h.accept(gpu(42,"one",3500));assertFalse(h.isLive(4001));h.disconnected();h.accept(gpu(42,"one",4500));assertFalse(h.isLive(4501));
        h.accept(gpu(43,"one",5000));assertTrue(h.isLive(5001));assertFalse(h.accept(gpu(42,"one",5100)));assertFalse(h.isLive(5101));
        h.accept(gpu(1,"two",5200));assertTrue(h.isLive(5201));
    }
    @Test public void staleAccessibilityNeverReportsPreviousCurrents() throws Exception {
        GpuHistory h=new GpuHistory();h.accept(gpu(2,"one",1000));assertTrue(h.description(1001).contains("6.25"));
        assertFalse(h.description(4001).contains("6.25"));assertTrue(h.description(4001).contains("cleared"));
        h.disconnected();assertFalse(h.description(1200).contains("6.25"));
    }
    @Test public void staleFirstReplayAndOlderSequenceCannotBecomeLive() throws Exception {
        GpuHistory h=new GpuHistory();
        Snapshot s=gpu(42,"one",10000);
        JSONObject raw=new JSONObject().put("schemaVersion",1).put("status","LIVE").put("pinSourceOk",true).put("collectorPid",22176).put("sessionId","one").put("sequence",42).put("sourceAgeMs",3001);
        JSONArray pins=new JSONArray();for(int i=1;i<=6;i++)pins.put(new JSONObject().put("pin",i).put("currentA",i+.25).put("voltageV",12));raw.put("pins",pins);
        h.accept(Snapshot.parse(raw.toString(),10000));h.accept(gpu(42,"one",10100));assertFalse(h.isLive(10101));assertFalse(h.description(10101).contains("6.25"));
        h.accept(gpu(43,"one",11000));assertTrue(h.isLive(11001));
        raw.put("sequence",44);h.accept(Snapshot.parse(raw.toString(),12000));assertFalse(h.accept(gpu(43,"one",12100)));assertFalse(h.isLive(12101));
    }
    @Test public void staleAfterLiveTightensTheCaptureFloor() throws Exception {
        GpuHistory h=new GpuHistory();h.accept(gpu(42,"one",10000));
        JSONObject raw=new JSONObject().put("schemaVersion",1).put("status","LIVE").put("pinSourceOk",true).put("collectorPid",22176).put("sessionId","one").put("sequence",42).put("sourceAgeMs",3001);
        JSONArray pins=new JSONArray();for(int i=1;i<=6;i++)pins.put(new JSONObject().put("pin",i).put("currentA",i+.25).put("voltageV",12));raw.put("pins",pins);
        h.accept(Snapshot.parse(raw.toString(),10100));h.accept(gpu(42,"one",10200));assertFalse(h.isLive(10201));
    }
    @Test public void visibilityGenerationsDropOldCallbacks() {
        PollEpoch e=new PollEpoch();long first=e.begin();assertTrue(e.accepts(first));e.end();assertFalse(e.accepts(first));long second=e.begin();assertTrue(e.accepts(second));assertFalse(e.accepts(first));
    }
    @Test public void linuxGpuAndStorageRemainIndependentOfUnavailablePins() throws Exception {
        JSONObject r=host();r.put("gpuSensors",new JSONObject().put("status","LIVE").put("sourceAgeMs",100).put("gpu",new JSONObject().put("temperatureC",55).put("powerW",150)));
        r.getJSONArray("storage").getJSONObject(0).put("id","/home").put("freeBytes",4000000000000L);
        HostFrame f=HostFrame.parse(r.toString(),1000,10);assertTrue(f.gpuSensorsLive(1100));assertEquals(55,HostFrame.number(f.gpuData(1100),"temperatureC",0,150),0);assertTrue(f.storageLive(1100));assertFalse(f.gpuSensorsLive(4000));assertFalse(new GpuHistory().isLive(1100));
    }
}
