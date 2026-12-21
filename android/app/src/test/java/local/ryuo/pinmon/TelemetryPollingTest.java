package local.ryuo.pinmon;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.Test;
import static org.junit.Assert.*;
public class TelemetryPollingTest {
 @Test public void stalledConfigurationCannotStarveHostOrPinRefreshes() throws Exception {
  CountDownLatch configurationEntered=new CountDownLatch(1),releaseConfiguration=new CountDownLatch(1),host=new CountDownLatch(3),gpu=new CountDownLatch(2);
  AtomicInteger inside=new AtomicInteger(),maximum=new AtomicInteger();
  TelemetryPolling polling=new TelemetryPolling(gpu::countDown,()->{int active=inside.incrementAndGet();maximum.accumulateAndGet(active,Math::max);host.countDown();inside.decrementAndGet();},()->{configurationEntered.countDown();try{releaseConfiguration.await(5,TimeUnit.SECONDS);}catch(InterruptedException e){Thread.currentThread().interrupt();}});
  try{assertTrue(configurationEntered.await(1,TimeUnit.SECONDS));assertTrue("Host telemetry must continue while appearance is blocked",host.await(2,TimeUnit.SECONDS));assertTrue("Pin telemetry must remain independent",gpu.await(1,TimeUnit.SECONDS));assertEquals(1,maximum.get());}
  finally{releaseConfiguration.countDown();polling.shutdownNow();}
 }
}
