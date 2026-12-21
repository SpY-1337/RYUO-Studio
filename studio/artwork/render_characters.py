"""Run inside Blender; imports actual installed game meshes into a local movie stage."""
import argparse,hashlib,json,math,os,sys,time
import re
from pathlib import Path
import bpy
from mathutils import Euler,Matrix,Quaternion,Vector

HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
from characters import load_recipes,validate_render
from character_build_state import require_original_textures,source_location,digest
from character_scene import setup
from character_rig_motion import RigMotion
from character_actions import cast,side as bone_side
from character_action_rig import ActionRig
from character_equipment import EquipmentRig
from character_equipment_review import visible_equipment

def original_source1_pose(buffer,armature,cm,model,preferred='idle'):
 """Decode a bounded selection of real non-delta portrait actions.

 Included animation MDLs are read through the tracked content manager, retaining
 source hashes. Unsupported encodings fall back to explicitly authored motion.
 """
 from SourceIO.library.models.mdl.v44.mdl_file import MdlV44
 from SourceIO.library.models.mdl.v49.mdl_file import MdlV49
 from SourceIO.library.models.mdl.load_animations import load_animations_from_mdl
 from SourceIO.library.models.mdl.structs.local_animation import AnimDescFlags
 from SourceIO.library.utils.tiny_path import TinyPath
 bpy.context.view_layer.update();rest_pose={p.name:p.matrix_basis.copy() for p in armature.pose.bones}
 heads=[p for p in armature.pose.bones if p.name.lower().endswith(('head','head1')) or p.name.lower()=='head_0']
 hips=[p for p in armature.pose.bones if 'pelvis' in p.name.lower() or p.name.lower() in ('root','spine_base')]
 rest_up=(heads[0].head-hips[0].head).normalized() if heads and hips else None
 def reset():
  armature.animation_data_clear()
  for p in armature.pose.bones:p.matrix_basis=rest_pose[p.name].copy()
  bpy.context.view_layer.update()
 def priority(d):
  name=d.name.lower().lstrip('@');name=name[2:] if name.startswith('a_') else name
  if preferred!='idle':return (0 if name==preferred.lower() else 1 if name.startswith(preferred.lower()) else 2 if 'walkn' in name else 3 if 'run' in name and 'neutral' not in name else 9,len(name))
  return (0 if name=='idle' else 1 if re.fullmatch(r'idle_?\d+',name) else 2 if name=='stand' else 3 if name.startswith('stand') else 4,len(name))
 queue=[(model,buffer)];seen=set()
 for path,buf in queue:
  if str(path) in seen or len(seen)>16:continue
  seen.add(str(path));buf.seek(4);version=buf.read_uint32();buf.seek(0)
  mdl=(MdlV49 if version>=49 else MdlV44).from_buffer(buf)
  for include in getattr(mdl,'include_models',[]):
   name=TinyPath(include);inc=cm.find_file(name)
   if inc is not None:queue.append((name,inc))
  movement=preferred!='idle'
  allowed=('walk','run','throw','attack') if movement else ('idle','look','scan','stand')
  blocked=('death','dying','prone','crouch','reference','ref_','sit','injur','jump','competitive','reload','layer','firstaid','intro','sexy','flinch','buggy','jeep','vehicle','train','chair','ragdoll','sleep','lean','aimmatrix')+(() if movement else ('walk','run','attack'))
  def exact(d):return d.name.lower().lstrip('@').removeprefix('a_')==preferred.lower().lstrip('@').removeprefix('a_')
  descs=[d for d in mdl.anim_descs if (1 if exact(d) else 10)<=d.frame_count<=600 and not d.flags&AnimDescFlags.DELTA and (exact(d) or any(k in d.name.lower() for k in allowed) and not any(k in d.name.lower() for k in blocked))]
  descs.sort(key=priority)
  for desc in descs[:4]:
   mdl.anim_descs=[desc]
   try:
    decoded=load_animations_from_mdl(mdl,buf,cm,path)
    if not decoded:continue
    animation=decoded[0];animation.frames={k:v for k,v in animation.frames.items() if k in armature.pose.bones}
    if not animation.frames:continue
    reset();armature.animation_data_create();armature.animation_data.action=bpy.data.actions.new('Original '+desc.name)
    for name,frames in animation.frames.items():
     pb=armature.pose.bones[name];rest=pb.bone.matrix_local.copy()
     if pb.parent:rest=pb.parent.bone.matrix_local.inverted()@rest
     inverse=rest.inverted();pb.rotation_mode='QUATERNION'
     for frame,data in enumerate(frames):
      x,y,z,w=data['rot'];local=Matrix.Translation(Vector(data['pos'])*.0254)@Quaternion((w,x,y,z)).to_matrix().to_4x4()
      pb.matrix_basis=inverse@local;pb.keyframe_insert('location',frame=frame);pb.keyframe_insert('rotation_quaternion',frame=frame)
    armature.animation_data.use_nla=False
    if rest_up is not None:
     animated_up=None
     for frame in (0,animation.frame_count//4,animation.frame_count//2,animation.frame_count*3//4,animation.frame_count-1):
      bpy.context.scene.frame_set(frame);bpy.context.view_layer.update()
      current_up=(heads[0].head-hips[0].head).normalized()
      if animated_up is None:animated_up=current_up.copy()
      # Explicit armed stances can use a different model-space up axis from
      # the MDL bind pose. Axis detection below handles that constant change.
      reference=animated_up if exact(desc) and any(k in preferred.lower() for k in ('primary','rifle','pistol','aim')) else rest_up
      if current_up.dot(reference)<.6:raise ValueError('Source action changes upright orientation')
    bpy.context.scene.frame_set(0);bpy.context.view_layer.update()
    return desc.name,animation.frame_count
   except Exception as error:reset();print('NATIVE_ACTION_UNSUPPORTED',path,desc.name,type(error).__name__,str(error),flush=True)
 reset()
 return None

def original_goldsrc_pose(buffer,armature,preferred):
 from SourceIO.library.models.mdl.v10.mdl_file import Mdl
 buffer.seek(0);mdl=Mdl.from_buffer(buffer)
 candidates=[(i,s) for i,s in enumerate(mdl.sequences) if s.group_index==0 and s.frame_count>1 and i in mdl.animations]
 if not candidates:return None
 def score(row):
  name=row[1].name.lower();return (0 if name==preferred else 1 if preferred in name else 2 if 'idle' in name else 3 if 'stand' in name else 10, row[0])
 index,sequence=min(candidates,key=score);blends=mdl.animations[index];animation=blends[len(blends)//2]
 armature.animation_data_clear();action=bpy.data.actions.new('Original '+sequence.name);armature.animation_data_create();armature.animation_data.action=action
 for frame in range(sequence.frame_count):
  for bone_id,bone in enumerate(mdl.bones):
   pb=armature.pose.bones.get(bone.name)
   if pb is None:continue
   channel=animation[bone_id];pos=list(bone.pos);rot=list(bone.rot)
   for axis,key in enumerate(('x','y','z')):
    p=getattr(channel,'pos_'+key);r=getattr(channel,'rot_'+key)
    if p is not None:pos[axis]+=float(p[frame])*bone.pos_scale[axis]
    if r is not None:rot[axis]+=float(r[frame])*bone.rot_scale[axis]
   local=Matrix.Translation(Vector(pos)*.0254)@Euler(rot).to_matrix().to_4x4();rest=pb.bone.matrix_local
   if pb.parent:rest=pb.parent.bone.matrix_local.inverted()@rest
   pb.matrix_basis=rest.inverted()@local;pb.rotation_mode='QUATERNION';pb.keyframe_insert('location',frame=frame);pb.keyframe_insert('rotation_quaternion',frame=frame)
 return sequence.name,sequence.frame_count

def original_equipped_goldsrc(buffer,armature,preferred):
 """Use an original locomotion base with the original weapon-specific arms.

 GoldSrc ref_aim sequences are upper-body overlays. Applying their unused leg
 channels as a full-body animation produces the splayed pose seen in review.
 """
 walk=original_goldsrc_pose(buffer,armature,'walk');base=armature.animation_data.action
 pose=original_goldsrc_pose(buffer,armature,preferred);bpy.context.scene.frame_set(max(0,(pose[1]-1)//2));bpy.context.view_layer.update()
 armed={p.name:dict(location=tuple(p.location),rotation_quaternion=tuple(p.rotation_quaternion)) for p in armature.pose.bones if any(k in p.name.lower() for k in ('clavicle','upperarm','forearm','hand','finger',' r arm',' l arm','weapon','bicep','shoulder','knuckle','wrist','elbow','spine','neck'))}
 armature.animation_data.action=base
 for curve in base.fcurves:
  match=re.fullmatch(r'pose\.bones\["(.+)"\]\.(location|rotation_quaternion)',curve.data_path)
  if match and match[1] in armed:
   for key in curve.keyframe_points:key.co.y=armed[match[1]][match[2]][curve.array_index]
 bpy.context.scene.frame_set(0);bpy.context.view_layer.update()
 return walk[0]+' + '+pose[0]+' armed upper body',walk[1]

def character_axes(armature,meshes):
 """Infer the authored up axis from head/spine, which differs across MDLs."""
 if armature:
  heads=[p for p in armature.pose.bones if p.name.lower().endswith(('head','head1')) or p.name.lower()=='head_0']
  roots=[p for p in armature.pose.bones if 'pelvis' in p.name.lower() or p.name.lower() in ('root','spine_base')]
  if heads and roots:
   direction=armature.matrix_world.to_3x3()@(heads[0].head-roots[0].head)
   axis=max(range(3),key=lambda i:abs(direction[i]));return axis,1 if direction[axis]>=0 else -1
 bounds=[o.matrix_world@Vector(p) for o in meshes for p in o.bound_box]
 extents=[max(v[i] for v in bounds)-min(v[i] for v in bounds) for i in range(3)]
 return max(range(3),key=extents.__getitem__),1

def relax_pose(armature,axis=2,sign=1):
 """Pose the real rig in a relaxed portrait stance, preserving skinning."""
 armature.animation_data_clear();bpy.context.view_layer.update()
 for side in ('l','r'):
  arms=[p for p in armature.pose.bones if any(w in p.name.lower() for w in ('upperarm','upper_arm','arm_upper','bicep')) and 'twist' not in p.name.lower() and bone_side(p.name)==('left' if side=='l' else 'right')]
  for upper in arms:
   children=[b for b in upper.children if any(w in b.name.lower() for w in ('forearm','lowerarm','arm_lower','elbow'))]
   if not children:continue
   child=children[0];old=child.head-upper.head
   if old.length<.0001:continue
   target=old.normalized()*.18;target[axis]=-sign;delta=old.rotation_difference(target)
   upper.matrix=Matrix.Translation(upper.head)@delta.to_matrix().to_4x4()@Matrix.Translation(-upper.head)@upper.matrix;bpy.context.view_layer.update()

def eye_materials(meshes,up_axis):
 """Use the original iris texture with a mesh projection, avoiding view-dependent
 Source eye shader helpers that assume the game camera's coordinate system."""
 for obj in meshes:
  uv=obj.data.uv_layers.active
  if uv is None:continue
  for slot,mat in enumerate(s.material for s in obj.material_slots):
   if not mat or 'eyeball' not in mat.name.lower() or not mat.use_nodes:continue
   nodes=mat.node_tree.nodes
   images=[n.image for n in nodes if n.type=='TEX_IMAGE' and n.image and n.image.size[0]>1 and 'ambient' not in n.image.name.lower() and 'normal' not in n.image.name.lower()]
   image=next((i for i in images if i.name.lower().split('.')[0].endswith(('eyeball_l','eyeball_r'))),None) or next((i for i in images if 'iris' in i.name.lower()),None)
   if image is None:continue
   polygons=[p for p in obj.data.polygons if p.material_index==slot];indices={v for p in polygons for v in p.vertices};horizontal=0 if up_axis==1 else 1
   low=[min(obj.data.vertices[i].co[a] for i in indices) for a in (horizontal,up_axis)];high=[max(obj.data.vertices[i].co[a] for i in indices) for a in (horizontal,up_axis)]
   for polygon in polygons:
    for li in polygon.loop_indices:
     co=obj.data.vertices[obj.data.loops[li].vertex_index].co;uv.data[li].uv=tuple(.1+.8*(co[a]-low[j])/max(.00001,high[j]-low[j]) for j,a in enumerate((horizontal,up_axis)))
   image.colorspace_settings.name='sRGB';nodes.clear();out=nodes.new('ShaderNodeOutputMaterial');shader=nodes.new('ShaderNodeBsdfPrincipled');tex=nodes.new('ShaderNodeTexImage');tex.image=image;shader.inputs['Roughness'].default_value=.5;mat.node_tree.links.new(tex.outputs['Color'],shader.inputs['Base Color']);mat.node_tree.links.new(shader.outputs['BSDF'],out.inputs['Surface'])

def portable_materials(meshes):
 """Convert game-only multipass effects to a single diffuse/normal surface."""
 for mat in {s.material for o in meshes for s in o.material_slots if s.material}:
  if not mat.use_nodes or 'eye' in mat.name.lower():continue
  if 'glass' in mat.name.lower():
   nodes=mat.node_tree.nodes;nodes.clear();out=nodes.new('ShaderNodeOutputMaterial');glass=nodes.new('ShaderNodeBsdfTransparent');mat.node_tree.links.new(glass.outputs['BSDF'],out.inputs['Surface']);mat.surface_render_method='DITHERED';continue
  images=[n.image for n in mat.node_tree.nodes if n.type=='TEX_IMAGE' and n.image and n.image.size[0]>1]
  diffuse=next((i for i in images if not any(t in i.name.lower() for t in ('normal','exponent','phong','lightwarp','mask','specular'))),None)
  if diffuse is None:continue
  diffuse.colorspace_settings.name='sRGB'
  normal=next((i for i in images if 'normal' in i.name.lower()),None)
  nodes=mat.node_tree.nodes;nodes.clear();out=nodes.new('ShaderNodeOutputMaterial');shader=nodes.new('ShaderNodeBsdfPrincipled');tex=nodes.new('ShaderNodeTexImage');tex.image=diffuse;shader.inputs['Roughness'].default_value=.72;mat.node_tree.links.new(tex.outputs['Color'],shader.inputs['Base Color']);mat.node_tree.links.new(shader.outputs['BSDF'],out.inputs['Surface'])
  if 'sphere_light' in mat.name.lower():shader.inputs['Emission Strength'].default_value=.8;mat.node_tree.links.new(tex.outputs['Color'],shader.inputs['Emission Color'])
  if normal:
   normal.colorspace_settings.name='Non-Color'
   texture=nodes.new('ShaderNodeTexImage');texture.image=normal;node=nodes.new('ShaderNodeNormalMap');node.inputs['Strength'].default_value=.5;mat.node_tree.links.new(texture.outputs['Color'],node.inputs['Color']);mat.node_tree.links.new(node.outputs['Normal'],shader.inputs['Normal'])

def mechanical_pose(armature,slug):
 if slug not in ('portal-2','aperture-desk-job'):return
 forward,up=(Vector((1,0,0)),Vector((0,1,0))) if slug=='portal-2' else (Vector((0,-1,0)),Vector((0,0,1)))
 right=forward.cross(up)
 for name,angle in (('eyelid_upper_main',70),('eyelid_lower_main',-60)):
  bone=armature.pose.bones.get(name)
  if bone:bone.matrix=Matrix.Translation(bone.head)@Quaternion(right,math.radians(angle)).to_matrix().to_4x4()@Matrix.Translation(-bone.head)@bone.matrix;bpy.context.view_layer.update()
 for bone in armature.pose.bones:
  if bone.name.startswith('inner0'):
   bone.matrix=Matrix.Translation(bone.head)@Quaternion(forward,math.radians(24)).to_matrix().to_4x4()@Matrix.Translation(-bone.head)@bone.matrix
 bpy.context.view_layer.update()

def imported_character(recipe,common,tools,cache):
 before=set(bpy.data.objects);sources=[];native=None;equipment=None;prop_objects=[]
 if recipe['engine']=='source2':
  bpy.ops.import_scene.gltf(filepath=str(cache/'model.glb'));armatures=[o for o in bpy.data.objects if o not in before and o.type=='ARMATURE']
  armature=armatures[0] if armatures else None
  for extra in sorted(cache.glob('extra-*.glb')):bpy.ops.import_scene.gltf(filepath=str(extra))
  sources=json.loads((cache/'sources.json').read_text())
  for gltf in [cache/'model.glb',*sorted(cache.glob('extra-*.glb'))]:sources.append(dict(path=str(gltf.resolve()),container=str(gltf.resolve()),bytes=gltf.stat().st_size,sha256=digest(gltf)))
  actions=[a for a in bpy.data.actions if a.frame_range[1]-a.frame_range[0]>2]
  if armature and actions:
   action=min(actions,key=lambda a:(recipe['sequence'] not in a.name.lower(),'idle' not in a.name.lower(),len(a.name)));armature.animation_data_create();armature.animation_data.action=action
   if action.slots:armature.animation_data.action_slot=action.slots[0]
   native=(action.name,max(2,int(action.frame_range[1]-action.frame_range[0])+1))
  for rig in [o for o in bpy.data.objects if o not in before and o.type=='ARMATURE']:
   if rig.animation_data:rig.animation_data.use_nla=False
  if armature:
   for obj in [o for o in bpy.data.objects if o not in before and o.type=='MESH']:
    if obj.vertex_groups:
     for modifier in obj.modifiers:
      if modifier.type=='ARMATURE' and modifier.object!=armature and any(g.name in armature.data.bones for g in obj.vertex_groups):modifier.object=armature
  if recipe.get('weapon'):
   before_prop=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=str(cache/'weapon.glb'))
   prop_objects=[o for o in bpy.data.objects if o not in before_prop]
   sources.append(dict(path=str((cache/'weapon.glb').resolve()),container=str((cache/'weapon.glb').resolve()),bytes=(cache/'weapon.glb').stat().st_size,sha256=digest(cache/'weapon.glb')))
 else:
  sys.path.insert(0,str(tools/'sourceio'))
  from SourceIO.blender_bindings.bindings import register
  if not getattr(bpy,'_ryuo_sourceio_registered',False):register();bpy._ryuo_sourceio_registered=True
  # SourceIO's image loader uses ordinary Win32 paths. Keep its expanded VTF
  # paths below MAX_PATH even when the isolated scene workspace is deep.
  texture_cache=tools.parents[2]/'ryuo-textures'/hashlib.sha256(str(cache.resolve()).encode()).hexdigest()[:16];texture_cache.mkdir(parents=True,exist_ok=True)
  bpy.context.scene.sourceio_props.TextureCachePath=str(texture_cache)
  from SourceIO.library.shared.content_manager import ContentManager
  from SourceIO.library.utils.tiny_path import TinyPath
  from SourceIO.library.utils import FileBuffer
  from SourceIO.blender_bindings.models import import_model
  from SourceIO.blender_bindings.models.common import put_into_collections
  from SourceIO.blender_bindings.operators.import_settings_base import ModelOptions
  cm=ContentManager();cm.clean();game=common/recipe['game'];cm.scan_for_content(TinyPath(str(game)))
  original_find=cm.find_file;seen=set()
  def tracked(path,*a,**kw):
   buf=original_find(path,*a,**kw);fallback_source=None
   # DMC deliberately shares the texture-free HL player template; Steam mounts
   # Half-Life's shared textures at runtime, whereas SourceIO mounts only dmc.
   fallback=common/'Half-Life/valve'/str(path)
   if buf is None and recipe['engine']=='goldsrc' and not path.is_absolute() and fallback.is_file():buf=FileBuffer(TinyPath(str(fallback)));fallback_source=fallback
   if buf is not None and str(path) not in seen:
    seen.add(str(path));offset=buf.tell();buf.seek(0);data=buf.read();buf.seek(offset);location,container=source_location(cm,path,fallback_source);sources.append(dict(path=location,container=container,resource=str(path),bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
   return buf
  cm.find_file=tracked
  model=TinyPath(recipe['model']);buf=tracked(model)
  if buf is None:raise FileNotFoundError(str(game/model))
  options=ModelOptions.default();options.scale=.0254;options.import_animations=False;options.bodygroup_vis_switches=False;options.create_flex_drivers=False
  container=import_model(model,buf,cm,options);put_into_collections(container,recipe['character'],bodygroup_grouping=True);armature=container.armature
  if 'skin' in recipe:
   from SourceIO.blender_bindings.shared.skins import set_model_skin
   set_model_skin(container,recipe['skin'])
  for group,objects in container.bodygroups.items():
   choices=[o for o in objects if o is not None]
   for o in choices[1:]:o.hide_render=True;o.hide_set(True)
  if recipe['engine']=='goldsrc' and armature and not recipe.get('forceAuthored'):native=(original_equipped_goldsrc if recipe.get('weapon') and 'ref_aim' in recipe['sequence'] else original_goldsrc_pose)(buf,armature,recipe['sequence'])
  if recipe['engine']=='source1' and armature and recipe['slug']!='portal-2' and not recipe.get('forceAuthored'):
   try:native=original_source1_pose(buf,armature,cm,model,recipe['sequence'])
   except Exception as error:print('NATIVE_IMPORT_UNSUPPORTED',recipe['slug'],type(error).__name__,flush=True)
  if recipe.get('weapon') and armature:
   prop_path=TinyPath(recipe['weapon']);prop_buf=tracked(prop_path)
   if prop_buf is None:raise FileNotFoundError('Original weapon '+str(prop_path))
   before_prop=set(bpy.data.objects);prop=import_model(prop_path,prop_buf,cm,options);put_into_collections(prop,recipe['character']+' equipment',bodygroup_grouping=True)
   objects=[o for o in bpy.data.objects if o not in before_prop]
   bone=next((p for name in ('ValveBiped.weapon_bone','ValveBiped.weapon_bone_RHand','ValveBiped.Bip01_R_Hand') if (p:=armature.pose.bones.get(name))),None)
   prop_objects=objects
  cm.find_file=original_find
  # Source models use several authoring axes; pose after axis detection below.
 if recipe.get('weapon'):
  bpy.context.view_layer.update();equipment=EquipmentRig(armature,prop_objects,recipe)
 imported=[o for o in bpy.data.objects if o not in before]
 helpers={p.custom_shape for o in imported if o.type=='ARMATURE' for p in o.pose.bones if p.custom_shape}
 meshes=[o for o in imported if o.type=='MESH' and not o.hide_render and o not in helpers and o.visible_get()]
 if not meshes:raise ValueError('No original model mesh imported')
 # Hide first-person/physics variants emitted by Source 2 exporters.
 for obj in meshes:
  if any(word in obj.name.lower() for word in ('firstperson','first_person','physics','lod1','lod2','lod3')):obj.hide_render=True
 meshes=[o for o in meshes if not o.hide_render]
 body_meshes=[o for o in meshes if o not in prop_objects]
 bpy.context.scene.frame_set(0);bpy.context.view_layer.update()
 up_axis,up_sign=character_axes(armature,meshes)
 require_original_textures([n.image.name for o in meshes for slot in o.material_slots if slot.material and slot.material.use_nodes for n in slot.material.node_tree.nodes if n.type=='TEX_IMAGE' and n.image])
 if recipe['engine']=='source1':portable_materials(meshes)
 eye_materials(meshes,up_axis)
 if armature and not native and not equipment:relax_pose(armature,up_axis,up_sign)
 if armature:mechanical_pose(armature,recipe['slug'])
 bpy.context.scene.frame_set(0);bpy.context.view_layer.update()
 rotation=Euler((math.pi/2*up_sign,0,0)) if up_axis==1 else Euler((0,-math.pi/2*up_sign,0)) if up_axis==0 else Euler((math.pi if up_sign<0 else 0,0,-math.pi/2 if recipe['engine']=='goldsrc' else 0))
 if 'orientation' in recipe:rotation=Euler(tuple(math.radians(x) for x in recipe['orientation']))
 elif native and recipe['engine']=='source1':rotation.z-=math.pi/2
 bounds=[rotation.to_matrix()@(o.matrix_world@Vector(p)) for o in body_meshes for p in o.bound_box];lo=Vector(tuple(min(v[i] for v in bounds) for i in range(3)));hi=Vector(tuple(max(v[i] for v in bounds) for i in range(3)));height=hi.z-lo.z
 if height<=0:raise ValueError('Empty character bounds')
 root=bpy.data.objects.new('Original character stage transform',None);bpy.context.scene.collection.objects.link(root)
 for obj in imported:
  if obj.parent not in imported:obj.parent=root
 target_height=recipe.get('height',2.35 if recipe['slug'] in ('portal-2','aperture-desk-job') else 3.3)
 root.scale=(target_height/height,)*3;root.rotation_euler=rotation
 center=(lo+hi)/2;offset=Vector((-center.x,-center.y,-lo.z))*root.scale.x;root.location=offset+Vector(recipe.get('stage',(2,0,.1)))
 root.rotation_euler.z+=recipe.get('heading',0)
 if recipe['slug'] in ('portal-2','aperture-desk-job'):root.location.z+=.6
 # Blender loads packed and file-backed image pixels lazily. Force decoding before
 # judging texture availability; SourceIO initially creates a 1x1 packed image.
 used_images={n.image for obj in meshes for slot in obj.material_slots if slot.material and slot.material.use_nodes for n in slot.material.node_tree.nodes if n.type=='TEX_IMAGE' and n.image}
 for image in used_images:
  if image.type=='IMAGE':_ = len(image.pixels)
 mats={s.material for o in meshes for s in o.material_slots if s.material};textured=[m for m in mats if m.use_nodes and any(n.type=='TEX_IMAGE' and n.image and n.image.size[0]>1 and n.image.has_data for n in m.node_tree.nodes)]
 # Pack imported textures so the local cache remains reproducible after game updates.
 for image in used_images:
  if image.has_data and image.source=='FILE':
   try:image.pack()
   except RuntimeError:pass
 texture_records=[]
 for image in used_images:
  full_path=image.get('full_path')
  if full_path:
   required=str(full_path).replace('\\','/').removesuffix('.vtf')+'.vtf'
   original=next((s for s in sources if s['path'].replace('\\','/').casefold().endswith(required.casefold())),None)
   if recipe['engine']=='source1' and original is None:
    tracked(TinyPath(required if required.casefold().startswith('materials/') else 'materials/'+required))
    original=next((s for s in sources if s['path'].replace('\\','/').casefold().endswith(required.casefold())),None)
   if recipe['engine']=='source1' and original is None:raise ValueError('No original VTF provenance for '+required)
   texture_records.append(dict(name=image.name,original=original['path'] if original else None,originalSha256=original['sha256'] if original else None,pngSha256=digest(Path(image.filepath)) if Path(image.filepath).is_file() else None))
 report=dict(appId=recipe['appId'],slug=recipe['slug'],engine=recipe['engine'],character=recipe['character'],triangles=sum(sum(len(p.vertices)-2 for p in o.data.polygons) for o in meshes),texturedMaterials=len(textured),materialCount=len(mats),motion='native' if native else 'authored',animation=native[0] if native else 'Authored portrait rig and stage motion',width=2240,height=1080,fps=30,durationSeconds=12,sources=sources,textures=texture_records,meshes=[o.name for o in meshes],imageNames=[i.name for i in used_images if i.has_data])
 (cache/'import-report.json').write_text(json.dumps(report,indent=2)+'\n')
 report['upAxis']=up_axis
 report['bodyMeshes']=[o.name for o in body_meshes]
 report['requiredWeapon']=recipe.get('weapon')
 if equipment:
  debug=dict(bindBone=equipment.bone,originalPropBone=equipment.prop_bone,propBones=[p.name for o in equipment.objects if o.type=='ARMATURE' for p in o.data.bones],originalAxes=[list(row) for row in equipment.original_axes],originalBind=[list(row) for row in equipment.original_bind],handToBind=[list(row) for row in equipment.hand_to_bind],meshBounds=[tuple(o.matrix_world@Vector(p)) for o in equipment.meshes for p in o.bound_box])
  (cache/'equipment-import.json').write_text(json.dumps(debug,indent=2)+'\n')
 (cache/'materials-debug.json').write_text(json.dumps([dict(name=m.name,nodes=[dict(type=n.type,image=n.image.name if n.type=='TEX_IMAGE' and n.image else None) for n in m.node_tree.nodes]) for m in mats if m.use_nodes],indent=2))
 validate_render(report)
 return root,armature,native,report,equipment

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--common',type=Path,required=True);parser.add_argument('--tools',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--workspace',type=Path,required=True);parser.add_argument('--slug',required=True);parser.add_argument('--movie',action='store_true');parser.add_argument('--samples',type=int,default=24);args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
 recipe=next(r for r in load_recipes(HERE/'characters.json') if r['slug']==args.slug);out=args.output/args.slug;out.mkdir(parents=True,exist_ok=True);cache=args.workspace.resolve()
 if not cache.is_relative_to((out/'cache').resolve()):raise ValueError('Build workspace must stay inside this candidate cache')
 cache.mkdir(parents=True,exist_ok=True)
 bpy.ops.wm.read_factory_settings(use_empty=True);actors=[]
 for i,actor in enumerate(cast(recipe) if recipe.get('cast') else [recipe]):
  actor_cache=cache/('actor-'+str(i)) if recipe.get('cast') else cache;actor_cache.mkdir(exist_ok=True)
  root,armature,native,actor_report,equipment=imported_character(actor,args.common,args.tools,actor_cache)
  if recipe['slug'] in ('counter-strike','condition-zero') and not equipment:
   original_action=armature.animation_data.action;relax_pose(armature,actor_report['upAxis']);armature.animation_data_create();armature.animation_data.action=original_action
  controller=ActionRig(root,armature,native,recipe['slug'],actor_report['upAxis'],i,actor.get('role','hero'),actor_report['bodyMeshes']) if recipe.get('cast') and recipe['slug']!='aperture-desk-job' else RigMotion(root,armature,native,recipe['slug'],actor_report['upAxis'])
  controller.equipment=equipment
  if not controller.native:actor_report.update(motion='authored',animation='Authored full-body action')
  actors.append((actor,actor_report,controller))
 update=setup(recipe);scene=bpy.context.scene;scene.eevee.taa_render_samples=args.samples
 def frame(number):
  t=number/30
  for _,_,controller in actors:controller.frame(scene,t)
  update(t);bpy.context.view_layer.update()
  for _,_,controller in actors:
   if isinstance(controller,ActionRig):controller.ground()
  bpy.context.view_layer.update()
  for _,_,controller in actors:
   if controller.equipment:
    controller.equipment.pose();controller.equipment.frame()
  bpy.context.view_layer.update()
 for n in range(0,361,5):
  frame(n)
  for _,_,controller in actors:
   controller.observe()
   if controller.equipment:controller.equipment.observe()
 report=dict(actors[0][1]);evidence=[]
 for actor,actor_report,controller in actors:
  (cache/('motion-debug-'+str(len(evidence))+'.json')).write_text(json.dumps(dict(actor=actor['character'],bones=[p.name for p in controller.rig.pose.bones],maximaDegrees={name:math.degrees(v) for name,v in controller.maxima.items()},limbs=getattr(controller,'extremities',[])),indent=2))
  proof=controller.evidence()
  try:equipment_proof=controller.equipment.evidence() if controller.equipment else None
  except ValueError:
   frame(75);scene.render.filepath=str(out/'rejected-grip-preview.png');bpy.ops.render.render(write_still=True)
   (out/'rejected-grip.json').write_text(json.dumps(controller.equipment.samples,indent=2)+'\n')
   raise
  evidence.append(dict(name=actor['character'],model=actor['model'],role=actor.get('role','hero'),motion=actor_report['motion'],animation=actor_report['animation'],evidence=proof,equipment=equipment_proof))
 report['motionEvidence']=evidence[0]['evidence'];report['castEvidence']=evidence
 report['character']=' / '.join(actor['character'] for actor,_,_ in actors)
 report['triangles']=sum(r['triangles'] for _,r,_ in actors);report['texturedMaterials']=sum(r['texturedMaterials'] for _,r,_ in actors)
 report['sources']=[s for _,r,_ in actors for s in r['sources']];report['textures']=[s for _,r,_ in actors for s in r['textures']]
 report['imageNames']=[s for _,r,_ in actors for s in r['imageNames']]
 report['animation']='; '.join(e['name']+': '+str(e['evidence']['nativeAction'] or 'authored full-body action') for e in evidence)
 props=[c.equipment for _,_,c in actors if c.equipment]
 visibility=iter(visible_equipment(scene,props,frame,cache/'weapon-visibility'))
 for entry in evidence:
  if entry['equipment']:entry['equipment']['visibilitySamples']=next(visibility)
 frame(75);scene.render.filepath=str(out/'preview.png');bpy.ops.render.render(write_still=True)
 (out/'provenance.json').write_text(json.dumps(report,indent=2)+'\n');bpy.ops.wm.save_as_mainfile(filepath=str(cache/'scene.blend'))
 if args.movie:
  frames=cache/'frames';frames.mkdir(exist_ok=True)
  for n in range(360):
   path=frames/(f'{n:04d}.png')
   frame(n);scene.render.filepath=str(path);bpy.ops.render.render(write_still=True)
   if n%30==0:print('FRAME',args.slug,n,'/360',flush=True)
 print('CHARACTER_OK',args.slug,report['triangles'],report['texturedMaterials'],report['motion'],flush=True)
if __name__=='__main__':main()
