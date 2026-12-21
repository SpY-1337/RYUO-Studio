package local.ryuo.pinmon;

import java.util.Locale;

/** A repeated collector sequence cannot renew its original monotonic capture time. */
public final class GpuHistory {
    private Snapshot value;
    private long pid=-1,sequence=-1,captureFloor;
    private String session="";
    public boolean accept(Snapshot next){
        if(next==null||next.collectorPid<=0||next.sequence<0||next.sessionId.isEmpty()||next.sessionId.length()>200){value=null;return false;}
        boolean same=pid==next.collectorPid&&session.equals(next.sessionId);
        if(same&&next.sequence<sequence){value=null;return false;}
        long estimate=next.sourceAgeMs>=0&&next.sourceAgeMs<=172800000?next.receivedAt-next.sourceAgeMs:Long.MIN_VALUE;
        if(same&&next.sequence==sequence)captureFloor=Math.min(captureFloor,estimate);
        else{pid=next.collectorPid;session=next.sessionId;sequence=next.sequence;captureFloor=estimate;}
        value=next;
        return true;
    }
    public void disconnected(){value=null;}
    public Snapshot snapshot(){return value;}
    public boolean isLive(long now){return value!=null&&captureFloor!=Long.MIN_VALUE&&value.isLive(now)&&now>=captureFloor&&now-captureFloor<=3000;}
    public long ageMs(long now){return value==null||captureFloor==Long.MIN_VALUE?86400000:Math.min(86400000,Math.max(value.ageMs(now),Math.max(0,now-captureFloor)));}
    public String status(long now){return isLive(now)?"LIVE":value==null?"DISCONNECTED":value.isLive(value.receivedAt)&&ageMs(now)>3000?"STALE":"UNAVAILABLE";}
    public String description(long now){if(!isLive(now))return "GPU "+status(now)+". Pin current values cleared.";StringBuilder s=new StringBuilder("GPU LIVE. Pin currents, amperes: ");for(int i=0;i<6;i++){if(i>0)s.append(", ");s.append(String.format(Locale.US,"%.2f",value.currents[i]));}return s.append(". Sequence ").append(value.sequence).append('.').toString();}
}
