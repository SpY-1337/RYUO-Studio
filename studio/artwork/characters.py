"""Build-only contracts for locally installed game character artwork."""
import hashlib, json, re, math
from pathlib import Path, PurePosixPath

REQUIRED={10,20,30,40,50,60,70,80,100,130,220,240,280,300,320,340,360,380,400,420,440,500,550,570,620,730,1902490}
UNARMED={340,420,620,1902490} # Fisherman, Hunter, Wheatley and Grady.

def relative(value):
    if not isinstance(value,str) or not value or '\\' in value or ':' in value or PurePosixPath(value).is_absolute() or '..' in PurePosixPath(value).parts:
        raise ValueError('Expected a path inside the installed game')
    return value

def load_recipes(path):
    rows=json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(rows,list) or len(rows)!=27:raise ValueError('All 27 Valve titles are required')
    ids=set();slugs=set()
    for row in rows:
        if not isinstance(row,dict) or type(row.get('appId')) is not int or row['appId'] in ids or row.get('engine') not in ('goldsrc','source1','source2'):
            raise ValueError('Invalid game recipe')
        slug=row.get('slug','')
        if not re.fullmatch('[a-z0-9][a-z0-9-]{1,50}',slug) or slug in slugs:raise ValueError('Invalid artwork identity')
        relative(row['game']);relative(row['model'])
        if row.get('weapon'):relative(row['weapon'])
        for model in row.get('extras',[]):relative(model)
        if 'cast' in row:
            if not isinstance(row['cast'],list) or not 1<=len(row['cast'])<=5:raise ValueError('Invalid scene cast')
            for actor in row['cast']:
                relative(actor['model'])
                if actor.get('weapon'):relative(actor['weapon'])
                if row['appId'] not in UNARMED and actor.get('role')!='infected' and not actor.get('weapon'):raise ValueError('Combat/gameplay character needs original equipment')
                if actor.get('weapon') and actor.get('grip') not in ('one-hand','two-hand'):raise ValueError('Weapon needs an explicit grip')
                if actor.get('role') not in ('hero','opponent','infected','ally') or not actor.get('name'):raise ValueError('Missing actor identity')
                if len(actor.get('stage',[]))!=3 or any(type(x) not in (int,float) or not -5<=x<=5 for x in actor['stage']):raise ValueError('Invalid actor stage')
                if type(actor.get('height')) not in (int,float) or not 1<=actor['height']<=4:raise ValueError('Invalid actor scale')
        if not row.get('character') or not row.get('title') or not row.get('family'):raise ValueError('Missing scene identity')
        ids.add(row['appId']);slugs.add(slug)
    if ids!=REQUIRED:raise ValueError('Installed-title coverage is incomplete')
    return rows

def source_record(path):
    path=Path(path);digest=hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda:stream.read(1048576),b''):digest.update(data)
    return dict(path=str(path),bytes=path.stat().st_size,sha256=digest.hexdigest())

def validate_render(record):
    if record.get('appId') not in REQUIRED or not record.get('slug') or not record.get('character'):raise ValueError('Missing game identity')
    if type(record.get('triangles')) is not int or record['triangles']<=0 or type(record.get('texturedMaterials')) is not int or record['texturedMaterials']<=0:raise ValueError('Missing original character geometry or textures')
    if any(record.get(k)!=v for k,v in [('width',2240),('height',1080),('fps',30),('durationSeconds',12)]):raise ValueError('Wrong render format')
    if record.get('motion') not in ('native','authored') or record['motion']=='native' and not record.get('animation'):raise ValueError('Unverified character animation')
    sources=record.get('sources')
    if not isinstance(sources,list) or not sources:raise ValueError('Missing source provenance')
    for s in sources:
        if not s.get('path') or not re.fullmatch('[0-9a-f]{64}',s.get('sha256','')) or type(s.get('bytes')) is not int or s['bytes']<=0:raise ValueError('Invalid source provenance')
    if any(str(n).casefold().startswith('missing_') for n in record.get('imageNames',[])):raise ValueError('Importer placeholders are not original textures')
    if record.get('engine')=='source1' and not any(s['path'].casefold().endswith('.vtf') for s in sources):raise ValueError('Original Source texture hashes are required')
    return record

def validate_equipment(recipe,record):
    expected=[a for a in recipe.get('cast',[]) if a.get('weapon')]
    evidence=record.get('castEvidence',[])
    if len(evidence)!=len(recipe.get('cast',[])) and expected:raise ValueError('Missing equipped cast proof')
    for actor in expected:
        entry=next((r for r in evidence if r.get('name')==actor['name']),None);proof=entry.get('equipment') if entry else None
        if not proof or proof.get('asset')!=actor['weapon'] or not proof.get('visibleMeshes'):raise ValueError('Missing original held weapon')
        if not any(s.get('resource','').casefold()==actor['weapon'].casefold() or s['path'].replace('\\','/').casefold().endswith('/'+actor['weapon'].casefold()) for s in record['sources']):raise ValueError('Missing original weapon resource provenance')
        contacts=proof.get('maximumHandJointToSurfaceMetres',{})
        if len(contacts)<(2 if actor['grip']=='two-hand' else 1) or any(not isinstance(v,(int,float)) or not math.isfinite(v) or not 0<=v<=.16 for v in contacts.values()) or proof.get('samples',0)<73:raise ValueError('Unverified weapon hand contact')
        if not 0<=proof.get('loopMatrixError',1)<=.0001:raise ValueError('Weapon loop does not close')
        visibility=proof.get('visibilitySamples',[])
        if len(visibility)!=5 or min(r.get('visiblePixels',0) for r in visibility)<30:raise ValueError('Weapon hidden or unverified across loop')
    return record
