package local.ryuo.pinmon;

/** Visibility and Intent changes invalidate every outstanding network callback. */
public final class PollEpoch {
    private long generation;
    private boolean active;
    public synchronized long begin(){active=true;return ++generation;}
    public synchronized void end(){active=false;++generation;}
    public synchronized boolean accepts(long token){return active&&generation==token;}
}
