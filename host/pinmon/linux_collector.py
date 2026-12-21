"""Owned native Linux collector. Hardware I/O stays outside the Studio process."""
import argparse
import json
import os
import sys
import threading
import time
import uuid

from .__main__ import collect
from .linux import LinuxAstralReader,normalize_bdf
from .monitor import ImbalanceTracker, SnapshotStore
from .nvapi import AcquisitionError
from .peaks import PeakArchive,SessionPeaks,default_path
from pathlib import Path


class NativeGpuSensors:
    def __init__(self,backend):self.backend=backend;self.bdf=None
    def select(self,bdf):self.bdf=bdf;self.backend.gpu_id=bdf
    def read(self):
        value=self.backend.read_gpu()
        if value['status']!='LIVE':raise AcquisitionError(value.get('error') or 'Conventional Linux GPU metrics unavailable')
        if self.bdf is None or normalize_bdf(value['gpu'].get('pciBusId'))!=self.bdf:
            raise AcquisitionError('Conventional Linux GPU identity did not match the pin reader')
        return value['gpu']
    def close(self):
        if hasattr(self.backend,'close'):self.backend.close()


def main():
    parser = argparse.ArgumentParser(description='Read-only native Linux Astral six-pin collector')
    parser.add_argument('--gpu-id', default='0')
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--session-id', default=str(uuid.uuid4()))
    parser.add_argument('--parent-pipe', action='store_true')
    parser.add_argument('--history',type=Path,default=default_path())
    parser.add_argument('--diagnose', action='store_true')
    args = parser.parse_args()
    from ryuostudio.linux_collector import native_environment_error
    error = native_environment_error()
    if error:
        print(json.dumps({'status':'UNAVAILABLE','error':error,'measured':False}), flush=True)
        return 2
    if args.diagnose:
        try:
            with LinuxAstralReader(args.gpu_id) as reader:
                print(json.dumps({'status':'MEASURED','sample':reader.read()},allow_nan=False))
            return 0
        except Exception as error:
            print(json.dumps({'status':'UNAVAILABLE','error':str(error),'measured':False}))
            return 2
    if not 0 <= args.port <= 65535 or not 1 <= len(args.session_id) <= 200:
        parser.error('Invalid port or session')
    from .server import create_server
    store = SnapshotStore(identity={'collectorPid':os.getpid(),'sessionId':args.session_id})
    # Bind before starting any hardware acquisition; preserve foreign listeners.
    server = create_server(store, args.port)
    stop = threading.Event()
    tracker = ImbalanceTracker()
    peaks = SessionPeaks()
    history=PeakArchive(args.history)
    from ryuostudio.linux_sources import LinuxSources
    conventional=NativeGpuSensors(LinuxSources(gpu_id=args.gpu_id))
    def acquire():
        reader = None
        last_error = None
        try:
            while not stop.is_set():
                started = time.monotonic()
                try:
                    reader = reader or LinuxAstralReader(args.gpu_id)
                    conventional.select(reader.bdf)
                    # The existing Android app consumes conventional metrics
                    # from this same frame while pins are live. Query them in
                    # this acquisition interval so their age cannot be renewed
                    # by a newer pin sample. Studio also ages its own GPU source.
                    store.publish(collect(reader, conventional, tracker, peaks, history=history))
                    last_error = None
                except Exception as error:
                    message = f'{type(error).__name__}: {error}'
                    store.fail(message); tracker.invalidate()
                    if message != last_error:
                        print(message,file=sys.stderr,flush=True);last_error=message
                    if reader is not None:
                        reader.close();reader=None
                stop.wait(max(.1,1-(time.monotonic()-started)))
        finally:
            history.close()
            if reader is not None:reader.close()
            conventional.close()
    worker = threading.Thread(target=acquire, daemon=True)
    worker.start()
    if args.parent_pipe:
        def parent_watch():
            try:
                while sys.stdin.buffer.read(1):pass
            finally:
                stop.set();server.shutdown()
        threading.Thread(target=parent_watch,daemon=True).start()
    print(json.dumps({'collectorPid':os.getpid(),'sessionId':args.session_id,'port':server.server_port}),flush=True)
    try:
        server.serve_forever(poll_interval=.2)
    except KeyboardInterrupt:
        pass
    finally:
        stop.set();server.server_close();worker.join(timeout=3)
        history.close()
        if worker.is_alive():
            print('Native acquisition did not finish before shutdown; accepted peaks were flushed.',file=sys.stderr)
            return 2
    return 0


if __name__=='__main__':raise SystemExit(main())
