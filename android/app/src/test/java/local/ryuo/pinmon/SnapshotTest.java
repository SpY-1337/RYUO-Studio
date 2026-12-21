package local.ryuo.pinmon;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;
import static org.junit.Assert.*;

public class SnapshotTest {
    private String fixture() throws Exception {
        JSONObject root = new JSONObject();
        root.put("schemaVersion", 1).put("status", "LIVE").put("pinSourceOk", true)
            .put("sourceAgeMs", 0).put("gpu", new JSONObject())
            .put("imbalance", new JSONObject().put("state", "BALANCED"));
        JSONArray pins = new JSONArray();
        for (int pin = 6; pin >= 1; pin--) {
            pins.put(new JSONObject().put("pin", pin).put("currentA", pin)
                .put("voltageV", 12.0).put("peakA", pin + 1));
        }
        return root.put("pins", pins).toString();
    }

    @Test public void reorderedPinsKeepTheirIdentity() throws Exception {
        Snapshot value = Snapshot.parse(fixture(), 1000);
        assertEquals(1.0, value.currents[0], 0);
        assertEquals(6.0, value.currents[5], 0);
        assertTrue(value.isLive(1001));
    }

    @Test public void staleReceiptCannotRemainLive() throws Exception {
        Snapshot value = Snapshot.parse(fixture(), 1000);
        assertTrue(value.isLive(3999));
        assertFalse(value.isLive(4001));
    }
    @Test public void optionalVoltageAndPeakDoNotHideValidCurrents() throws Exception {
        JSONObject data=new JSONObject(fixture());data.getJSONArray("pins").getJSONObject(0).remove("voltageV");data.getJSONArray("pins").getJSONObject(1).put("peakA",-2);
        Snapshot value=Snapshot.parse(data.toString(),1000);assertTrue(value.isLive(1001));assertTrue(Double.isNaN(value.voltages[5]));assertTrue(Double.isNaN(value.peaks[4]));assertEquals(6,value.currents[5],0);
        data.getJSONArray("pins").getJSONObject(2).put("voltageV",30);assertTrue(Double.isNaN(Snapshot.parse(data.toString(),1000).voltages[3]));
    }
    @Test public void partialAndReorderedFansKeepTheirNumericIdentity() throws Exception {
        JSONObject data=new JSONObject(fixture());JSONArray fans=new JSONArray().put(new JSONObject().put("fan",2).put("rpm",600));data.put("gpu",new JSONObject().put("fans",fans));
        Snapshot value=Snapshot.parse(data.toString(),1000);assertNull(value.fan(1));assertEquals(600,Snapshot.number(value.fan(2),"rpm"),0);
        fans.put(new JSONObject().put("fan",1).put("rpm",0));value=Snapshot.parse(data.toString(),1000);assertEquals(0,Snapshot.number(value.fan(1),"rpm"),0);assertEquals(600,Snapshot.number(value.fan(2),"rpm"),0);
    }

    @Test public void hostAgeAndDeviceElapsedAgeAreCombined() throws Exception {
        JSONObject data = new JSONObject(fixture()).put("sourceAgeMs", 2000);
        Snapshot value = Snapshot.parse(data.toString(), 1000);
        assertTrue(value.isLive(1999));
        assertFalse(value.isLive(2001));
    }

    @Test public void delayedTransportCannotRefreshAnOldMeasurement() throws Exception {
        Snapshot value = Snapshot.parse(fixture(), 1000, 2000);
        assertTrue(value.isLive(1999));
        assertFalse(value.isLive(2001));
    }

    @Test public void missingOrDuplicatePinCannotLookLive() throws Exception {
        JSONObject data = new JSONObject(fixture());
        data.getJSONArray("pins").remove(0);
        assertFalse(Snapshot.parse(data.toString(), 1000).isLive(1001));
        data = new JSONObject(fixture());
        data.getJSONArray("pins").getJSONObject(0).put("pin", 1);
        assertFalse(Snapshot.parse(data.toString(), 1000).isLive(1001));
    }

    @Test public void unsupportedSchemaIsRejected() throws Exception {
        JSONObject data = new JSONObject(fixture()).put("schemaVersion", 2);
        assertThrows(IllegalArgumentException.class, () -> Snapshot.parse(data.toString(), 1000));
    }

    @Test public void sourceFailureAndInvalidNumbersCannotLookLive() throws Exception {
        JSONObject data = new JSONObject(fixture()).put("pinSourceOk", false);
        assertFalse(Snapshot.parse(data.toString(), 1000).isLive(1001));
        data = new JSONObject(fixture());
        data.getJSONArray("pins").getJSONObject(0).put("currentA", "NaN");
        assertFalse(Snapshot.parse(data.toString(), 1000).isLive(1001));
    }

    @Test public void fractionalSchemaIsRejected() throws Exception {
        JSONObject data = new JSONObject(fixture()).put("schemaVersion", 1.9);
        assertThrows(IllegalArgumentException.class, () -> Snapshot.parse(data.toString(), 1000));
    }

    @Test public void coercedPrimitivesCannotLookLive() throws Exception {
        for (Object age : new Object[]{"0", 0.5, true}) {
            JSONObject data = new JSONObject(fixture()).put("sourceAgeMs", age);
            assertFalse(Snapshot.parse(data.toString(), 1000).isLive(1001));
        }
        JSONObject data = new JSONObject(fixture()).put("pinSourceOk", "true");
        assertFalse(Snapshot.parse(data.toString(), 1000).isLive(1001));
        for (Object pin : new Object[]{1.9, "1", true}) {
            data = new JSONObject(fixture());
            data.getJSONArray("pins").getJSONObject(5).put("pin", pin);
            assertFalse(Snapshot.parse(data.toString(), 1000).isLive(1001));
        }
    }
}
