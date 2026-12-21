"""Looped authored secondary actions; these are not game-native animations.

Angles are radians, translations are metres on the normalized portrait stage.
Humans keep their planted stage origin. Cores follow an eased hover arc.
"""
import math

CORES={'portal-2','aperture-desk-job'}
QUADRUPEDS={'episode-two'}

def smooth(value):
    value=max(0.,min(1.,value));return value*value*(3-2*value)

def pulse(t,start,peak,end):
    return smooth((t-start)/(peak-start)) if t<peak else 1-smooth((t-peak)/(end-peak))

def sample(slug,seconds):
    t=seconds%12;phase=t/12*math.tau
    # Anticipation leads the arm; the head and forearm settle later.
    gesture=pulse(t,1.0,3.2,6.5);settle=pulse(t,1.25,3.45,6.9)
    scan=math.sin(phase);follow=math.sin(phase-.20)-math.sin(-.20)
    value=dict(x=0.,y=0.,z=0.,yaw=0.,pitch=0.,roll=0.,
               spine=.09*scan,head=.28*follow,arm=.32*gesture,
               elbow=.52*settle,eye=.28*math.sin(phase*2),blink=0.)
    if slug in CORES:
        value.update(x=.48*scan,y=.23*math.sin(phase*2),z=.30*math.sin(phase*2),
                     yaw=.30*scan,pitch=.16*math.sin(phase*2),roll=.12*scan,
                     spine=0.,head=0.,arm=0.,elbow=0.,
                     blink=.9*(pulse(t,4.6,4.78,5.02)+pulse(t,9.8,10.0,10.24)))
    elif slug in QUADRUPEDS:
        value.update(spine=.13*scan,head=.20*follow,arm=0.,elbow=0.,eye=.22*scan)
    elif slug=='dota-2':
        # Axe's original weapon action supplies the silhouette; don't add a wave.
        value.update(arm=0.,elbow=0.,spine=.045*scan,head=.12*follow)
    return value

def native_frame(seconds,count):
    # Round-trip a source action with zero velocity at each end and loop boundary.
    return (.5-.5*math.cos(seconds/12*math.tau))*max(0,count-1)
