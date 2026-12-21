"""Original game equipment, attached through matching authored bind skeletons.

An equipped scene must also pass sampled hand-to-mesh contact checks. An asset
name alone is not evidence that a character is actually holding the prop.
"""
import math
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from character_actions import side
from character_grip_pose import axes_matrix,pose_equipment

def hand(rig,which):
 candidates=[p for p in rig.pose.bones if side(p.name)==which and any(k in p.name.lower() for k in ('hand','wrist')) and not any(k in p.name.lower() for k in ('attach','effect','twist','helper','ik','weapon'))]
 return min(candidates,key=lambda p:('hand' not in p.name.lower(),p.name.startswith('--'),len(p.name))) if candidates else None

class EquipmentRig:
 def __init__(self,rig,objects,recipe):
  self.rig=rig;self.objects=objects;self.recipe=recipe;self.samples=[]
  helpers={p.custom_shape for o in objects if o.type=='ARMATURE' for p in o.pose.bones if p.custom_shape}
  for obj in helpers:obj.hide_render=True
  meshes=[o for o in objects if o.type=='MESH' and not o.hide_render and o not in helpers and o.visible_get()]
  if any('body_hd' in o.name.lower() for o in meshes):
   for obj in meshes:
    if 'body_legacy' in obj.name.lower():obj.hide_render=True
  self.meshes=[o for o in meshes if not o.hide_render]
  if not self.meshes:raise ValueError('Original weapon has no visible mesh')
  prop_rigs=[o for o in objects if o.type=='ARMATURE']
  matches=[]
  for prop in prop_rigs:
   for bone in prop.data.bones:
    target=next((p for p in rig.pose.bones if p.name.casefold()==bone.name.casefold()),None)
    if bone.name==recipe.get('weaponGripBone'):target=hand(rig,'right')
    if target is None and side(bone.name)=='right' and 'hand' in bone.name.lower():target=hand(rig,'right')
    right_hand=hand(rig,'right')
    if target is not None and ('weapon_bone' in bone.name.lower() or side(bone.name)=='right' and 'hand' in bone.name.lower() or bone.name in (recipe.get('weaponGripBone'),recipe.get('weaponBindBone'))):
     matches.append((-1 if bone.name==recipe.get('weaponBindBone') else 0 if 'weapon_bone' in bone.name.lower() else 1,prop,bone,target))
  if not matches:raise ValueError('No original matching weapon/hand bind bone for '+recipe['character']+'; hands='+str([p.name for p in rig.pose.bones if 'hand' in p.name.lower()])+'; prop rigs='+str([(p.name,[b.name for b in p.data.bones]) for p in prop_rigs]))
  _,prop,bone,target=min(matches,key=lambda r:r[0])
  self.bone=target.name;self.prop_bone=bone.name
  self.inverse_bind=(prop.matrix_world@bone.matrix_local).inverted()
  self.original_bind=self.inverse_bind.inverted()
  self.anchor=bpy.data.objects.new('Original equipped weapon bind',None);bpy.context.scene.collection.objects.link(self.anchor)
  for obj in objects:
   if obj.parent not in objects:
    original=obj.matrix_world.copy();obj.parent=self.anchor;obj.matrix_world=original
  self.anchor['ryuo_equipment']=recipe['weapon'];self.anchor['ryuo_bind_bone']=target.name
  self.right=hand(rig,'right');self.left=hand(rig,'left')
  if not self.right:raise ValueError('Equipped actor has no right hand')
  self.hands=[self.right]+([self.left] if recipe.get('grip','two-hand')=='two-hand' and self.left else [])
  if recipe.get('grip','two-hand')=='two-hand' and not self.left:raise ValueError('Two-handed weapon requires both hands')
  self.hand_to_bind=self.right.matrix.inverted()@target.matrix
  self.palm_difference=self.right.matrix.to_quaternion().inverted()@self.left.matrix.to_quaternion() if self.left else None
  support=next((p for p in prop.data.bones if 'l_hand_attach' in p.name.lower()),None)
  self.support_bind=prop.matrix_world@support.matrix_local if support else None
  vertices=[];polygons=[];graph=bpy.context.evaluated_depsgraph_get()
  for obj in self.meshes:
   evaluated=obj.evaluated_get(graph);mesh=evaluated.to_mesh();start=len(vertices)
   vertices.extend(evaluated.matrix_world@v.co for v in mesh.vertices)
   polygons.extend(tuple(start+i for i in p.vertices) for p in mesh.polygons);evaluated.to_mesh_clear()
  bounds=vertices;lo=[min(p[i] for p in bounds) for i in range(3)];hi=[max(p[i] for p in bounds) for i in range(3)]
  origin=self.original_bind.translation;axis=max(range(3),key=lambda i:hi[i]-lo[i]);direction=Vector((0,0,0));direction[axis]=1 if (lo[axis]+hi[axis])/2>=origin[axis] else -1
  up=Vector(recipe.get('weaponUp',(0,0,1) if axis!=2 else (0,1,0)))
  if recipe.get('weaponForward'):direction=Vector(recipe['weaponForward'])
  self.original_axes=axes_matrix(direction,up);self.pose_anchor=None
  self.original_surface=BVHTree.FromPolygons(vertices,polygons,all_triangles=False)
 def pose(self):
  if self.recipe.get('poseEquipment'):pose_equipment(self)
 def frame(self):
  self.anchor.matrix_world=self.pose_anchor if self.pose_anchor is not None else self.rig.matrix_world@self.rig.pose.bones[self.bone].matrix@self.inverse_bind
 def observe(self):
  graph=bpy.context.evaluated_depsgraph_get();vertices=[];polygons=[]
  for obj in self.meshes:
   evaluated=obj.evaluated_get(graph);mesh=evaluated.to_mesh();start=len(vertices)
   vertices.extend(evaluated.matrix_world@v.co for v in mesh.vertices)
   polygons.extend(tuple(start+i for i in p.vertices) for p in mesh.polygons)
   evaluated.to_mesh_clear()
  surface=BVHTree.FromPolygons(vertices,polygons,all_triangles=False)
  errors={}
  for bone in self.hands:
   # Include the original knuckle joints: a wrist is naturally behind the grip,
   # especially on Heavy's large hands. Report actual finger/palm proximity.
   joints=[bone,*[p for p in bone.children if not any(k in p.name.lower() for k in ('attach','effect','weapon','helper'))]]
   errors[bone.name]=min(surface.find_nearest(self.rig.matrix_world@p.head)[3] for p in joints)
  self.samples.append(dict(handSurfaceMetres=errors,weaponMatrix=[list(row) for row in self.anchor.matrix_world]))
 def evidence(self):
  maximum={name:round(max(row['handSurfaceMetres'][name] for row in self.samples),5) for name in self.samples[0]['handSurfaceMetres']}
  # Stage people are approximately twice life size. This is a wrist-to-surface
  # bound, not a claim about finger skin contact; sampled images remain required.
  tolerance=self.recipe.get('gripTolerance',.16)
  if max(maximum.values())>tolerance:raise ValueError('Weapon grip is separated from hand: '+self.recipe['character']+' '+str(maximum))
  first=self.samples[0]['weaponMatrix'];last=self.samples[-1]['weaponMatrix']
  closure=max(abs(a-b) for row,end in zip(first,last) for a,b in zip(row,end))
  if closure>1e-4:raise ValueError('Weapon does not close with the character loop')
  return dict(version=1,asset=self.recipe['weapon'],grip=self.recipe.get('grip','two-hand'),bindBone=self.bone,originalPropBone=self.prop_bone,poseSource='authored shoulder/elbow placement and surface-fitted fingers' if self.recipe.get('poseEquipment') else 'original game armed pose and matching bind skeleton',visibleMeshes=[o.name for o in self.meshes],maximumHandJointToSurfaceMetres=maximum,stageToleranceMetres=tolerance,loopMatrixError=closure,samples=len(self.samples),visualReviewRequired=True)
