"""Blender-only secondary motion on the real imported skeleton."""
import math
from mathutils import Euler,Quaternion,Vector
from character_motion import sample,native_frame,CORES

class RigMotion:
 def __init__(self,root,armature,native,slug,up_axis=2):
  self.root=root;self.rig=armature;self.native=native;self.slug=slug
  self.origin=root.location.copy();self.rotation=root.rotation_euler.copy()
  self.posed={p.name:p.matrix_basis.copy() for p in armature.pose.bones} if armature else {}
  self.baseline=None;self.maxima={};self.origins=[]
  self.last=None
  self.up_axis=up_axis
 def rotate(self,p,axis,angle):
  local=p.bone.matrix_local.to_3x3().inverted()@Vector(axis)
  p.rotation_mode='QUATERNION';p.rotation_quaternion=p.rotation_quaternion@Quaternion(local.normalized(),angle)
 def frame(self,scene,seconds):
  f=native_frame(seconds,self.native[1]) if self.native else seconds*30
  if self.rig:
   for p in self.rig.pose.bones:p.matrix_basis=self.posed[p.name].copy()
  scene.frame_set(int(f),subframe=f%1)
  if self.rig:
   v=sample(self.slug,seconds);bones=self.rig.pose.bones
   # Apply to one central spine/head, not every vertebra cumulatively.
   heads=[p for p in bones if p.name.lower().endswith(('head','head1')) or p.name.lower()=='head_0']
   spines=[p for p in bones if 'spine' in p.name.lower() and not any(s in p.name.lower() for s in ('helper','jiggle','adjust'))]
   up=tuple(1 if i==self.up_axis else 0 for i in range(3))
   if spines:self.rotate(spines[len(spines)//2],up,v['spine'])
   if heads:self.rotate(heads[0],up,v['head'])
   if not self.native and self.slug not in CORES:
    for p in bones:
     n=p.name.lower();left=any(s in n for s in ('_l_','.l_','l ')) or n.endswith(('_l','.l'))
     if left and not any(s in n for s in ('twist','helper')):
      if any(s in n for s in ('upperarm','upper_arm','bicep')):self.rotate(p,(1,0,0),v['arm'])
      elif any(s in n for s in ('forearm','lowerarm','elbow')):self.rotate(p,(0,1,0),v['elbow'])
   for p in bones:
    n=p.name.lower()
    if self.slug in CORES:
     if n=='eyeball_eye':self.rotate(p,(0,0,1),v['eye'])
     if n in ('eyelid_upper_main','eyelid_lower_main'):self.rotate(p,(1,0,0),v['blink']*(1 if 'upper' in n else -1)*.55)
    elif self.slug=='episode-two':
     if n.endswith(('top_stalk_bone','low_stalk_bone','antennabase')):self.rotate(p,(0,0,1),v['head'])
  v=sample(self.slug,seconds)
  self.root.location=self.origin+Vector((v['x'],v['y'],v['z']))
  self.root.rotation_euler=Euler(tuple(self.rotation[i]+v[k] for i,k in enumerate(('pitch','roll','yaw'))))
 def observe(self):
  if not self.rig:raise ValueError('Character movement requires an imported skeleton')
  current={p.name:p.matrix_basis.to_quaternion() for p in self.rig.pose.bones}
  if self.baseline is None:self.baseline={k:q.copy() for k,q in current.items()}
  for name,q in current.items():
   angle=abs(self.baseline[name].rotation_difference(q).angle)
   angle=min(angle,math.tau-angle);self.maxima[name]=max(self.maxima.get(name,0),angle)
  self.origins.append(tuple(self.root.location))
  self.last=current
 def evidence(self):
  joints={k:round(math.degrees(v),3) for k,v in self.maxima.items() if v>math.radians(2)}
  if not joints:raise ValueError('No verified articulated character motion beyond two degrees')
  closure=max(min(abs(self.baseline[k].rotation_difference(q).angle),math.tau-abs(self.baseline[k].rotation_difference(q).angle)) for k,q in self.last.items())
  if closure>1e-4:raise ValueError('Character pose does not close at the loop boundary')
  spans=[round(max(p[i] for p in self.origins)-min(p[i] for p in self.origins),4) for i in range(3)]
  return dict(version=1,authoredSecondaryAction='hover, eye tracking and eyelids' if self.slug in CORES else 'planted scan and gesture',nativeAction=self.native[0] if self.native else None,jointDegrees=joints,stageTranslationSpan=spans,loopSeconds=12,loopJointErrorDegrees=math.degrees(closure))
