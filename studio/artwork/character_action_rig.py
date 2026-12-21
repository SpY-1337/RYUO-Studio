"""Independent cyclic original-action sampling for each real character rig."""
import math,re,bpy
from mathutils import Quaternion,Vector
from character_actions import motion,action_phase,side,smooth
from character_rig_motion import RigMotion

class ActionRig(RigMotion):
 def __init__(self,root,armature,native,slug,up_axis,index,role,mesh_names):
  super().__init__(root,armature,native,slug,up_axis)
  self.index=index;self.role=role;self.channels=[]
  action=armature.animation_data.action if armature and armature.animation_data else None
  if action:
   for curve in action.fcurves:
    match=re.fullmatch(r'pose\.bones\["(.+)"\]\.(location|rotation_quaternion|rotation_euler|scale)',curve.data_path)
    if match and match[1] in armature.pose.bones:self.channels.append((match[1],match[2],curve.array_index,curve))
  if native:
   stationary_arms=set()
   for name in {name for name,_,_,_ in self.channels if any(x in name.lower() for x in ('arm','hand','clavicle'))}:
    curves=[curve for n,_,_,curve in self.channels if n==name]
    if all(max(values:=[c.evaluate(i*(native[1]-1)/8) for i in range(9)])-min(values)<.001 for c in curves):stationary_arms.add(name)
   self.channels=[row for row in self.channels if row[0] not in stationary_arms]
  if armature:armature.animation_data_clear()
  self.native=native if native and self.channels and not any(x in native[0].lower().split(' + ')[0] for x in ('idle','neutral','ref','stand','aim')) else None
  if self.native:
   moving_leg=False
   for name,channel,index,curve in self.channels:
    if channel.startswith('rotation') and any(k in name.lower() for k in ('leg','thigh','calf','knee')):
     values=[curve.evaluate((self.native[1]-1)*i/8) for i in range(9)]
     if max(values)-min(values)>.035:moving_leg=True
   if not moving_leg:self.native=None
  self.up=Vector(tuple(1 if i==up_axis else 0 for i in range(3)))
  legs=[p for p in armature.pose.bones if any(x in p.name.lower() for x in ('thigh','upleg','leg_upper','upper_leg')) or re.search(r' [lr] leg$',p.name.lower()) or (slug=='team-fortress-2' and p.name.lower().startswith('bip_hip_'))]
  left=next((p for p in legs if side(p.name)=='left'),None);right=next((p for p in legs if side(p.name)=='right'),None)
  self.lateral=(right.head-left.head).normalized() if left and right else Vector((0,1,0))
  self.extremities=[]
  bpy.context.view_layer.update()
  self.feet=[p for p in armature.pose.bones if any(k in p.name.lower() for k in ('foot','toe','ankle')) and not any(k in p.name.lower() for k in ('twist','helper','ik_','target'))]
  bounds=[bpy.data.objects[name].matrix_world@Vector(p) for name in mesh_names for p in bpy.data.objects[name].bound_box]
  self.sole_offset=max(0,min(.3,min((armature.matrix_world@p.head).z for p in self.feet)-min(p.z for p in bounds))) if self.feet else 0
 def ground(self):
  if self.feet:
   lowest=min((self.rig.matrix_world@p.head).z for p in self.feet)
   self.root.location.z+=-.035+self.sole_offset-lowest
 def frame(self,scene,seconds):
  for p in self.rig.pose.bones:p.matrix_basis=self.posed[p.name].copy()
  if self.native:
   phase=action_phase(seconds,self.index);f=phase*(self.native[1]-1);blend=smooth((phase-.86)/.14)
   for name,channel,index,curve in self.channels:
    # A short closing blend prevents an action's nonidentical endpoint popping.
    getattr(self.rig.pose.bones[name],channel)[index]=curve.evaluate(f)*(1-blend)+curve.evaluate(0)*blend
   for p in self.rig.pose.bones:
    if p.rotation_mode=='QUATERNION':p.rotation_quaternion.normalize()
  v=motion(seconds,self.index,self.role)
  for p in self.rig.pose.bones:
   n=p.name.lower();which=side(n);opposite=-1 if which=='right' else 1
   if not any(x in n for x in ('twist','helper','jiggle','adjust')):
    if 'head' in n and not any(x in n for x in ('headcrab','headcontrol')):self.rotate(p,self.up,v['head'])
    if not self.native:
     if any(x in n for x in ('thigh','upleg','leg_upper','upper_leg')) or re.search(r' [lr] leg$',n) or (self.slug=='team-fortress-2' and n.startswith('bip_hip_')):self.rotate(p,self.lateral,v['hip']*opposite)
     elif any(x in n for x in ('calf','lowerleg','knee','leg_lower','lower_leg')) or re.search(r' [lr] leg1$',n):self.rotate(p,self.lateral,v['knee'] if which=='left' else .58*max(0,-math.sin((seconds%12)/12*math.tau*6+self.index*math.pi*.68))**2)
     elif not getattr(self,'equipment',None) and any(x in n for x in ('upperarm','upper_arm','arm_upper','bicep')):self.rotate(p,self.lateral,-v['arm']*opposite-v['reach'])
     elif not getattr(self,'equipment',None) and any(x in n for x in ('forearm','lowerarm','elbow','arm_lower','lower_arm')):self.rotate(p,self.lateral,.22+.14*math.sin((seconds%12)/12*math.tau*6))
  self.root.location=self.origin+Vector((v['x']*(.4 if getattr(self,'equipment',None) else 1),v['y'],v['z']))
  self.root.rotation_euler=self.rotation.copy();self.root.rotation_euler.z+=v['yaw']
 def observe(self):
  super().observe()
  self.extremities.append({p.name:tuple(p.head) for p in self.rig.pose.bones if any(x in p.name.lower() for x in ('foot','hand','ankle','wrist','toe'))})
 def evidence(self):
  result=super().evidence();travel={}
  if (Vector(self.origins[0])-Vector(self.origins[-1])).length>1e-4:raise ValueError('Action stage path does not close')
  if not any(v>8 and any(k in name.lower() for k in ('leg','thigh','calf','knee')) for name,v in result['jointDegrees'].items()):raise ValueError('Action scene has no measured leg articulation')
  if self.slug=='team-fortress-2' and not all(result['jointDegrees'].get('bip_hip_'+side,0)>8 for side in ('L','R')):raise ValueError('TF2 requires both hips to articulate')
  for name,first in self.extremities[0].items():
   travel[name]=round(max((Vector(row[name])-Vector(first)).length for row in self.extremities),4)
  if max(travel.values(),default=0)<.03:raise ValueError('No skeleton-relative limb travel in this action scene')
  result.update(version=2,role=self.role,authoredSecondaryAction='cyclic patrol and full-body gait' if not self.native else 'original locomotion with curved patrol',limbTravelMetres=travel)
  return result
