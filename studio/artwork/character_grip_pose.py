"""Blender-side two-bone arm placement for equipped cinematic poses."""
import math
import bpy
from mathutils import Matrix,Vector,Quaternion

def turn_bone(rig,bone,old,target):
 if old.length<1e-7 or target.length<1e-7:return
 pivot=bone.head.copy();rotation=old.rotation_difference(target)
 bone.matrix=Matrix.Translation(pivot)@rotation.to_matrix().to_4x4()@Matrix.Translation(-pivot)@bone.matrix
 bpy.context.view_layer.update()

def place_arm(rig,hand,target,orientation,bend):
 lower=hand.parent;upper=lower.parent if lower else None
 if not upper:raise ValueError('Weapon grip needs an intact shoulder/elbow/hand chain')
 inverse=rig.matrix_world.inverted();point=inverse@target
 shoulder=upper.head.copy();elbow=lower.head.copy();wrist=hand.head.copy()
 a=(elbow-shoulder).length;b=(wrist-elbow).length;delta=point-shoulder
 if min(a,b,delta.length)<1e-6:raise ValueError('Degenerate weapon arm chain')
 distance=min(delta.length,(a+b)*.985);direction=delta.normalized()
 normal=rig.matrix_world.to_3x3().inverted()@bend
 normal-=direction*normal.dot(direction)
 if normal.length<1e-6:normal=direction.cross(Vector((0,0,1)))
 normal.normalize();along=(a*a+distance*distance-b*b)/(2*distance)
 desired_elbow=shoulder+direction*along+normal*math.sqrt(max(0,a*a-along*along))
 turn_bone(rig,upper,lower.head-upper.head,desired_elbow-shoulder)
 turn_bone(rig,lower,hand.head-lower.head,point-lower.head)
 current=rig.matrix_world@hand.matrix;location=current.translation.copy()
 hand.matrix=inverse@Matrix.LocRotScale(location,orientation,current.to_scale())
 bpy.context.view_layer.update()

def axes_matrix(forward,up):
 forward=forward.normalized();up=(up-forward*up.dot(forward)).normalized();right=forward.cross(up).normalized()
 return Matrix((right,forward,up)).transposed()

def fit_fingers(equipment,matrix):
 rig=equipment.rig
 if getattr(equipment,'finger_basis',None) is not None:
  for name,basis in equipment.finger_basis.items():rig.pose.bones[name].matrix_basis=basis.copy()
  return
 fingers=[]
 for hand in equipment.hands:
  fingers.extend(p for p in hand.children_recursive if any(k in p.name.lower() for k in ('finger','thumb','index','middle','mid_','ring','pinky')) and not any(k in p.name.lower() for k in ('twist','helper','attach')))
 inverse=matrix.inverted();world=rig.matrix_world
 for _ in range(2):
  for bone in fingers:
   child=next((p for p in bone.children if p in fingers),None)
   if child is None:continue
   tip=world@child.head;near,normal,_,distance=equipment.original_surface.find_nearest(inverse@tip)
   if near is None:continue
   goal=matrix@near+(matrix.to_3x3()@normal).normalized()*.015
   if (goal-tip).length<.025:continue
   old=child.head-bone.head;desired=world.inverted()@goal-bone.head
   if min(old.length,desired.length)<1e-7:continue
   rotation=old.rotation_difference(desired);angle=min(rotation.angle,.65)
   pivot=bone.head.copy();bone.matrix=Matrix.Translation(pivot)@Quaternion(rotation.axis,angle).to_matrix().to_4x4()@Matrix.Translation(-pivot)@bone.matrix;bpy.context.view_layer.update()
 equipment.finger_basis={p.name:p.matrix_basis.copy() for p in fingers}

def pose_equipment(equipment):
 rig=equipment.rig;right=equipment.right;left=equipment.left
 bones=rig.pose.bones
 head=next((p for p in bones if p.name.lower().endswith(('head','head1')) or p.name.lower()=='head_0'),None)
 pelvis=next((p for p in bones if 'pelvis' in p.name.lower() or p.name.lower() in ('hip','hips','root','spine_base')),None)
 if head is None or pelvis is None:raise ValueError('No anatomical frame for weapon staging')
 upper_r=right.parent.parent;upper_l=left.parent.parent if left else None
 world=rig.matrix_world
 up=(world.to_3x3()@(head.head-pelvis.head)).normalized()
 lateral=(world.to_3x3()@(upper_r.head-upper_l.head)).normalized() if upper_l else world.to_3x3()@Vector((1,0,0))
 forward=up.cross(lateral).normalized();height=(world@(head.head)-world@(pelvis.head)).length*2.25
 chest=world@((upper_r.head+upper_l.head)/2) if upper_l else world@upper_r.head
 forward=(forward+up*.055).normalized()
 weapon_rotation=axes_matrix(forward,up)@equipment.original_axes.inverted()
 scale=world.to_scale();matrix=weapon_rotation.to_4x4()
 for i in range(3):matrix.col[i].xyz*=scale[i]
 target_hand=chest+forward*(height*.16)+lateral*(height*.075)-up*(height*.13)
 # Solve the original right-hand socket, retaining the weapon's original mesh
 # scale and the authored relationship between its grip and hand bones.
 target_bind=matrix@equipment.original_bind
 target_right=target_bind@equipment.hand_to_bind.inverted()
 matrix.translation+=target_hand-target_right.translation
 target_bind=matrix@equipment.original_bind;target_right=target_bind@equipment.hand_to_bind.inverted()
 left_rotation=(world@left.matrix).to_quaternion() if left else None
 right_rotation=target_right.to_quaternion()
 place_arm(rig,right,target_right.translation,right_rotation,lateral-up*.7)
 equipment.pose_anchor=matrix
 if equipment.recipe.get('grip','two-hand')=='two-hand' and left:
  if equipment.support_bind is not None:
   support_matrix=matrix@equipment.support_bind;target=support_matrix.translation;left_rotation=support_matrix.to_quaternion()
  else:
   target=target_hand+forward*(height*.135)-lateral*(height*.03)+up*(height*.035)
   nearest=equipment.original_surface.find_nearest(matrix.inverted()@target)
   if nearest[0] is None:raise ValueError('No weapon fore-end surface for support hand')
   target=matrix@nearest[0]
   # Reuse the original palm orientation relative to the primary hand.
   left_rotation=right_rotation@equipment.palm_difference
  place_arm(rig,left,target,left_rotation,-lateral-up*.7)
 fit_fingers(equipment,matrix)
 return matrix
