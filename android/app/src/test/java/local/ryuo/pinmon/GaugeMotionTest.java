package local.ryuo.pinmon;
import org.junit.Test;
import static org.junit.Assert.*;
public class GaugeMotionTest {
 @Test public void motionNeverRetainsAnExpiredOrUnavailableSample(){
  GaugeMotion g=new GaugeMotion();assertEquals(.2,g.value("pin",.2,0,true),0);assertEquals(.2,g.value("pin",.8,100,true),0);
  double middle=g.value("pin",.8,190,true);assertTrue(middle>.2&&middle<.8);assertEquals(.8,g.value("pin",.8,280,true),0);
  assertTrue(Double.isNaN(g.value("pin",Double.NaN,290,true)));assertEquals(.4,g.value("pin",.4,300,true),0);
  assertEquals(.9,g.value("pin",.9,310,false),0);assertEquals(.1,g.value("pin",.1,0,true),0);
 }
}
