package local.ryuo.pinmon;

/** Monotonic while running. A restored wall-clock estimate is explicitly unverified. */
public final class StandaloneClock {
 private long utc,elapsed;
 public boolean synced;
 public StandaloneClock(long wall,long now){utc=wall;elapsed=now;}
 public void sync(long value,long now){if(value<946684800000L||value>4102444800000L||now<0)throw new IllegalArgumentException("Time outside bounds");utc=value;elapsed=now;synced=true;}
 public long now(long current){return utc+Math.max(0,current-elapsed);}
 public static StandaloneClock restore(long savedUtc,long savedWall,long wall,long now){long delta=wall-savedWall;return new StandaloneClock(savedUtc>=946684800000L&&savedUtc<=4102444800000L&&delta>=0&&delta<=604800000L?savedUtc+delta:wall,now);}
}
