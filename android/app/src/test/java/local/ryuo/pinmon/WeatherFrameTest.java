package local.ryuo.pinmon;

import org.json.*;
import org.junit.Test;
import static org.junit.Assert.*;

public class WeatherFrameTest {
    private JSONObject location() throws Exception {return new JSONObject("{\"name\":\"Bromsgrove\",\"region\":\"England\",\"country\":\"United Kingdom\",\"latitude\":52.365839,\"longitude\":-2.063775,\"timezone\":\"Europe/London\"}");}
    private JSONObject profileRecord() throws Exception {
        JSONObject r=new JSONObject("{\"format\":\"ryuo-studio\",\"version\":1,\"settings\":{\"scene\":\"orbit\",\"accent\":\"mint\",\"side\":\"weather\",\"front\":60,\"bend\":22,\"fold\":\"right\",\"contrast\":76,\"motion\":35,\"paused\":false,\"guides\":true,\"widgets\":{\"pins\":true,\"gpu\":true,\"cpu\":true,\"board\":true,\"side\":true}}}");
        r.getJSONObject("settings").put("weather",new JSONObject().put("location",location()).put("units","celsius").put("effects",true));return r;
    }
    private SceneProfile profile() throws Exception {return SceneProfile.parse(profileRecord().toString());}
    private JSONObject packet() throws Exception {
        JSONObject data=new JSONObject("{\"temperatureC\":8.3,\"feelsLikeC\":3.6,\"highC\":8.5,\"lowC\":3.4,\"humidityPct\":86,\"windKph\":25.6,\"weatherCode\":3,\"isDay\":true}");
        return new JSONObject().put("studioSchemaVersion",1).put("weather",new JSONObject().put("schemaVersion",1).put("status","LIVE").put("location",location()).put("observedAtMs",1797516900000L).put("ageMs",600000.5).put("data",data));
    }
    @Test public void validForecastConvertsUnitsAndPreservesRealZero() throws Exception {
        JSONObject r=packet();r.getJSONObject("weather").getJSONObject("data").put("temperatureC",0);
        WeatherFrame frame=WeatherFrame.parse(r.toString(),1000,200);assertTrue(frame.live(profile(),1001));assertEquals(0,frame.temperature(profile()),0);
        JSONObject p=profileRecord();p.getJSONObject("settings").getJSONObject("weather").put("units","fahrenheit");SceneProfile f=SceneProfile.parse(p.toString());
        assertEquals(32,frame.temperature(f),.001);assertEquals("°F",WeatherFrame.units(f));assertEquals("Overcast",frame.condition());
    }
    @Test public void forecastHasIndependentProviderTransitAndReceiptAge() throws Exception {
        WeatherFrame frame=WeatherFrame.parse(packet().toString(),1000,500);
        assertEquals(600500.5,frame.ageMs(1000),.001);assertTrue(frame.live(profile(),10000));assertFalse(frame.live(profile(),2100500));assertFalse(frame.live(profile(),999));
    }
    @Test public void wrongPlaceEvenWithTheSameNameIsNotCurrent() throws Exception {
        JSONObject r=packet();r.getJSONObject("weather").getJSONObject("location").put("latitude",53);
        assertFalse(WeatherFrame.parse(r.toString(),1000,0).live(profile(),1001));
    }
    @Test public void frozenWeatherCannotRefreshAcrossDisconnectsOrStalePackets() throws Exception {
        WeatherFrame.History h=new WeatherFrame.History();h.accept(WeatherFrame.parse(packet().toString(),1000,0));
        h.accept(WeatherFrame.parse(packet().toString(),2100000,0));assertFalse(h.live(profile(),2101001));
        h.disconnected();h.accept(WeatherFrame.parse(packet().toString(),2200000,0));assertFalse(h.live(profile(),2200001));
        JSONObject newer=packet();newer.getJSONObject("weather").put("observedAtMs",1797517800000L).put("ageMs",1000);
        h.accept(WeatherFrame.parse(newer.toString(),2200100,0));assertTrue(h.live(profile(),2200101));
        JSONObject stale=newer.getJSONObject("weather");stale.put("status","STALE").put("ageMs",2700001).put("data",JSONObject.NULL);
        h.accept(WeatherFrame.parse(newer.toString(),2200200,0));
        stale.put("status","LIVE").put("ageMs",0).put("data",packet().getJSONObject("weather").getJSONObject("data"));
        h.accept(WeatherFrame.parse(newer.toString(),2200300,0));assertFalse(h.live(profile(),2200301));
    }
    @Test public void malformedValuesCodesBooleansAndDemoStatusAreRejected() throws Exception {
        JSONObject large=packet();large.put("studioSchemaVersion",4294967297L);assertThrows(IllegalArgumentException.class,()->WeatherFrame.parse(large.toString(),1000,0));
        JSONObject nested=packet();nested.getJSONObject("weather").put("schemaVersion",4294967297L);assertThrows(IllegalArgumentException.class,()->WeatherFrame.parse(nested.toString(),1000,0));
        for(Object value:new Object[]{true,"8",JSONObject.NULL}){JSONObject r=packet();r.getJSONObject("weather").getJSONObject("data").put("temperatureC",value);assertThrows(IllegalArgumentException.class,()->WeatherFrame.parse(r.toString(),1000,0));}
        for(String key:new String[]{"weatherCode","isDay"}){JSONObject r=packet();r.getJSONObject("weather").getJSONObject("data").put(key,key.equals("weatherCode")?999:1);assertThrows(IllegalArgumentException.class,()->WeatherFrame.parse(r.toString(),1000,0));}
        JSONObject r=packet();r.getJSONObject("weather").put("status","PREVIEW");assertThrows(IllegalArgumentException.class,()->WeatherFrame.parse(r.toString(),1000,0));
    }
    @Test public void olderObservationCannotReturnAfterANewerOne() throws Exception {
        WeatherFrame.History h=new WeatherFrame.History();h.accept(WeatherFrame.parse(packet().toString(),1000,0));
        JSONObject newer=packet();newer.getJSONObject("weather").put("observedAtMs",1797517800000L).put("ageMs",1000);
        h.accept(WeatherFrame.parse(newer.toString(),2200000,0));assertTrue(h.live(profile(),2200001));
        h.accept(WeatherFrame.parse(packet().toString(),2200100,0));assertFalse(h.live(profile(),2200101));
        assertEquals("STALE",h.status(profile(),2200101));
    }
    @Test public void locationSwitchCannotForgetOriginalForecastAge() throws Exception {
        WeatherFrame.History h=new WeatherFrame.History();h.accept(WeatherFrame.parse(packet().toString(),1000,0));
        JSONObject other=packet();other.getJSONObject("weather").getJSONObject("location").put("latitude",53);
        h.accept(WeatherFrame.parse(other.toString(),2100000,0));h.disconnected();
        h.accept(WeatherFrame.parse(packet().toString(),2200000,0));assertFalse(h.live(profile(),2200001));
    }
    @Test public void boundedHistoryFailsClosedWhenOldLocationIsForgotten() throws Exception {
        WeatherFrame.History h=new WeatherFrame.History();h.accept(WeatherFrame.parse(packet().toString(),1000,0));
        for(int i=0;i<40;i++){
            JSONObject other=packet();other.getJSONObject("weather").getJSONObject("location").put("latitude",i);
            h.accept(WeatherFrame.parse(other.toString(),2000+i,0));
        }
        h.accept(WeatherFrame.parse(packet().toString(),2200000,0));assertFalse(h.live(profile(),2200001));
    }
    @Test public void unavailableWeatherCannotLeaveOldValuesInAccessibility() throws Exception {
        WeatherFrame.History h=new WeatherFrame.History();h.accept(WeatherFrame.parse(packet().toString(),1000,0));assertTrue(h.description(profile(),1001).contains("8.3"));
        h.disconnected();assertFalse(h.description(profile(),1002).contains("8.3"));assertTrue(h.description(profile(),1002).contains("UNAVAILABLE"));
        assertFalse(h.description(profile(),3000000).contains("8.3"));
    }
    @Test public void oldProfilesStayValidAndInvalidWeatherCannotChangeGeometry() throws Exception {
        JSONObject old=profileRecord();old.getJSONObject("settings").remove("weather");SceneProfile legacy=SceneProfile.parse(old.toString());assertNull(legacy.weatherLocation);assertEquals("celsius",legacy.weatherUnits);assertTrue(legacy.weatherEffects);
        for(String units:new String[]{"kelvin",""}){JSONObject r=profileRecord();r.getJSONObject("settings").getJSONObject("weather").put("units",units);assertThrows(IllegalArgumentException.class,()->SceneProfile.parse(r.toString()));}
        JSONObject r=profileRecord();r.getJSONObject("settings").getJSONObject("weather").getJSONObject("location").put("latitude",true);assertThrows(IllegalArgumentException.class,()->SceneProfile.parse(r.toString()));
    }
    @Test public void allRequestedConditionFamiliesAndNightAreMapped() throws Exception {
        int[] codes={0,2,3,45,61,75,86,95,97,99};String[] effects={"sun","partly","clouds","fog","rain","snow","snow","storm","storm","storm"};
        for(int i=0;i<codes.length;i++){JSONObject r=packet();r.getJSONObject("weather").getJSONObject("data").put("weatherCode",codes[i]);assertEquals(effects[i],WeatherFrame.parse(r.toString(),1000,0).effect());}
        JSONObject r=packet();r.getJSONObject("weather").getJSONObject("data").put("weatherCode",0).put("isDay",false);assertEquals("night",WeatherFrame.parse(r.toString(),1000,0).effect());
    }
    @Test public void weatherEffectsNeverOverlapTheFrontCardsForEitherFold() throws Exception {
        for(String fold:new String[]{"right","left"}){JSONObject r=profileRecord();r.getJSONObject("settings").put("fold",fold);SceneProfile p=SceneProfile.parse(r.toString());float[] clip=p.weatherBounds();
            for(int i=0;i<6;i++){float[] card=p.pinBounds(i);assertTrue(card[2]<=clip[0]||card[0]>=clip[2]);}
            assertEquals(896,clip[2]-clip[0],.01);
        }
    }
}
