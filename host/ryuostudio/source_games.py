"""Bounded launch-folder identity for Valve's shared engines, never game memory."""
import json
import os
from pathlib import Path
import re
import shlex
import subprocess

SHARED_ENGINES=frozenset({'hl.exe','hl_linux','hl_linux64','hl2.exe','hl2_win64.exe','hl2_linux','hl2_linux64'})
GOLDSRC_ENGINES=frozenset({'hl.exe','hl_linux','hl_linux64'})
_QUERY="Get-CimInstance Win32_Process -Filter \"Name='hl.exe' OR Name='hl2.exe' OR Name='hl2_win64.exe'\" | Select-Object -First 64 Name,CommandLine | ConvertTo-Json -Compress"


def source_game_folder(argv, executable):
    if executable.casefold() not in SHARED_ENGINES or not isinstance(argv,list) or len(argv)>128 or any(not isinstance(v,str) for v in argv):return None
    if sum(map(len,argv))>4096:return None
    values=[]
    for index,argument in enumerate(argv):
        if argument.casefold()=='-game':
            if index+1==len(argv):return None
            values.append(argv[index+1])
        elif argument.casefold().startswith('-game='):values.append(argument[6:])
        elif argument.casefold().startswith('-game'):return None
    if not values and argv and executable.casefold() in GOLDSRC_ENGINES:
        # Steam app70 launches the engine's base game without -game. Missing or
        # unreadable command lines still produce no identity in the adapters.
        invoked=argv[0].replace('\\','/').rsplit('/',1)[-1].casefold()
        return 'valve' if invoked==executable.casefold() else None
    if len(values)!=1:return None
    value=values[0].replace('\\','/').rstrip('/')
    if '..' in value.split('/'):return None
    folder=value.rsplit('/',1)[-1].casefold()
    return folder if re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,39}',folder) else None


def windows_source_game_folders():
    shell=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32/WindowsPowerShell/v1.0/powershell.exe'
    result=subprocess.run([str(shell),'-NoLogo','-NoProfile','-NonInteractive','-Command',_QUERY],capture_output=True,text=True,timeout=1.5,creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode or len(result.stdout)>65536:raise RuntimeError('Shared-engine launch metadata unavailable')
    rows=json.loads(result.stdout or '[]');rows=[rows] if isinstance(rows,dict) else rows
    if not isinstance(rows,list) or len(rows)>64:raise RuntimeError('Invalid shared-engine launch metadata')
    found={}
    for row in rows:
        name=row.get('Name','').casefold();command=row.get('CommandLine')
        if name not in SHARED_ENGINES or not isinstance(command,str) or len(command)>4096:continue
        try:argv=[v[1:-1] if v.startswith('"') and v.endswith('"') else v for v in shlex.split(command,posix=False)]
        except ValueError:continue
        folder=source_game_folder(argv,name)
        if folder:found.setdefault(name,set()).add(folder)
    return found


def linux_source_game_folders(proc=Path('/proc')):
    found={};count=0
    for entry in Path(proc).iterdir():
        if not entry.name.isdigit():continue
        count+=1
        if count>16384:raise RuntimeError('Shared-engine scan exceeds bounded limit')
        try:
            if entry.stat().st_uid!=os.getuid():continue
            with (entry/'cmdline').open('rb') as stream:raw=stream.read(4097)
            if len(raw)>4096 or not raw.endswith(b'\0'):continue
            first=raw.split(b'\0',1)[0].decode('utf-8','replace')
            name=first.replace('\\','/').rsplit('/',1)[-1].casefold()
            if name not in SHARED_ENGINES:continue
            argv=[v.decode('utf-8','replace') for v in raw[:-1].split(b'\0')]
            folder=source_game_folder(argv,name)
            if folder:found.setdefault(name,set()).add(folder)
        except (OSError,ProcessLookupError):continue
    return found


def source_game_folders(names):
    if not SHARED_ENGINES.intersection(v.casefold() for v in names):return {}
    return windows_source_game_folders() if os.name=='nt' else linux_source_game_folders()
