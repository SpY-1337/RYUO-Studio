"""Retry an owned Windows reader without disturbing any existing listener."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time


def port_available(port):
    # A connection timeout is not evidence that a port is unused. An exclusive
    # local bind also detects a bound socket that has not called listen yet.
    with socket.socket() as probe:
        if hasattr(socket,'SO_EXCLUSIVEADDRUSE'):
            probe.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        try:probe.bind(('127.0.0.1',port))
        except OSError:return False
    return True


class WindowsCollector:
    def __init__(self,data_dir,port=8765,clock=time.monotonic,factory=subprocess.Popen,command=None,stop=None):
        self.data_dir=Path(data_dir);self.port=port;self.clock=clock;self.factory=factory
        script=Path(__file__).resolve().parents[1]/'run_collector.py'
        self.command=command or [sys.executable,'-B',str(script),'--port',str(port),'--parent-pipe',
                                 '--history',str(self.data_dir/'pin-peaks.json')]
        self.child=None;self.log=None;self.next_attempt=0.;self.closed=False;self.lock=threading.Lock()
        self.stop=stop

    def ensure_running(self):
        with self.lock:
            if self.closed or self.stop is not None and self.stop.is_set() or self.clock()<self.next_attempt:return
            if self.child is not None and self.child.poll() is None:return
            self.next_attempt=self.clock()+5
            if not port_available(self.port):return
            if self.child is not None and self.child.stdin is not None:
                self.child.stdin.close()
            try:
                if self.log is None:self.log=(self.data_dir/'collector.log').open('a',encoding='utf-8')
                if self.stop is not None and self.stop.is_set():return
                self.child=self.factory(self.command,stdin=subprocess.PIPE,stdout=self.log,stderr=self.log,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
            except OSError as error:
                if self.log is not None:self.log.write(f'Collector start failed: {error}\n');self.log.flush()

    def close(self):
        with self.lock:
            self.closed=True
            child=self.child
            if child is not None:
                if child.stdin is not None and not child.stdin.closed:
                    try:child.stdin.close()
                    except OSError:pass
                if child.poll() is None:
                    try:child.wait(timeout=6)
                    except subprocess.TimeoutExpired:
                        child.terminate()
                        try:child.wait(timeout=2)
                        except subprocess.TimeoutExpired:child.kill();child.wait(timeout=2)
            if self.log is not None:self.log.close();self.log=None
