"""Blender-only stage construction for locally rendered Valve character movies."""
import math, random
import bpy
from mathutils import Vector

PALETTES={
 'blackmesa':((1,.27,.035),(.06,.45,.65)), 'opfor':((.3,.8,.12),(1,.35,.06)),
 'security':((.1,.48,1),(1,.48,.1)), 'xen':((.25,.9,.4),(.52,.1,1)),
 'city17':((.04,.5,1),(1,.32,.03)), 'citadel':((1,.22,.035),(.08,.6,1)),
 'forest':((.32,.7,.28),(.15,.6,1)), 'coast':((1,.63,.25),(.12,.65,.9)),
 'dust':((1,.58,.2),(.08,.5,1)), 'tactical':((.18,.58,1),(1,.3,.05)),
 'jungle':((.3,.65,.14),(1,.45,.07)), 'courtyard':((.2,.5,1),(1,.57,.2)),
 'dust2':((1,.65,.22),(.08,.5,.95)), 'fortress':((1,.16,.06),(.08,.55,1)),
 'badlands':((1,.29,.075),(.1,.55,.8)), 'normandy':((.5,.65,.3),(1,.5,.12)),
 'village':((1,.65,.3),(.2,.6,.6)), 'portal':((.02,.42,1),(1,.22,.015)),
 'portal2':((.02,.48,1),(1,.27,.015)), 'deskjob':((.08,.75,.55),(1,.5,.08)),
 'mercy':((.15,.85,.65),(.35,.42,.9)), 'carnival':((1,.17,.12),(.23,.7,.7)),
 'ancients':((1,.22,.05),(.2,.75,.48)), 'ricochet':((.1,.5,1),(1,.25,.03)),
 'keep':((1,.23,.025),(.42,.12,1)),
}

def material(name,color,metallic=0,roughness=.5,emission=0):
 m=bpy.data.materials.new(name);m.use_nodes=True;p=m.node_tree.nodes.get('Principled BSDF')
 p.inputs['Base Color'].default_value=(*color,1);p.inputs['Metallic'].default_value=metallic;p.inputs['Roughness'].default_value=roughness
 if emission:p.inputs['Emission Color'].default_value=(*color,1);p.inputs['Emission Strength'].default_value=emission
 return m

def assign(obj,mat):obj.data.materials.append(mat);return obj
def box(name,loc,size,mat,bevel=.04):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=name;o.dimensions=size;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
 if bevel:mod=o.modifiers.new('Soft machined edges','BEVEL');mod.width=bevel;mod.segments=2;o.modifiers.new('Weighted corner normals','WEIGHTED_NORMAL')
 return assign(o,mat)
def cylinder(name,loc,radius,depth,mat,vertices=48):
 bpy.ops.mesh.primitive_cylinder_add(vertices=vertices,radius=radius,depth=depth,location=loc);o=bpy.context.object;o.name=name;return assign(o,mat)
def ring(name,loc,radius,thickness,mat,vertical=False):
 bpy.ops.mesh.primitive_torus_add(major_segments=64,minor_segments=8,location=loc,major_radius=radius,minor_radius=thickness);o=bpy.context.object;o.name=name
 if vertical:o.rotation_euler.x=math.pi/2
 for p in o.data.polygons:p.use_smooth=True
 return assign(o,mat)
def line(name,points,mat,radius=.015):
 curve=bpy.data.curves.new(name,'CURVE');curve.dimensions='3D';curve.bevel_depth=radius;curve.bevel_resolution=2;s=curve.splines.new('POLY');s.points.add(len(points)-1)
 for p,v in zip(s.points,points):p.co=(*v,1)
 obj=bpy.data.objects.new(name,curve);bpy.context.scene.collection.objects.link(obj);assign(obj,mat);return obj
def light(name,location,color,power,size,target):
 data=bpy.data.lights.new(name,'AREA');data.energy=power;data.color=color;data.shape='DISK';data.size=size;o=bpy.data.objects.new(name,data);bpy.context.scene.collection.objects.link(o);o.location=location;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();return o

