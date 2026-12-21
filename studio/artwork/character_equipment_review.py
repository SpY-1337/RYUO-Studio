"""Occlusion-aware weapon visibility checks on sampled actual staged poses."""
from pathlib import Path
import bpy,numpy as np

def visible_equipment(scene,equipment,frame,folder):
 if not equipment:return []
 if len(equipment)>2:raise ValueError('Add distinct mask colours before staging more equipped actors')
 folder.mkdir(exist_ok=True);layer=scene.view_layers[0];old_override=layer.material_override
 objects=[o for o in bpy.data.objects if hasattr(o.data,'materials')];colours={o:o.color[:] for o in objects}
 original_materials={o.data:list(o.data.materials) for o in objects}
 original_slots={o:[(slot.link,slot.material) for slot in o.material_slots] for o in objects}
 original_indices={}
 for data in original_materials:
  if hasattr(data,'polygons'):
   indices=np.empty(len(data.polygons),dtype=np.int32);data.polygons.foreach_get('material_index',indices);original_indices[data]=indices
 old_nodes=scene.use_nodes;old_view=scene.view_settings.view_transform;old_percent=scene.render.resolution_percentage;old_samples=scene.eevee.taa_render_samples
 backgrounds=[(node,node.inputs['Strength'].default_value) for node in scene.world.node_tree.nodes if node.type=='BACKGROUND'] if scene.world and scene.world.use_nodes else []
 material=bpy.data.materials.new('Review only original weapon visibility');material.use_nodes=True;nodes=material.node_tree.nodes;nodes.clear()
 info=nodes.new('ShaderNodeObjectInfo');emission=nodes.new('ShaderNodeEmission');output=nodes.new('ShaderNodeOutputMaterial')
 material.node_tree.links.new(info.outputs['Color'],emission.inputs['Color']);material.node_tree.links.new(emission.outputs[0],output.inputs['Surface'])
 rows=[[] for _ in equipment]
 try:
  for obj in objects:obj.color=(0,0,0,1)
  # Eevee ignores ViewLayer.material_override. Replace slots only for this
  # diagnostic render, then restore the exact shared material datablocks.
  for data in original_materials:data.materials.clear();data.materials.append(material)
  for obj in objects:
   for slot in obj.material_slots:slot.link='DATA';slot.material=material
  for index,prop in enumerate(equipment):
   for obj in prop.meshes:obj.color=(1,0,0,1) if index==0 else (0,1,0,1)
  layer.material_override=material;scene.use_nodes=False;scene.view_settings.view_transform='Standard';scene.render.resolution_percentage=50;scene.eevee.taa_render_samples=4
  for node,_ in backgrounds:node.inputs['Strength'].default_value=0
  for number in (0,90,180,270,359):
   frame(number);path=folder/f'visible-{number:03}.png';scene.render.filepath=str(path);bpy.ops.render.render(write_still=True)
   image=bpy.data.images.load(str(path),check_existing=False);pixels=np.empty(len(image.pixels),dtype=np.float32);image.pixels.foreach_get(pixels);pixels=pixels.reshape(image.size[1],image.size[0],4)
   for index in range(len(equipment)):
    mask=(pixels[:,:,index]>.7)&(pixels[:,:,1-index]<.25)&(pixels[:,:,2]<.25);ys,xs=np.where(mask);count=int(mask.sum())
    rows[index].append(dict(frame=number,visiblePixels=count,maskSize=[image.size[0],image.size[1]],bounds=[int(xs.min()),int(ys.min()),int(xs.max()),int(ys.max())] if count else None))
   bpy.data.images.remove(image)
 finally:
  layer.material_override=old_override;scene.use_nodes=old_nodes;scene.view_settings.view_transform=old_view;scene.render.resolution_percentage=old_percent;scene.eevee.taa_render_samples=old_samples
  for obj,colour in colours.items():obj.color=colour
  for data,materials in original_materials.items():
   data.materials.clear()
   for old in materials:
    data.materials.append(old if old is not None else material)
    if old is None:data.materials[len(data.materials)-1]=None
   if data in original_indices:
    data.polygons.foreach_set('material_index',original_indices[data])
    restored=np.empty(len(data.polygons),dtype=np.int32);data.polygons.foreach_get('material_index',restored)
    if not np.array_equal(restored,original_indices[data]):raise ValueError('Diagnostic render changed original material assignments')
  for obj,slots in original_slots.items():
   if len(obj.material_slots)!=len(slots):raise ValueError('Diagnostic render changed material slot count')
   for slot,(link,old) in zip(obj.material_slots,slots):slot.link=link;slot.material=old
   if [(slot.link,slot.material) for slot in obj.material_slots]!=slots:raise ValueError('Diagnostic render changed original skin overrides')
  for node,strength in backgrounds:node.inputs['Strength'].default_value=strength
  bpy.data.materials.remove(material)
 for prop,samples in zip(equipment,rows):
  if min(row['visiblePixels'] for row in samples)<30:raise ValueError('Weapon hidden behind character/out of frame: '+prop.recipe['character'])
 return rows
