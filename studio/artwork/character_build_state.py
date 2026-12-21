"""Content-bound completion records and isolated intermediates for artwork builds."""
import hashlib,json,uuid
from pathlib import Path

def digest(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as stream:
  for block in iter(lambda:stream.read(1048576),b''):h.update(block)
 return h.hexdigest()

def fingerprint(recipe,inputs,calibration):
 files=[dict(path=str(p),sha256=digest(p)) for p in sorted({Path(p).resolve() for p in inputs},key=str)]
 return hashlib.sha256(json.dumps(dict(recipe=recipe,inputs=files,calibration=calibration),sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def completed(output,signature):
 output=Path(output)
 try:
  record=json.loads((output/'completion.json').read_text())
  if not isinstance(record,dict):return False
  if record.get('format')!='ryuo-character-completion' or record.get('version')!=1 or record.get('fingerprint')!=signature:return False
  files=record['outputs']
  if not isinstance(files,dict):return False
  if not {'movie.webm','preview.png','provenance.json'}<=set(files) or set(files)-{'movie.webm','preview.png','preview-curved.png','provenance.json'}:return False
  for name,info in files.items():
   path=output/name
   if not path.is_file() or path.is_symlink() or path.stat().st_size<=0 or path.stat().st_size!=info['bytes'] or digest(path)!=info['sha256']:return False
  return True
 except (OSError,ValueError,KeyError,TypeError):return False

def record_completion(output,signature,inputs):
 output=Path(output);files={}
 for name in ('movie.webm','preview.png','provenance.json','preview-curved.png'):
  path=output/name
  if name=='preview-curved.png' and not path.exists():continue
  if not path.is_file() or path.is_symlink() or path.stat().st_size<=0:raise ValueError('Cannot complete an empty or linked artwork output')
  files[name]=dict(bytes=path.stat().st_size,sha256=digest(path))
 record=dict(format='ryuo-character-completion',version=1,fingerprint=signature,inputs=sorted({str(Path(p).resolve()) for p in inputs}),outputs=files)
 temporary=output/'completion.partial.json';temporary.write_text(json.dumps(record,indent=2)+'\n');temporary.replace(output/'completion.json');return record

def new_workspace(output):
 path=Path(output).resolve()/'cache'/('build-'+uuid.uuid4().hex);path.mkdir(parents=True,exist_ok=False);return path

def require_original_textures(names):
 invalid=[name for name in names if str(name).casefold().startswith('missing_')]
 if invalid:raise ValueError('Importer placeholder textures are not original game assets: '+', '.join(invalid))

def source_location(manager,resource,fallback=None):
 """Resolve the actual mounted owner after SourceIO has read an asset.

 SourceIO's public owner lookup can stop at gameinfo.txt; its pinned provider
 read cache identifies the leaf mount that supplied these exact bytes.
 """
 if fallback is not None:
  path=Path(fallback).resolve();return str(path),str(path)
 resource_text=str(resource).replace('\\','/');owner=manager
 for _ in range(12):
  table=getattr(owner,'_owner_cache',{})
  child=next((value for key,value in table.items() if str(key).replace('\\','/').casefold()==resource_text.casefold()),None)
  if child is None or child is owner:break
  owner=child
 filepath=Path(str(getattr(owner,'filepath','')))
 if filepath.suffix.casefold()=='.vpk':
  container=filepath.resolve();return str(container)+'!/'+resource_text,str(container)
 root=getattr(owner,'root',None)
 if root is None:raise ValueError('Cannot resolve the original mounted source: '+resource_text)
 path=(Path(str(root))/resource_text).resolve()
 if not path.is_file():raise ValueError('Original mounted source is unavailable: '+str(path))
 return str(path),str(path)
