"""Original XPeX articulated avatar, Blender 4.x. Only local scene generation."""
import bpy, math, json, sys
from pathlib import Path
from mathutils import Vector
from math import sin, pi
p=Path(sys.argv[sys.argv.index('--')+1]); cfg=json.loads(p.read_text()); out=p.parent
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.engine='BLENDER_EEVEE_NEXT'
s.eevee.taa_render_samples=8
s.render.resolution_x,s.render.resolution_y=cfg['width'],cfg['height']
s.render.resolution_percentage=100;s.render.fps=cfg['fps'];s.frame_start=1;s.frame_end=cfg['seconds']*cfg['fps']
s.render.image_settings.file_format='PNG'
s.world=bpy.data.worlds.new('Midnight');s.world.use_nodes=True
s.world.node_tree.nodes['Background'].inputs[0].default_value=(.055,.07,.10,1)
s.world.node_tree.nodes['Background'].inputs[1].default_value=.35
def mat(name,c,metal=0,rough=.42,emission=0):
    m=bpy.data.materials.new(name);m.diffuse_color=(*c,1);m.use_nodes=True
    b=m.node_tree.nodes.get('Principled BSDF');b.inputs['Base Color'].default_value=(*c,1);b.inputs['Metallic'].default_value=metal;b.inputs['Roughness'].default_value=rough
    if emission:b.inputs['Emission Color'].default_value=(*c,1);b.inputs['Emission Strength'].default_value=emission
    return m
def color(v):return tuple(int(v[i:i+2],16)/255 for i in (1,3,5))
shell=mat('Porcelain',(.65,.73,.78),.25,.32)
joint=mat('Graphite',(.026,.04,.065),.5,.35)
accent=mat('Accent',color(cfg['accent']),.35,.28)
glow=mat('Status light',color(cfg['accent']),0,.3,1.2)
eye=mat('Eye light',(.3,.85,1),0,.25,1.5)
black=mat('Face screen',(.008,.016,.028),.25,.25)
floor=mat('Stage',(.035,.052,.075),.2,.48)
def parent(o,par):
    if par:o.parent=par
    return o
def empty(name,xyz,par=None):
    o=bpy.data.objects.new(name,None);s.collection.objects.link(o);parent(o,par);o.location=xyz;return o
def ball(name,xyz,scale,m,par=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=16);o=bpy.context.object;o.name=name;parent(o,par);o.location=xyz;o.scale=scale;o.data.materials.append(m)
    for f in o.data.polygons:f.use_smooth=True
    return o
def box(name,xyz,size,m,par=None,bevel=.09):
    bpy.ops.mesh.primitive_cube_add(size=1);o=bpy.context.object;o.name=name;parent(o,par);o.location=xyz;o.dimensions=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.data.materials.append(m);b=o.modifiers.new('Rounded shell','BEVEL');b.width=bevel;b.segments=4;o.modifiers.new('Normals','WEIGHTED_NORMAL');return o
root=empty('Avatar root',(0,0,0))
body=empty('Torso rig',(0,0,1.3),root)
ball('Torso armor',(0,0,.28),(.57,.32,.63),shell,body)
ball('Chest shielding',(0,-.29,.28),(.39,.05,.31),accent,body)
ball('Chest emblem',(0,-.345,.29),(.1,.026,.1),glow,body)
ball('Waist',(0,0,-.25),(.32,.26,.20),joint,body)
head=empty('Head pivot',(0,0,.94),body)
ball('Neck',(0,0,-.02),(.17,.17,.20),joint,head)
ball('Head',(0,0,.36),(.52,.40,.49),shell,head)
ball('Visor',(0,-.29,.39),(.43,.16,.30),black,head)
for x in (-.5,.5):ball('Ear',(x,0,.37),(.12,.22,.18),accent,head)
eyes=[ball('Eye',(x,-.435,.47),(.105,.035,.085),eye,head) for x in (-.17,.17)]
mouth=ball('Speaking mouth',(0,-.447,.27),(.13,.035,.018),glow,head)
arms=[]
for side in (-1,1):
    upper=empty('Shoulder '+str(side),(side*.55,0,.51),body)
    ball('Shoulder joint',(0,0,0),(.18,.18,.18),joint,upper)
    ball('Upper arm',(0,0,-.25),(.15,.17,.27),shell,upper)
    elbow=empty('Elbow '+str(side),(0,0,-.50),upper)
    ball('Elbow joint',(0,0,0),(.13,.13,.13),joint,elbow)
    ball('Forearm',(0,0,-.23),(.14,.15,.25),accent,elbow)
    ball('Hand',(0,0,-.48),(.15,.11,.17),shell,elbow)
    arms.append((side,upper,elbow))
for side in (-1,1):
    hip=empty('Hip',(side*.22,0,1.10),root)
    ball('Thigh',(0,0,-.25),(.18,.19,.30),shell,hip)
    knee=empty('Knee',(0,0,-.50),hip)
    ball('Knee joint',(0,0,0),(.13,.15,.13),joint,knee)
    ball('Shin',(0,0,-.22),(.16,.17,.25),shell,knee)
    box('Foot',(0,-.09,-.45),(.32,.46,.17),accent,knee)
box('Podium',(0,0,-.12),(2.6,2,.20),floor,None,.12)
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.23));bpy.context.object.data.materials.append(floor)
def aim(o,t):o.rotation_euler=(Vector(t)-o.location).to_track_quat('-Z','Y').to_euler()
for name,pos,power,col,size in [('Key',(3,-4,5),550,(1,.87,.72),4),('Fill',(-3,-2,3),350,(.55,.75,1),3),('Rim',(0,3,4),850,(.2,.65,1),3)]:
    l=bpy.data.lights.new(name,'AREA');l.energy=power;l.color=col;l.shape='DISK';l.size=size;o=bpy.data.objects.new(name,l);s.collection.objects.link(o);o.location=pos;aim(o,(0,0,1.7))
cam=bpy.data.objects.new('Camera',bpy.data.cameras.new('Camera'));s.collection.objects.link(cam);s.camera=cam
cam.location=(3.0,-7.4,3.1) if cfg['framing']=='full' else (1.2,-5.1,2.5)
aim(cam,(0,0,1.48 if cfg['framing']=='full' else 2.04));cam.data.type='ORTHO';cam.data.ortho_scale=3.5 if cfg['framing']=='full' else 2.3
for f in range(1,s.frame_end+1):
    t=(f-1)/s.render.fps; a=cfg['envelope'][f-1]
    body.rotation_euler=(.025*sin(2*t),.045*sin(2.7*t),.07*sin(1.5*t))
    head.rotation_euler=(.045*sin(3*t),.07*sin(1.8*t),-.10*sin(2.5*t))
    root.location.z=.025*sin(3*t)
    mouth.scale.z=.016+.08*a
    blink=1-.90*max(0,1-abs((t%2.7)-1.2)/.10)
    for e in eyes:e.scale.z=.085*blink
    for side,u,el in arms:
        u.rotation_euler=(.2*sin(3*t+side),side*(.15+.2*a),side*.08*sin(4*t))
        el.rotation_euler=(-.25-.35*a-.20*sin(2.8*t+side),0,0)
        u.keyframe_insert('rotation_euler',frame=f);el.keyframe_insert('rotation_euler',frame=f)
    for o,k in [(root,'location'),(body,'rotation_euler'),(head,'rotation_euler'),(mouth,'scale'),*[(e,'scale') for e in eyes]]:o.keyframe_insert(k,frame=f)
s.render.filepath=str(out/'frame-');s.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=str(out/'avatar.blend'))
bpy.ops.render.render(animation=True)
