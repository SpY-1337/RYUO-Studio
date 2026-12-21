package local.ryuo.pinmon;
public final class StandaloneConnection {
 private long last;
 public StandaloneConnection(long started){last=started;}
 public void success(long now){last=now;}
 public boolean offline(long now,int graceSeconds){return now-last>=graceSeconds*1000L;}
}
