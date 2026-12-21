"""Action-scene choreography in normalized stage metres; no game telemetry."""
import math,re

def side(name):
    tokens=re.split(r'[._\s]+',name.lower())
    return 'left' if 'l' in tokens or 'left' in tokens else 'right' if 'r' in tokens or 'right' in tokens else None

def cast(recipe):
    entries=recipe.get('cast')
    if not entries:return [dict(recipe,role='hero',stage=[2,0,.1],height=3.3,heading=0)]
    return [dict(recipe,**actor,cast=None,character=actor['name'],sequence=actor.get('action','walk')) for actor in entries]

def motion(seconds,index,role):
    phase=(seconds%12)/12*math.tau
    offset=index*math.pi*.68;stride=phase*6+offset
    infected=role=='infected'
    return dict(x=.52*math.sin(phase+offset),y=.22*(math.cos(phase+offset)-1),
                z=.028*(1-math.cos(stride*2)),yaw=.28*math.sin(phase+offset),
                head=.16*math.sin(phase*2+offset),spine=.06*math.sin(stride),
                hip=(.60 if infected else .46)*math.sin(stride),
                knee=(.68 if infected else .58)*max(0,math.sin(stride))**2,
                arm=(.46 if infected else .30)*math.sin(stride),
                reach=.42 if infected else 0,cycle=6)

def action_phase(seconds,index=0):
    return ((seconds%12)/12*6+index*.17)%1

def smooth(value):
    value=min(1,max(0,value));return value*value*(3-2*value)
