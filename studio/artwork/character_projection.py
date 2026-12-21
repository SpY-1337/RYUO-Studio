"""Build-only anamorphic mapping for the confirmed curved panel/viewing angle.

The movie is prewarped; sensor widgets remain unwarped and legible. Surface and
camera conventions match studio/ui/live-model.js. Horizontal perspective follows
the seated view; each column fits the complete portrait height to the panel.
This avoids cutting off faces at the sloping top edge of the projected bend.
Flat movie files can look stretched; their intended view is the folded screen.
"""
import math
from pathlib import Path

class Projection:
 def __init__(self,front=60,bend=22,angle=56,pitch=30,distance=2.63):
  values=(front,bend,angle,pitch,distance)
  if any(type(v) not in (int,float) or not math.isfinite(v) for v in values) or not 0<front<=100 or not 0<=bend<=100-front or not 0<=angle<90 or not 0<=pitch<80 or distance<=1:raise ValueError('Invalid curved projection')
  self.front=front/100;self.bend=bend/100;self.total=2240/1080;self.radius=self.bend*self.total/(math.pi/2);self.start=-self.front*self.total*.57;self.distance=distance
  sy,cy=math.sin(math.radians(angle)),math.cos(math.radians(angle));sp,cp=math.sin(math.radians(pitch)),math.cos(math.radians(pitch));self.right=(cy,0,-sy);self.up=(-sp*sy,cp,-sp*cy);self.back=(cp*sy,sp,cp*cy)
  corners=[self.project(i/1000,v) for i in range(1001) for v in (0,1)];self.low=tuple(min(p[a] for p in corners) for a in (0,1));self.high=tuple(max(p[a] for p in corners) for a in (0,1))
 def surface(self,u):
  length=self.front*self.total
  if u<=self.front:return self.start+u*self.total,0
  if self.bend and u<=self.front+self.bend:
   a=(u-self.front)/self.bend*math.pi/2;return self.start+length+self.radius*math.sin(a),-self.radius*(1-math.cos(a))
  return self.start+length+self.radius,-self.radius-(u-self.front-self.bend)*self.total
 def project(self,u,v):
  x,z=self.surface(u);point=(x,.5-v,z+.16);depth=self.distance-sum(a*b for a,b in zip(point,self.back))
  return tuple(sum(a*b for a,b in zip(point,axis))/depth for axis in (self.right,self.up))
 def map(self,u,v):
  p=self.project(u,v);top=self.project(u,0)[1];bottom=self.project(u,1)[1]
  return (p[0]-self.low[0])/(self.high[0]-self.low[0]),(top-p[1])/(top-bottom)
 def write_maps(self,directory,width=2240,height=1080):
  import numpy as np
  directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
  u=np.linspace(0,1,width)[None,:];v=np.linspace(0,1,height)[:,None];length=self.front*self.total;a=np.clip((u-self.front)/max(self.bend,1e-12),0,1)*math.pi/2
  x=np.where(u<=self.front,self.start+u*self.total,np.where(u<=self.front+self.bend,self.start+length+self.radius*np.sin(a),self.start+length+self.radius))
  z=np.where(u<=self.front,0,np.where(u<=self.front+self.bend,-self.radius*(1-np.cos(a)),-self.radius-(u-self.front-self.bend)*self.total))+.16;y=.5-v
  depth=self.distance-(x*self.back[0]+y*self.back[1]+z*self.back[2]);px=(x*self.right[0]+y*self.right[1]+z*self.right[2])/depth;py=(x*self.up[0]+y*self.up[1]+z*self.up[2])/depth
  top=(x*self.up[0]+.5*self.up[1]+z*self.up[2])/(self.distance-(x*self.back[0]+.5*self.back[1]+z*self.back[2]))
  bottom=(x*self.up[0]-.5*self.up[1]+z*self.up[2])/(self.distance-(x*self.back[0]-.5*self.back[1]+z*self.back[2]))
  coordinates=((px-self.low[0])/(self.high[0]-self.low[0])*(width-1),(top-py)/(top-bottom)*(height-1))
  paths=[]
  for name,data,maximum in zip(('xmap.pgm','ymap.pgm'),coordinates,(width-1,height-1)):
   path=directory/name;path.write_bytes(f'P5\n{width} {height}\n65535\n'.encode()+np.clip(np.rint(data),0,maximum).astype('>u2').tobytes());paths.append(path)
  return paths
