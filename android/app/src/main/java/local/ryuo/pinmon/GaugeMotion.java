package local.ryuo.pinmon;
import java.util.LinkedHashMap;
/** Visual bars only; never alters measured numbers, source age or imbalance state. */
public final class GaugeMotion {
 private static final class Value {double from,target;long started;Value(double f,double t,long s){from=f;target=t;started=s;}}
 private final LinkedHashMap<String,Value> values=new LinkedHashMap<>();
 private double at(Value v,long now){double t=Math.max(0,Math.min(1,(now-v.started)/180.));return v.from+(v.target-v.from)*(1-Math.pow(1-t,3));}
 public double value(String key,double target,long now,boolean enabled){
  if(!Double.isFinite(target)){values.remove(key);return Double.NaN;}
  Value v=values.get(key);
  if(!enabled||v==null||now<v.started){v=new Value(target,target,now);values.put(key,v);}
  else if(v.target!=target){v=new Value(at(v,now),target,now);values.put(key,v);}
  if(values.size()>256){values.clear();values.put(key,v);}
  return at(v,now);
 }
}
