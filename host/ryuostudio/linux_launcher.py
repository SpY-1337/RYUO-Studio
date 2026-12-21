"""Ubuntu/Mint launcher for the shared Studio UI and an owned local bridge."""
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import queue
import subprocess
import sys
import threading
from urllib.parse import urlsplit
import webbrowser

from .settings import SettingsStore, read_disk_settings


def state_directory(environment=None,home=None):
    env=os.environ if environment is None else environment;user_home=Path.home() if home is None else Path(home)
    base=Path(env.get('XDG_STATE_HOME',''))
    return (base if PurePosixPath(env.get('XDG_STATE_HOME','')).is_absolute() else user_home/'.local/state')/'ryuo-studio'


def import_profile(destination,source):
    source=Path(source);destination=Path(destination)
    if source.is_symlink() or not source.is_file() or source.stat().st_size>65536:raise ValueError('Profile must be a regular settings JSON file')
    if destination.exists():raise ValueError('Existing settings were preserved; use a new state directory to import a profile')
    data=json.loads(source.read_text(encoding='utf-8-sig'))
    if not isinstance(data,dict) or data.get('format')!='ryuo-studio' or type(data.get('version')) is not int or data['version']!=1 or type(data.get('revision')) is not int or data['revision']<0 or data.get('settingsError'):
        raise ValueError('Unsupported or damaged settings profile')
    settings=read_disk_settings(data.get('settings'))
    record=dict(format='ryuo-studio',version=1,revision=data['revision'],settings=settings)
    destination.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    with destination.open('x',encoding='utf-8') as stream:json.dump(record,stream,allow_nan=False,indent=2);stream.write('\n');stream.flush();os.fsync(stream.fileno())


def endpoints(record,pid):
    if not isinstance(record,dict) or record.get('pid')!=pid or record.get('deviceReadOnly') is not True:raise ValueError('Bridge identity mismatch')
    ports=[]
    for key in ('url','deviceUrl'):
        value=record.get(key)
        if not isinstance(value,str):raise ValueError('Missing bridge endpoint')
        parsed=urlsplit(value)
        if parsed.scheme!='http' or parsed.hostname!='127.0.0.1' or parsed.username or parsed.password or parsed.path!='/' or parsed.query or parsed.fragment or parsed.port is None or not 1024<=parsed.port<=65535 or parsed.port==8765:raise ValueError('Invalid local bridge endpoint')
        ports.append(parsed.port)
    if ports[0]==ports[1]:raise ValueError('Private and read-only device endpoints must be separate')
    return record


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--no-browser',action='store_true',help='Print the UI address without opening a browser')
    parser.add_argument('--parent-pipe',action='store_true',help='Close when the launching process closes stdin')
    parser.add_argument('--device',help='Explicit cm16 serial; the feed accepts the supported Android0.5–0.11 receiver')
    parser.add_argument('--adb',help='Path to adb, otherwise discover platform-tools on PATH')
    parser.add_argument('--gpu-id',default='0',help='NVIDIA index, UUID or PCI bus ID')
    parser.add_argument('--data-dir',type=Path,help='Separate state directory (default: XDG_STATE_HOME/ryuo-studio)')
    parser.add_argument('--profile',type=Path,help='Import an existing Windows/Linux profile on first start only')
    args=parser.parse_args(argv)
    if os.name!='posix':parser.error('Use the native Windows app on Windows')
    import fcntl
    os.umask(0o077);root=Path(__file__).resolve().parents[2];data=args.data_dir or state_directory();data.mkdir(parents=True,exist_ok=True,mode=0o700)
    lock_path=data/'studio.lock'
    lock_fd=os.open(lock_path,os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600);lock=os.fdopen(lock_fd,'a+')
    child=None;marker=data/'active.json';log=None;stopped=threading.Event();result=0
    try:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:raise RuntimeError('Studio is already running in this state directory')
        if args.profile:import_profile(data/'settings.json',args.profile)
        if SettingsStore(data/'settings.json').snapshot()['settingsError']:raise RuntimeError('Settings need attention; original file retained')
        command=[sys.executable,'-I','-B',str(root/'host/run_studio.py'),'--assets',str(root/'studio/ui'),'--data-dir',str(data),'--parent-pipe','--gpu-id',args.gpu_id]
        if args.device:command+=['--device',args.device]
        if args.adb:command+=['--adb',args.adb]
        log_path=data/'studio.log'
        if log_path.exists() and log_path.stat().st_size>1048576:log_path.write_text('',encoding='utf-8')
        log=log_path.open('a',encoding='utf-8')
        child=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,text=True,start_new_session=True)
        ready=queue.Queue();threading.Thread(target=lambda:ready.put(child.stdout.readline(8192)),daemon=True).start()
        line=ready.get(timeout=15)
        if not line:
            log.flush();detail=log_path.read_text(encoding='utf-8',errors='replace')[-2000:]
            raise RuntimeError('Local service did not start. '+detail)
        record=endpoints(json.loads(line),child.pid)
        marker.write_text(json.dumps(dict(record,launcherPid=os.getpid(),version='0.8.1',platform='linux'))+'\n',encoding='utf-8')
        if not args.no_browser:webbrowser.open(record['url'])
        print(json.dumps(dict(record,launcherPid=os.getpid(),platform='linux')),flush=True)
        if args.parent_pipe:
            def parent_watch():
                try:
                    while sys.stdin.buffer.read(1):pass
                finally:stopped.set()
            threading.Thread(target=parent_watch,daemon=True).start()
        while not stopped.wait(.2):
            if child.poll() is not None:result=child.returncode or 1;break
    except KeyboardInterrupt:pass
    except Exception as error:
        print('Studio: '+str(error),file=sys.stderr);result=1
    finally:
        if child is not None:
            if child.stdin:child.stdin.close()
            try:child.wait(timeout=12)
            except subprocess.TimeoutExpired:child.terminate();child.wait(timeout=3)
            try:
                if marker.exists() and json.loads(marker.read_text(encoding='utf-8')).get('pid')==child.pid:marker.unlink()
            except (OSError,ValueError):pass
        if log:log.close()
        lock.close()
    return result


if __name__=='__main__':raise SystemExit(main())
