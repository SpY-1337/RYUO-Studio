"""Assemble verified Windows ZIP and Ubuntu/Mint TAR packages without user data."""
import argparse,hashlib,json,os,re,shutil,tarfile,tempfile,zipfile
from pathlib import Path,PurePosixPath

def require(ok,message):
    if not ok:raise ValueError(message)

def linked(path):
    return any(p.is_symlink() or getattr(p,'is_junction',lambda:False)() for p in (path,*path.parents))

def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def relative(name):
    require(isinstance(name,str) and name and '\\' not in name and ':' not in name,'Invalid package path')
    value=PurePosixPath(name)
    require(not value.is_absolute() and value.as_posix()==name and all(p not in ('.','..') and not p.endswith((' ','.')) and not any(ord(c)<32 for c in p) for p in value.parts),'Unsafe package path')
    return name

def manifest(raw):
    value=json.loads(raw)
    require(value.get('product')=='RYUO Studio' and re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+',value.get('version','')),'Unexpected package product/version')
    rows=value['files'];require(type(rows) is list and 1<=len(rows)<=4096,'Invalid package manifest')
    seen=set()
    for row in rows:
        name=relative(row['path']);require(name.casefold() not in seen and name not in ('manifest.json','SHA256SUMS.txt'),'Duplicate or reserved manifest entry');seen.add(name.casefold())
        require(type(row['bytes']) is int and row['bytes']>=0 and re.fullmatch(r'[a-f0-9]{64}',row['sha256']),'Invalid manifest size/hash')
    return value

def verify_windows(root):
    require(root.is_dir() and not linked(root),'Linked or missing Windows package')
    source=root/'manifest.json';require(not linked(source),'Linked Windows manifest')
    raw=source.read_bytes();value=manifest(raw)
    for row in value['files']:
        path=root/row['path'];require(not linked(path) and path.is_file(),'Linked or missing Windows payload: '+row['path'])
        require(path.stat().st_size==row['bytes'] and digest(path)==row['sha256'],'Windows payload differs: '+row['path'])
    return value,raw

def verify_linux(path,version):
    require(path.is_file() and not linked(path),'Linked or missing Linux package')
    prefix='RYUO-Studio-'+version+'/'
    with tarfile.open(path,'r:gz') as archive:
        members=archive.getmembers();require(1<=len(members)<=4097,'Unexpected Linux archive size')
        names=set()
        for item in members:
            require(item.isfile() and item.name.startswith(prefix),'Unexpected Linux archive member')
            relative(item.name[len(prefix):]);require(item.name.casefold() not in names,'Duplicate Linux archive member');names.add(item.name.casefold())
        raw=archive.extractfile(prefix+'manifest.json').read();value=manifest(raw)
        require(value['version']==version,'Windows and Linux versions differ')
        require(names=={(prefix+row['path']).casefold() for row in value['files']}|{(prefix+'manifest.json').casefold()},'Unlisted Linux archive payload')
        for row in value['files']:
            member=archive.getmember(prefix+row['path']);stream=archive.extractfile(member)
            require(member.size==row['bytes'] and hashlib.file_digest(stream,'sha256').hexdigest()==row['sha256'],'Linux payload differs: '+row['path'])
    return value

def publish(output,name,writer):
    destination=output/name;require(not linked(destination),'Linked release output')
    fd,temporary=tempfile.mkstemp(prefix='.release-',dir=output);os.close(fd);temporary=Path(temporary)
    try:writer(temporary);os.replace(temporary,destination)
    finally:temporary.unlink(missing_ok=True)
    return dict(file=name,bytes=destination.stat().st_size,sha256=digest(destination))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--windows-bundle',required=True,type=Path);parser.add_argument('--linux-archive',required=True,type=Path);parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args();windows,raw=verify_windows(args.windows_bundle);version=windows['version'];linux=verify_linux(args.linux_archive,version)
    output=args.output.absolute();require(not linked(output),'Linked release directory');output.mkdir(parents=True,exist_ok=True)
    def make_zip(path):
        prefix='RYUO-Studio-'+version+'-windows/'
        checks=''.join(row['sha256']+'  '+row['path']+'\n' for row in windows['files'])+hashlib.sha256(raw).hexdigest()+'  manifest.json\n'
        with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
            for row in windows['files']:archive.write(args.windows_bundle/row['path'],prefix+row['path'])
            archive.writestr(prefix+'manifest.json',raw);archive.writestr(prefix+'SHA256SUMS.txt',checks)
    artifacts=[publish(output,'RYUO-Studio-'+version+'-windows-x64.zip',make_zip),publish(output,'RYUO-Studio-'+version+'-linux.tar.gz',lambda target:shutil.copyfile(args.linux_archive,target))]
    record=dict(product='RYUO Studio',version=version,artifacts=artifacts,windowsPayloads=len(windows['files']),linuxPayloads=len(linux['files']),nativeLinuxHardwareAcceptance='PENDING',firmwareIncluded=False,firmwareComponentsIncluded=any(row['path']=='ui/firmware/dashboard.product.patch' for row in windows['files']),userDataIncluded=False)
    (output/'release.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
    (output/'SHA256SUMS.txt').write_text(''.join(row['sha256']+'  '+row['file']+'\n' for row in artifacts)+digest(output/'release.json')+'  release.json\n',encoding='utf-8')
    print(json.dumps(record,indent=2))

if __name__=='__main__':main()
