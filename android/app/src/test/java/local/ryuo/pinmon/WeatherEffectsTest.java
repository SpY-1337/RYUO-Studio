package local.ryuo.pinmon;

import org.junit.Test;
import static org.junit.Assert.*;

public class WeatherEffectsTest {
    @Test public void rainStaysOnScreenAfterHoursAndWeeksOfUptime(){
        for(double t:new double[]{0,4000,200000,1000000})for(int i=0;i<100;i++){
            float x=WeatherEffects.rainX(i,896,t);
            assertTrue("Drop "+i+" escaped at "+t+": "+x,x>=0&&x<896);
        }
        assertNotEquals(WeatherEffects.rainX(0,896,4000),WeatherEffects.rainX(0,896,4001),.01f);
    }
}
