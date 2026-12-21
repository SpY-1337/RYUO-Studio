"""One optional sensor worker in the existing collector, never another pin reader."""
import copy,threading,time

class ConventionalCache:
    def __init__(self,factory,clock=time.monotonic):
        self.factory=factory;self.clock=clock;self.lock=threading.Lock();self.stop=threading.Event()
        self.data=None;self.captured=None;self.identity={};self.error='Waiting for conventional GPU readings';self.duration=None
        self.worker=threading.Thread(target=self.run,daemon=True);self.worker.start()
    def run(self):
        reader=None
        try:
            while not self.stop.is_set():
                began=self.clock()
                try:
                    if reader is None:reader=self.factory()
                    data=reader.read()
                    with self.lock:
                        self.data=copy.deepcopy(data);self.captured=began;self.error=None;self.duration=max(0,(self.clock()-began)*1000)
                        self.identity={k:data[k] for k in ('pciBusId','name') if k in data}
                except Exception as error:
                    with self.lock:self.data=None;self.captured=began;self.error=str(error)[:240];self.duration=max(0,(self.clock()-began)*1000)
                self.stop.wait(max(.05,.5-(self.clock()-began)))
        finally:
            if reader is not None:reader.close()
    def read(self):
        with self.lock:
            age=None if self.captured is None else self.clock()-self.captured
            # A frame's freshness covers its oldest included measurement. A
            # short cache lease leaves room for the one-second pin cadence;
            # an older optional result is omitted, not relabelled as fresh.
            good=self.data is not None and age is not None and 0<=age<=.75
            data=copy.deepcopy(self.data if good else self.identity)
            data['_conventional']=dict(status='LIVE' if good else 'WAITING' if age is None else 'SOURCE_ERROR' if self.error else 'STALE',sourceAgeMs=None if age is None else max(0,round(age*1000)),queryMs=self.duration,error=self.error)
            if good:data['_capturedMonotonic']=self.captured
            return data
    def close(self):
        self.stop.set();self.worker.join(timeout=1.2)
