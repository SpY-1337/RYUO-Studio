"""Trusted title identity for existing Steam profiles and shared-engine folders."""
import re
from .settings import ENUMS

SOURCE_APPS={
    70:{'valve':70,'gearbox':50,'bshift':130},
    220:{'hl2':220,'hl2_complete':220,'episodic':380,'ep2':420,'lostcoast':340},
    10:{'cstrike':10,'czero':80,'czeror':100},
}

def active_media_identity(runtime):
    if not isinstance(runtime,dict) or runtime.get('status') not in ('ACTIVE','HOLDING','MANUAL'):return None
    active=runtime.get('active')
    if not isinstance(active,dict):return None
    identifier=active.get('id');match=re.fullmatch(r'steam-([1-9][0-9]{0,9})',identifier) if isinstance(identifier,str) else None
    if match is None:return None
    app=int(match[1])
    if app>2147483647:return None
    folder=runtime.get('matchedSourceGame')
    if isinstance(folder,str):app=SOURCE_APPS.get(app,{}).get(folder,app)
    return app,active.get('scene')

def preview_media_state(profile,scene):
    """A PC-only appearance choice; never a game-mode or stored-settings write."""
    if not isinstance(profile,str) or re.fullmatch(r'[a-z0-9][a-z0-9-]{0,59}',profile) is None or scene not in ENUMS['scene']:
        raise ValueError('Choose a valid preview profile and scene')
    return dict(status='MANUAL',active=dict(id=profile,scene=scene),matchedSourceGame=None)
