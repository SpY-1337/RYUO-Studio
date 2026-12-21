"""Original preset concepts become playable only after validated media publication."""
import copy,json,os,re
from pathlib import Path
from .shows import linked,digest_id,identifier,label
from .backgrounds import _digest,_stamp,_settled

class PresetLibrary:
    def __init__(self,root):self.root=Path(root);self.verified={}
    def _json(self,name):
        path=self.root/name
        if linked(self.root) or linked(path) or not path.is_file() or path.stat().st_size>262144:raise ValueError('Preset catalog unavailable')
        return json.loads(path.read_text(encoding='utf-8'))
    def concepts(self):
        try:
            value=self._json('catalog.json')
            if value.get('format')!='ryuo-preset-concepts' or value.get('version')!=1 or type(value.get('presets')) is not list or len(value['presets'])>64:return []
            rows=value['presets'];seen=set()
            for row in rows:
                if type(row) is not dict or not identifier(row.get('id')) or row['id'] in seen or not label(row.get('title')) or not label(row.get('collection')) or not isinstance(row.get('description'),str) or len(row['description'])>600:return []
                seen.add(row['id'])
            return copy.deepcopy(rows)
        except (OSError,ValueError,TypeError,KeyError):return []
    def _entries(self):
        try:
            value=self._json('manifest.json')
            if value.get('format')!='ryuo-preset-library' or value.get('version')!=1 or type(value.get('clips')) is not list or len(value['clips'])>64:return {}
            result={}
            for c in value['clips']:
                try:
                    ident=c['id'];movie=self.root/c['file'];poster=self.root/c['poster']
                    if not identifier(ident) or c['file']!=ident+'.webm' or c['poster']!=ident+'.jpg' or not digest_id(c['sha256']) or not digest_id(c['posterSha256']) or type(c['bytes']) is not int or not 1<=c['bytes']<=67108864 or (c['width'],c['height'],c['fps'],c['durationSeconds'])!=(2240,1080,30,12) or linked(movie) or linked(poster) or movie.stat().st_size!=c['bytes'] or not 1<=poster.stat().st_size<=2097152:continue
                    if ident in result:return {}
                    result[ident]=copy.deepcopy(c)
                except (OSError,ValueError,TypeError,KeyError):continue
            return result
        except (OSError,ValueError,TypeError,KeyError):return {}
    def list(self):
        entries=self._entries();result=[]
        for concept in self.concepts():
            row=dict(concept,ready=False);entry=entries.get(concept['id'])
            if entry:row.update(ready=True,sha256=entry['sha256'],bytes=entry['bytes'],durationSeconds=12,posterUrl='/api/preset-posters/'+concept['id']+'.jpg')
            result.append(row)
        return result
    def resolve(self,ident):
        entry=self._entries().get(ident)
        if entry is None or not any(c['id']==ident for c in self.concepts()):raise ValueError('Preset has not been prepared')
        path=self.root/entry['file']
        with path.open('rb') as stream:
            stat=os.fstat(stream.fileno());before=_stamp(stat)
            if self.verified.get(ident)!=before or not _settled(stat):
                if _digest(stream)!=entry['sha256'] or _stamp(os.fstat(stream.fileno()))!=before:raise ValueError('Preset media changed')
                self.verified[ident]=before
        return path
    def preview(self,ident,scene):
        self.resolve(ident);entry=self._entries()[ident]
        return dict(format='ryuo-background-library',version=1,storage='pc',clips=[dict(scene=scene,url='/api/backgrounds/'+entry['sha256']+'.webm',sha256=entry['sha256'],bytes=entry['bytes'],width=2240,height=1080,fps=30,durationSeconds=12)])
    def open(self,path):
        match=re.fullmatch(r'/api/backgrounds/([a-f0-9]{64})\.webm',path)
        entry=next((c for c in self._entries().values() if match and c['sha256']==match[1]),None)
        if entry is None:raise ValueError('Unknown preset movie')
        file=self.resolve(entry['id']);return file.open('rb'),entry
    def poster(self,path):
        match=re.fullmatch(r'/api/preset-posters/([a-z0-9][a-z0-9-]{0,59})\.jpg',path)
        entry=self._entries().get(match[1]) if match else None
        if entry is None:raise ValueError('Unknown preset poster')
        with (self.root/entry['poster']).open('rb') as file:
            if _digest(file)!=entry['posterSha256']:raise ValueError('Poster changed')
            file.seek(0);return file.read(2097153)

def preset_package_files(root):
    root=Path(root)
    if not root.exists():return []
    library=PresetLibrary(root);rows=library.list()
    if not rows or any(not row['ready'] for row in rows):raise ValueError('Every preset must be rendered before packaging')
    files=[root/'catalog.json',root/'manifest.json']
    for row in rows:
        files.append(library.resolve(row['id']));library.poster(row['posterUrl']);files.append(root/(row['id']+'.jpg'))
    credits=root/'CREDITS.txt'
    if credits.exists():
        if linked(credits):raise ValueError('Linked preset credits')
        files.append(credits)
    return files
