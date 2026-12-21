"""Create a portable source/UI package for Ubuntu and Linux Mint (Python3.10+)."""
from pathlib import Path
import hashlib
import io
import json
import tarfile
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'host'))
from ryuostudio.backgrounds import package_files
from ryuostudio.preset_library import preset_package_files
from ryuostudio.firmware import firmware_package_files


def main():
    output=ROOT/'studio/dist/RYUO-Studio-0.8.1-linux.tar.gz'
    output.parent.mkdir(parents=True,exist_ok=True)
    files={}
    for folder in ('host/ryuostudio','host/pinmon','studio/ui'):
        if (ROOT/folder).is_symlink():raise ValueError('Linked package directory')
        for path in sorted((ROOT/folder).iterdir()):
            if path.is_symlink():raise ValueError('Linked package input')
            if path.is_file() and (path.suffix in ('.py','.js','.mjs','.css','.html','.svg') or path.name=='valve-scenes.json'):files[path.relative_to(ROOT).as_posix()]=path.read_bytes()
    for name in ('host/run_studio.py','host/run_linux_collector.py','host/native_acceptance.py','studio/linux.py','studio/start-studio.sh','studio/README-LINUX.md','studio/RELEASE-NOTES.md','studio/GAME-PROFILES.md','studio/STREAMED-BACKGROUNDS.md','studio/AFTER-HOURS.md','studio/BACKGROUND-LIBRARY.md'):
        if (ROOT/name).is_symlink():raise ValueError('Linked package input')
        raw=(ROOT/name).read_bytes();files[name]=raw.replace(b'\r\n',b'\n').replace(b'\r',b'\n') if name.endswith('.sh') else raw
    files['README.md']=b'# RYUO Studio for Ubuntu / Linux Mint\n\nRun `./start-studio` from this extracted folder. See [Linux setup and upgrades](studio/README-LINUX.md), [Background Library and media repair](studio/BACKGROUND-LIBRARY.md) and [release notes](studio/RELEASE-NOTES.md). Personal settings and media stay outside the package.\n'
    for path in package_files(ROOT/'studio/ui/backgrounds'):files[path.relative_to(ROOT).as_posix()]=path.read_bytes()
    for path in firmware_package_files(ROOT/'studio/ui/firmware'):files[path.relative_to(ROOT).as_posix()]=path.read_bytes()
    for name in ('LICENSE','THIRD_PARTY.md','docs/FIRMWARE-INSTALLATION.md','docs/FIRMWARE-SUPPORT.md','docs/COMPATIBILITY-REPORT.md'):files[name]=(ROOT/name).read_bytes()
    for path in preset_package_files(ROOT/'studio/ui/presets'):files[path.relative_to(ROOT).as_posix()]=path.read_bytes()
    files['start-studio']=b'#!/bin/sh\nset -eu\nSTUDIO_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)\nexec sh "$STUDIO_ROOT/studio/start-studio.sh" "$@"\n'
    manifest=dict(product='RYUO Studio',version='0.8.1',platform='Ubuntu / Linux Mint',requires='Python3.10+, standard browser; adb for optional device connection; FFmpeg/FFprobe for video/photo import and background show preparation; NVIDIA driver/tooling for GPU metrics; labelled Astral hwmon or selected i2c-dev access for pins',sixPinLinuxSupport='native reader implemented; VM kernel-stub/software verified; physical GPU acceptance pending',gameProfiles='shared exact-process detection, personal video library and standalone clocks',files=[dict(path=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()) for name,data in sorted(files.items())])
    files['manifest.json']=(json.dumps(manifest,indent=2)+'\n').encode()
    with tarfile.open(output,'w:gz') as archive:
        for name,data in sorted(files.items()):
            info=tarfile.TarInfo('RYUO-Studio-0.8.1/'+name);info.size=len(data);info.mode=0o755 if name=='start-studio' or name.endswith('.sh') else 0o644;info.mtime=0;archive.addfile(info,io.BytesIO(data))
    print(json.dumps(dict(path=str(output),bytes=output.stat().st_size,sha256=hashlib.sha256(output.read_bytes()).hexdigest(),files=len(files))))


if __name__=='__main__':main()
