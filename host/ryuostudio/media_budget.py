"""Serialize admission of completed managed media, including thumbnails."""
from contextlib import contextmanager
from pathlib import Path
import json,os,re,secrets,threading
from .shows import linked

class MediaBudget:
    def __init__(self,folders,limit=4294967296,archive_root=None):
        self.folders=[Path(p) for p in folders];self.limit=limit;self.lock=threading.RLock();self.archive_root=Path(archive_root) if archive_root else None
    def __call__(self):
        with self.lock:
            total=0
            for folder in self.folders:
                if linked(folder):raise ValueError('Linked managed media directory')
                if not folder.exists():continue
                for path in folder.iterdir():
                    if re.fullmatch(r'[a-f0-9]{64}(?:\.thumb)?\.(?:webm|jpg|json)',path.name):
                        if linked(path):raise ValueError('Linked managed media file')
                        if path.is_file():total+=path.stat().st_size
            return total
    @contextmanager
    def publish(self,replacements):
        with self.lock:
            used=self();extra=0
            for source,target in replacements:
                source,target=Path(source),Path(target)
                if linked(source) or linked(target) or target.parent not in self.folders:raise ValueError('Invalid managed publication')
                extra+=source.stat().st_size-(target.stat().st_size if target.exists() else 0)
            if used+extra>self.limit:raise ValueError('Completed media exceeds the managed media budget; the previous show was retained')
            yield
    def latest_archive(self):
        if self.archive_root is None or not self.archive_root.exists():return None
        if linked(self.archive_root):raise ValueError('Linked media archive')
        choices=[p for p in self.archive_root.iterdir() if re.fullmatch('[a-f0-9]{32}',p.name) and p.is_dir() and not linked(p) and any(p.glob('*/*'))]
        return max(choices,key=lambda p:p.stat().st_mtime_ns).name if choices else None
    def archive_unused(self,protected):
        if self.archive_root is None:raise ValueError('Media archive unavailable')
        with self.lock:
            self();identity=secrets.token_hex(16);folder=self.archive_root/identity
            if linked(self.archive_root):raise ValueError('Linked media archive')
            folder.mkdir(parents=True);moves=[];items=0
            try:
                for source_root in self.folders:
                    if source_root.name not in ('media','photos') or not source_root.exists():continue
                    for metadata in source_root.glob('*.json'):
                        sha=metadata.stem
                        if not re.fullmatch('[a-f0-9]{64}',sha) or sha in protected:continue
                        group=[source_root/(sha+suffix) for suffix in ('.webm','.jpg','.thumb.jpg','.json') if (source_root/(sha+suffix)).exists()]
                        if any(linked(p) or not p.is_file() for p in group):continue
                        target_root=folder/source_root.name;target_root.mkdir(exist_ok=True)
                        for source in group:
                            target=target_root/source.name;os.replace(source,target);moves.append((source,target))
                        items+=1
                (folder/'index.json').write_text(json.dumps(dict(files=[str(target.relative_to(folder).as_posix()) for _,target in moves])),encoding='utf-8')
            except Exception:
                for source,target in reversed(moves):
                    if target.exists() and not source.exists():os.replace(target,source)
                raise
            return dict(id=identity,items=items)
    def restore(self,identity):
        if self.archive_root is None or not isinstance(identity,str) or not re.fullmatch('[a-f0-9]{32}',identity):raise ValueError('Choose a managed media archive')
        with self.lock:
            folder=self.archive_root/identity;index=folder/'index.json'
            if any(linked(p) for p in (self.archive_root,folder,index)) or index.stat().st_size>1048576:raise ValueError('Invalid media archive')
            files=json.loads(index.read_text(encoding='utf-8')).get('files');groups={};roots={p.name:p for p in self.folders}
            if not isinstance(files,list) or len(files)>1024:raise ValueError('Invalid media archive')
            for name in files:
                if not isinstance(name,str) or not re.fullmatch(r'(media|photos)/[a-f0-9]{64}(?:\.thumb)?\.(webm|jpg|json)',name):raise ValueError('Invalid archived path')
                kind,leaf=name.split('/');source=folder/kind/leaf
                if kind not in roots or linked(folder/kind) or linked(source):raise ValueError('Linked media archive input')
                groups.setdefault((kind,leaf[:64]),[]).append((source,roots[kind]/leaf))
            planned=[group for group in groups.values() if all(s.is_file() and not t.exists() for s,t in group)];moves=[pair for group in planned for pair in group];completed=[]
            try:
                with self.publish(moves):
                    for source,target in moves:os.replace(source,target);completed.append((source,target))
            except Exception:
                for source,target in reversed(completed):
                    if target.exists() and not source.exists():os.replace(target,source)
                raise
            return dict(id=identity,items=len(planned))

@contextmanager
def publication(quota,replacements):
    if hasattr(quota,'publish'):
        with quota.publish(replacements):yield
    else:
        extra=sum(source.stat().st_size-(target.stat().st_size if target.exists() else 0) for source,target in replacements)
        if quota and quota()+extra>4294967296:raise ValueError('Completed media exceeds the4 GiB budget')
        yield
