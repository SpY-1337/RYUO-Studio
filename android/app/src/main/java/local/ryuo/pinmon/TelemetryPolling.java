package local.ryuo.pinmon;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
/** Independent bounded loops: appearance/standby requests cannot delay sensor refreshes. */
public final class TelemetryPolling {
 private final ScheduledExecutorService workers=Executors.newScheduledThreadPool(3);
 public TelemetryPolling(Runnable gpu,Runnable host,Runnable configuration){
  workers.scheduleWithFixedDelay(gpu,0,1000,TimeUnit.MILLISECONDS);
  if(host!=null)workers.scheduleWithFixedDelay(host,0,500,TimeUnit.MILLISECONDS);
  if(configuration!=null)workers.scheduleWithFixedDelay(configuration,0,1000,TimeUnit.MILLISECONDS);
 }
 public void shutdownNow(){workers.shutdownNow();}
}