def setup(recipe):
 scene=bpy.context.scene;scene.render.engine='CYCLES' if False else 'BLENDER_EEVEE_NEXT';scene.render.resolution_x=2240;scene.render.resolution_y=1080;scene.render.resolution_percentage=100
 scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB';scene.render.fps=30
 scene.render.film_transparent=False;scene.world=bpy.data.worlds.new('Quiet midnight environment');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.035,.05,.075,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.35
 scene.eevee.taa_render_samples=24;scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast';scene.view_settings.exposure=.35
 scene.use_nodes=True;nodes=scene.node_tree.nodes;nodes.clear();src=nodes.new('CompositorNodeRLayers');glow=nodes.new('CompositorNodeGlare');glow.glare_type='FOG_GLOW';glow.threshold=1.4;glow.quality='MEDIUM';out=nodes.new('CompositorNodeComposite');scene.node_tree.links.new(src.outputs['Image'],glow.inputs['Image']);scene.node_tree.links.new(glow.outputs['Image'],out.inputs['Image'])
 cam_data=bpy.data.cameras.new('Panel portrait camera');camera=bpy.data.objects.new('Panel portrait camera',cam_data);scene.collection.objects.link(camera);camera.location=(0,-12,5.1);target=Vector((0,0,1.7));camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler();cam_data.type='ORTHO';cam_data.ortho_scale=10.4;cam_data.lens=45;scene.camera=camera
 family=recipe['family'];primary,secondary=PALETTES[family];rand=random.Random(recipe['appId'])
 base=material('Graphite ceramic',(.055,.075,.095),.65,.3);stone=material('Weathered stone',(.23,.235,.22),0,.88);lightstone=material('Aperture porcelain',(.59,.64,.65),.18,.32);metal=material('Titanium edges',(.25,.32,.36),.8,.22)
 accent=material('Scene energy',primary,.2,.25,4);counter=material('Secondary energy',secondary,.2,.25,3);void=material('Portal depth',(.002,.005,.016),.3,.12);floor=material('Reflective basalt',(.035,.055,.075),.6,.23)
 box('Continuous floor',(0,1,-.19),(16,20,.3),floor)
 if not recipe.get('cast') or recipe['slug']=='aperture-desk-job':
  cylinder('Character dais',(2,0,-.025),1.15,.22,base);ring('Dais light',(2,0,.09),1.07,.012,accent)
 else:
  for x,mat in ((.7,accent),(3.3,counter)):line('Recessed floor guide',[(x,-1,-.025),(x,2.5,-.025)],mat,.008)
 for x in range(-7,8):line('Floor seams',[(x,-6,-.03),(x,7,-.03)],metal,.003)
 for y in range(-5,8):line('Floor seams',[(-8,y,-.03),(8,y,-.03)],metal,.003)
 portal_family=family in ('portal','portal2','deskjob')
 portals=[];floaters=[];tracers=[];runes=[]
 if portal_family:
  for x in range(-7,8):
   for z in range(5):
    tile=box('Test chamber tile',(x*.98,3.2,z*.98+.1),(.94,.25,.94),lightstone if (x+z)%4 else base,.025)
  for x,mat in ((.55,accent),(3.45,counter)):
   disk=cylinder('Portal interior',(x,1.7,1.85),.87,.025,void);disk.rotation_euler.x=math.pi/2;disk.scale=(.72,1.35,1)
   o=ring('Opening portal',(x,1.66,1.85),.9,.032,mat,True);o.scale=(.72,1.35,1);portals.append((o,disk,x))
   for n in range(16):
    a=n*math.tau/16;end=(x+math.cos(a)*.78,1.63,1.85+math.sin(a)*1.35);spark=line('Portal corona',[(x+math.cos(a)*.65,1.64,1.85+math.sin(a)*1.2),end],mat,.01);runes.append((spark,n))
  for x in (-4,-2,4):box('Chamber light',(x,3.03,3.8),(1.2,.04,.045),counter,.005)
 elif family in ('city17','citadel','forest'):
  for i in range(20):
   x=-7+i*.72;height=rand.uniform(2.6,7);tower=box('Combine architecture',(x,rand.uniform(3,7),height/2),(rand.uniform(.4,.8),1,height),base)
   line('Combine spine',[(x-.1,2.45,.2),(x-.1,2.45,height)],counter,.013)
   if family=='forest':
    trunk=cylinder('Forest trunk',(x,4,height/2),.06,height,stone,12)
  for i in range(5):box('Citadel bulkhead',(-4+i*2,3,1.8),(.15,.55,4.2),metal)
 elif family in ('blackmesa','opfor','security','xen'):
  for x in (-5,-2,.7,4.4):
   box('Laboratory machinery',(x,3,1.5),(1.5,1,3),base)
   for z in (.4,1,1.6,2.2):box('Reactor indicators',(x,2.46,z),(1.1,.03,.035),accent,.005)
  for x in (-3,0,3):cylinder('Coolant conduit',(x,3.3,2.7),.16,5.4,metal)
  ring('Resonance cascade',(2.1,2.6,1.9),1.45,.055,counter,True)
 elif family in ('ancients','keep','ricochet'):
  for x in (-5,-2,.6,4.5,7):
   box('Ancient pillar',(x,3.5,1.7),(.55,.8,3.8),stone)
   cap=box('Rune capital',(x,3.5,3.65),(.8,1,.22),metal)
   rune=ring('Power rune',(x,2.99,2.3),.21,.014,accent,True);runes.append((rune,x))
  for radius in (1.4,1.65,1.9):runes.append((ring('Teleport spiral',(2,0,.09),radius,.012,counter),radius))
  if family=='ancients':
   for i in range(12):
    x=rand.uniform(-5,5);o=box('Ancient crystal',(x,rand.uniform(2.5,5),.8),(.16,.2,rand.uniform(.8,1.9)),counter);o.rotation_euler=(.15,.3,.2)
  if family=='ricochet':
   for x in (-4,-1,4):cylinder('Floating arena pad',(x,2,rand.uniform(.3,1.8)),.58,.16,base);ring('Pad rim',(x,2,1.2),.55,.02,accent)
 elif family=='coast':
  sea=material('Coastal water',(.075,.32,.4),.7,.2);box('Ocean',(0,9,-.1),(30,15,.08),sea,.0)
  for i in range(18):
   x=rand.uniform(-7,7);o=box('Coastal rock',(x,rand.uniform(4,7),rand.uniform(.1,1)),(rand.uniform(.5,1.6),1.5,rand.uniform(.4,1.8)),stone,.18);o.rotation_euler.z=rand.random()
 else:
  masonry=material('Warm masonry',(.31,.22,.16) if family not in ('mercy','carnival','jungle') else (.09,.18,.14),0,.9)
  for x in range(-8,9):
   for z in range(8):box('Masonry',(x*.85+(z%2)*.42,3.6,z*.45),(.8,.45,.4),masonry,.018)
  for x in (-4,-1,3.8,6):
   box('Architectural opening',(x,3.31,1.65),(.8,.03,1.6),void,.02);box('Window lintel',(x,3.24,2.5),(1.1,.15,.13),stone)
  for x,y in ((-.7,2.1),(4.6,1.9),(-3,1.5)):
   crate=box('Cover crate',(x,y,.42),(.8,.8,.8),base);line('Crate braces',[(x-.4,y-.41,.05),(x+.4,y-.41,.8)],metal,.02)
  if family in ('mercy','carnival'):
   sign=box('Emergency sign',(.3,3.24,3.1),(1.5,.07,.4),accent)
  if family in ('badlands','fortress'):cylinder('Fuel silo',(4.7,3,1.5),.7,3,metal)
 for i in range(38):
  bpy.ops.mesh.primitive_uv_sphere_add(segments=8,ring_count=4,radius=.012);o=bpy.context.object;o.name='Drifting atmosphere';assign(o,counter if i%3 else accent);floaters.append((o,rand.uniform(-7,7),rand.uniform(-1,4),rand.uniform(.1,4),rand.random()*math.tau))
 if family not in ('portal','portal2','deskjob','coast'):
  for i in range(7):
   o=line('Slow motion projectile',[(0,0,0),(.2,0,0)],accent,.008);tracers.append((o,i/7,rand.uniform(.45,3.4),rand.uniform(.4,2.8)))
 light('Portrait softbox',(1,-4,5.5),(1,.88,.75),700,4,(2,0,1.8));light('Cool fill',(-3,-1,3.5),secondary,550,3,(2,0,1.4));light('Rim light',(4,2.5,4.2),primary,1100,2,(2,0,1.8));light('Floor wash',(-3,1,4),secondary,400,4,(-2,1,0))
 def update(seconds):
  phase=seconds/12*math.tau
  for n,(o,disk,x) in enumerate(portals):
   opening=.12+.88*(.5+.5*math.sin(phase+n*math.pi))**.65;o.scale=(.72*opening,1.35*opening,1);disk.scale=(.72*opening,1.35*opening,1)
  for o,x,y,z,offset in floaters:o.location=(x+.12*math.sin(phase+offset),y+.14*math.cos(phase+offset),z+.18*math.sin(phase+offset));o.scale=(1,1,1) if family not in ('mercy','carnival') else (.7,.7,5)
  for o,offset,y,z in tracers:
   u=(seconds/12+offset)%1;o.location=(-7+14*u,y,z);o.scale=(.2+math.sin(math.pi*u)*1.5,1,1)
  for o,offset in runes:
   o.rotation_euler.z=math.sin(phase+offset)*.08
 return update
