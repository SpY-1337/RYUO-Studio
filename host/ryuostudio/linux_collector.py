"""Own one native collector; never adopt a foreign localhost feed on Linux."""
import json
from pathlib import Path
import platform
import queue
import subprocess
import sys
import threading
import uuid


def native_environment_error(release=None):
    release = platform.release() if release is None else release
    if 'microsoft' in release.lower() or 'wsl' in release.lower():
        return 'WSL cannot verify native GPU pin hardware; use native Ubuntu/Linux Mint'
    return None


class OwnedLinuxCollector:
    def __init__(self, data_dir, gpu_id='0', *, port=8765, factory=subprocess.Popen):
        self.data_dir=Path(data_dir);self.gpu_id=gpu_id;self.port=port;self.factory=factory
        self.child=None;self.log=None;self.identity=None;self.url=None
    def start(self):
        error=native_environment_error()
        if error:raise RuntimeError(error)
        session=str(uuid.uuid4())
        self.log=(self.data_dir/'linux-collector.log').open('a',encoding='utf-8')
        script=Path(__file__).resolve().parents[1]/'run_linux_collector.py'
        try:
            self.child=self.factory([sys.executable,'-I','-B',str(script),'--parent-pipe','--session-id',session,
                                     '--gpu-id',self.gpu_id,'--port',str(self.port),'--history',str(self.data_dir/'pin-peaks.json')],
                                    stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.log,text=True)
            ready=queue.Queue(maxsize=1)
            def read_ready():
                try:ready.put(self.child.stdout.readline(8193))
                except (OSError,ValueError):ready.put('')
            threading.Thread(target=read_ready,daemon=True).start()
            line=ready.get(timeout=4)
            value=json.loads(line)
            valid=(self.child.poll() is None and type(value) is dict and
                   value.get('collectorPid')==self.child.pid and value.get('sessionId')==session and
                   type(value.get('port')) is int and 1024<=value['port']<=65535 and
                   (self.port==0 or value['port']==self.port))
            if not valid:raise RuntimeError('Owned native collector identity did not match its startup handshake')
            self.identity=(self.child.pid,session);self.port=value['port']
            self.url=f'http://127.0.0.1:{self.port}/api/snapshot'
            return self
        except (OSError,ValueError,queue.Empty,RuntimeError) as error:
            self.close()
            raise RuntimeError(f'Native pin collector could not start; existing ports were preserved: {error}') from error
    def close(self):
        if self.child is not None:
            if self.child.stdin is not None and not self.child.stdin.closed:
                try:self.child.stdin.close()
                except OSError:pass
            if self.child.poll() is None:
                try:self.child.wait(timeout=6)
                except subprocess.TimeoutExpired:
                    self.child.terminate()
                    try:self.child.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        self.child.kill()
                        try:self.child.wait(timeout=1)
                        except subprocess.TimeoutExpired:pass
            if self.child.stdout is not None:self.child.stdout.close()
        if self.log is not None:self.log.close();self.log=None
