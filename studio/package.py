"""Bundle this user's existing Python runtime privately; no global installation."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
from ryuostudio.backgrounds import package_files
from ryuostudio.firmware import firmware_package_files

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    project=Path(__file__).resolve().parent.parent
    if args.output.is_symlink(): raise ValueError('Output must not be a symlink')
    output=args.output.resolve()
    if not output.is_relative_to(project/'studio/dist'): raise ValueError('Output must stay in studio/dist')
    if sys.version_info[:3]!=(3,12,10): raise ValueError('Use the pinned existing Python 3.12.10 runtime')
    source=Path(sys.executable).resolve().parent
    def target(relative):
        result=output/relative
        if result.is_symlink() or not result.resolve().is_relative_to(output): raise ValueError('Invalid output entry '+str(result))
        result.parent.mkdir(parents=True,exist_ok=True)
        return result
    def copy(src,relative):
        if src.is_symlink(): raise ValueError('Linked bundle input '+str(src))
        shutil.copy2(src,target(relative))
    for name in ['python.exe','python312.dll','python3.dll']:
        copy(source/name,Path('runtime')/name)
    for item in source.glob('vcruntime*.dll'): copy(item,Path('runtime')/item.name)
    for item in (source/'DLLs').iterdir():
        if item.suffix.lower() in ('.dll','.pyd') and not item.name.startswith(('_test','_tkinter','tcl','tk')):
            copy(item,Path('runtime/DLLs')/item.name)
    excluded={'site-packages','test','tests','idlelib','tkinter','turtledemo','ensurepip','venv','__pycache__'}
    with zipfile.ZipFile(target('runtime/python312.zip'),'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for item in sorted((source/'Lib').rglob('*.py')):
            relative=item.relative_to(source/'Lib')
            if not excluded.intersection(relative.parts):
                if item.is_symlink(): raise ValueError('Linked stdlib input')
                archive.write(item,relative.as_posix())
    target('runtime/python312._pth').write_text('python312.zip\nDLLs\n.\n../host\n',encoding='utf-8')
    for item in (project/'host').rglob('*.py'): copy(item,Path('host')/item.relative_to(project/'host'))
    for item in (project/'studio/ui').iterdir():
        if item.is_file(): copy(item,Path('ui')/item.name)
    for item in package_files(project/'studio/ui/backgrounds'):copy(item,Path('ui/backgrounds')/item.name)
    for item in firmware_package_files(project/'studio/ui/firmware'):copy(item,Path('ui/firmware')/item.name)
    from ryuostudio.preset_library import preset_package_files
    for item in preset_package_files(project/'studio/ui/presets'):copy(item,Path('ui/presets')/item.name)
    for name in ['LICENSE.txt','LICENSE']:
        if (source/name).is_file(): copy(source/name,Path('licenses')/('Python-'+name))
    for item in (project/'studio/tools').iterdir():
        if 'LICENSE' in item.name.upper(): copy(item,Path('licenses')/('WebView2-'+item.name))
    copy(project/'studio/dependencies.json',Path('dependencies.json'))
    readme=(project/'studio/README-RELEASE.md').read_text(encoding='utf-8')
    for before,after in [('(../docs/'+name+')','('+name+')') for name in ('FIRMWARE-INSTALLATION.md','FIRMWARE-SUPPORT.md','COMPATIBILITY-REPORT.md')]+[('(../LICENSE)','(LICENSE)'),('(../THIRD_PARTY.md)','(THIRD_PARTY.md)')]:readme=readme.replace(before,after)
    target('README.md').write_text(readme,encoding='utf-8')
    copy(project/'LICENSE',Path('LICENSE'))
    copy(project/'THIRD_PARTY.md',Path('THIRD_PARTY.md'))
    for name in ('FIRMWARE-INSTALLATION.md','FIRMWARE-SUPPORT.md','COMPATIBILITY-REPORT.md'):copy(project/'docs'/name,Path(name))
    for name in ('README-LINUX.md','INSTALL-WINDOWS.md','RELEASE-NOTES.md','GAME-PROFILES.md','STREAMED-BACKGROUNDS.md','AFTER-HOURS.md','BACKGROUND-LIBRARY.md'):
        raw=(project/'studio'/name).read_text(encoding='utf-8')
        for doc in ('FIRMWARE-INSTALLATION.md','FIRMWARE-SUPPORT.md','COMPATIBILITY-REPORT.md'):raw=raw.replace('(../docs/'+doc+')','('+doc+')')
        target(name).write_text(raw,encoding='utf-8')
    records=[]
    for item in sorted(output.rglob('*')):
        if item.is_file() and item.relative_to(output).as_posix() not in ('manifest.json','SHA256SUMS.txt'):
            if item.is_symlink() or not item.resolve().is_relative_to(output): raise ValueError('Linked bundle file')
            records.append(dict(path=item.relative_to(output).as_posix(),bytes=item.stat().st_size,sha256=hashlib.sha256(item.read_bytes()).hexdigest()))
    target('manifest.json').write_text(json.dumps(dict(product='RYUO Studio',version='0.8.1',privatePython='3.12.10',files=records),indent=2)+'\n',encoding='utf-8')
    lines=[r['sha256']+'  '+r['path'] for r in records]
    lines.append(hashlib.sha256((output/'manifest.json').read_bytes()).hexdigest()+'  manifest.json')
    target('SHA256SUMS.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('Portable bundle:',output)
    print('Manifest files:',len(records),'total bytes:',sum(r['bytes'] for r in records))

if __name__=='__main__': main()
