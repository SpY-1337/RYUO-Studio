package local.ryuo.pinmon;

import java.util.Arrays;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** A received measurement snapshot; freshness uses device elapsed time, not wall time. */
public final class Snapshot {
    public final double[] currents = new double[6];
    public final double[] voltages = new double[6];
    public final double[] peaks = new double[6];
    public final double[] historicalPeaks = new double[6];
    public final JSONObject gpu;
    public final JSONObject diagnostic;
    public final JSONObject config;
    public final String status;
    public final long receivedAt;
    public final long sourceAgeMs;
    public final boolean pinSourceOk;
    public final boolean complete;
    public final long collectorPid,sequence;
    public final String sessionId;

    private Snapshot(JSONObject root, long receivedAt, long transportAgeMs) throws JSONException {
        Object schema = root.opt("schemaVersion");
        if (!integer(schema) || ((Number) schema).longValue() != 1) {
            throw new IllegalArgumentException("Unsupported telemetry schema");
        }
        this.receivedAt = receivedAt;
        this.collectorPid=integer(root.opt("collectorPid"))?((Number)root.opt("collectorPid")).longValue():-1;
        this.sequence=integer(root.opt("sequence"))?((Number)root.opt("sequence")).longValue():-1;
        this.sessionId=root.opt("sessionId") instanceof String?(String)root.opt("sessionId"):"";
        Object age = root.opt("sourceAgeMs");
        long reportedAge = integer(age) ? ((Number) age).longValue() : -1;
        this.sourceAgeMs = reportedAge < 0 || reportedAge > 86400000 || transportAgeMs < 0 || transportAgeMs > 86400000
            ? Long.MAX_VALUE : reportedAge + transportAgeMs;
        this.status = root.optString("status", "WAITING");
        this.pinSourceOk = Boolean.TRUE.equals(root.opt("pinSourceOk"));
        this.gpu = object(root, "gpu");
        this.diagnostic = object(root, "imbalance");
        this.config = object(root, "diagnosticConfig");
        Arrays.fill(currents, Double.NaN);
        Arrays.fill(voltages, Double.NaN);
        Arrays.fill(peaks, Double.NaN);
        Arrays.fill(historicalPeaks, Double.NaN);
        boolean[] seen = new boolean[6];
        boolean valid = true;
        JSONArray pins = root.optJSONArray("pins");
        if (pins == null || pins.length() != 6) valid = false;
        if (pins != null) {
            for (int i = 0; i < pins.length(); i++) {
                JSONObject item = pins.optJSONObject(i);
                if (item == null) { valid = false; continue; }
                Object identity = item.opt("pin");
                long rawPin = integer(identity) ? ((Number) identity).longValue() : -1;
                int pin = rawPin >= 1 && rawPin <= 6 ? (int) rawPin - 1 : -1;
                if (pin < 0 || pin >= 6 || seen[pin]) { valid = false; continue; }
                seen[pin] = true;
                currents[pin] = number(item, "currentA");
                voltages[pin] = number(item, "voltageV");
                peaks[pin] = number(item, "peakA");
                double saved=number(item,"historicalPeakA");historicalPeaks[pin]=saved>=0&&saved<=100?saved:Double.NaN;
                if (voltages[pin] < 8 || voltages[pin] > 16) voltages[pin] = Double.NaN;
                if (peaks[pin] < 0) peaks[pin] = Double.NaN;
                if (!Double.isFinite(currents[pin]) || currents[pin] < 0) valid = false;
            }
        }
        for (boolean found : seen) if (!found) valid = false;
        this.complete = valid;
    }

    public static Snapshot parse(String json, long receivedAt) throws JSONException {
        return parse(json, receivedAt, 0);
    }

    public static Snapshot parse(String json, long receivedAt, long transportAgeMs) throws JSONException {
        return new Snapshot(new JSONObject(json), receivedAt, transportAgeMs);
    }

    public boolean isLive(long now) {
        return complete && pinSourceOk && status.equals("LIVE") && sourceAgeMs >= 0 &&
               sourceAgeMs <= 3000 && now >= receivedAt && now - receivedAt <= 3000 - sourceAgeMs;
    }

    public long ageMs(long now) {
        if (sourceAgeMs < 0 || sourceAgeMs > 86400000) return 86400000;
        return sourceAgeMs + Math.max(0, now - receivedAt);
    }

    public static double number(JSONObject object, String key) {
        Object value = object.opt(key);
        if (!(value instanceof Number)) return Double.NaN;
        double number = ((Number) value).doubleValue();
        return Double.isFinite(number) ? number : Double.NaN;
    }

    public JSONObject fan(int requested) {
        JSONArray fans=gpu.optJSONArray("fans");JSONObject match=null;
        if(fans==null)return null;
        for(int i=0;i<Math.min(128,fans.length());i++){
            JSONObject f=fans.optJSONObject(i);if(f==null)continue;Object id=f.opt("fan");
            if(integer(id)&&((Number)id).longValue()==requested){if(match!=null)return null;match=f;}
        }
        return match;
    }

    private static JSONObject object(JSONObject parent, String key) {
        JSONObject value = parent.optJSONObject(key);
        return value == null ? new JSONObject() : value;
    }

    public static boolean integer(Object value) {
        return value instanceof Integer || value instanceof Long;
    }
}
