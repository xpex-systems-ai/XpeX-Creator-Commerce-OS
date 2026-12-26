"""XPeX procedural 3D scene. Run only inside Blender, from the local runner."""
import bpy, json, math, sys
from pathlib import Path
from mathutils import Vector

def rgba(s):
    return tuple(int(s[i:i+2],16)/255 for i in (1,3,5))+(1.0,)

def aim(obj, target):
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()

def material(name, color, metallic=.0, roughness=.35):
    mat=bpy.data.materials.new(name);mat.use_nodes=True
    bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=color
    bs.inputs['Metallic'].default_value=metallic;bs.inputs['Roughness'].default_value=roughness
    return mat

def area(name,loc,energy,color,size):
    lamp=bpy.data.lights.new(name,'AREA');lamp.energy=energy;lamp.color=color;lamp.shape='DISK';lamp.size=size
    ob=bpy.data.objects.new(name,lamp);bpy.context.collection.objects.link(ob);ob.location=loc;aim(ob,(0,0,1.2))

def mesh_shape(shape):
    if shape=='cube':
        bpy.ops.mesh.primitive_cube_add(size=1.85,location=(0,0,1.65));ob=bpy.context.object
        bevel=ob.modifiers.new('Soft edges','BEVEL');bevel.width=.13;bevel.segments=3
        ob.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
    elif shape=='prism':
        bpy.ops.mesh.primitive_cylinder_add(vertices=6,radius=1.0,depth=2,location=(0,0,1.65));ob=bpy.context.object
        bevel=ob.modifiers.new('Edge bevel','BEVEL');bevel.width=.045;bevel.segments=2
    else:
        vs=[(0,0,1.5),(1,0,0),(0,1,0),(-1,0,0),(0,-1,0),(0,0,-1.5)]
        faces=[(0,1,2),(0,2,3),(0,3,4),(0,4,1),(5,2,1),(5,3,2),(5,4,3),(5,1,4)]
        mesh=bpy.data.meshes.new('Diamond');mesh.from_pydata(vs,[],faces);mesh.update()
        ob=bpy.data.objects.new('Diamond',mesh);bpy.context.collection.objects.link(ob);ob.location=(0,0,1.75)
    ob.name='XPeX animated solid';return ob

def main():
    args=sys.argv[sys.argv.index('--')+1:]
    spec=json.loads(Path(args[0]).read_text(encoding='utf-8'));out=Path(args[1]);draft=args[2]=='draft'
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene;sc.render.engine='CYCLES';sc.cycles.device='CPU';sc.cycles.samples=2 if draft else 32;sc.cycles.use_denoising=False
    sc.render.resolution_x=180 if draft else 720;sc.render.resolution_y=320 if draft else 1280;sc.render.resolution_percentage=100
    sc.render.fps=6 if draft else 24;sc.frame_start=1;sc.frame_end=sc.render.fps*spec['duration']
    sc.render.image_settings.file_format='PNG';sc.render.film_transparent=False
    sc.world=bpy.data.worlds.new('Studio world');sc.world.use_nodes=True;sc.world.node_tree.nodes['Background'].inputs[0].default_value=rgba(spec['background']);sc.world.node_tree.nodes['Background'].inputs[1].default_value=.25
    ob=mesh_shape(spec['shape']);ob.data.materials.append(material('Metallic creative surface',rgba(spec['color']),.68,.25))
    ob.rotation_euler=(.16,.25,0);ob.keyframe_insert(data_path='rotation_euler',frame=1)
    ob.rotation_euler=(.16,.25,math.tau);ob.keyframe_insert(data_path='rotation_euler',frame=sc.frame_end+1)
    if ob.animation_data and ob.animation_data.action:
        for fc in ob.animation_data.action.fcurves:
            for key in fc.keyframe_points:key.interpolation='LINEAR'
    bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=2,depth=.25,location=(0,0,.1));platform=bpy.context.object;platform.data.materials.append(material('Stage',rgba(spec['background']),.4,.4))
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.05));bpy.context.object.data.materials.append(material('Floor',rgba(spec['background']),.12,.55))
    area('Key',(3,-4,6),800,(1,.86,.65),4);area('Fill',(-4,-1,3),550,(.45,.65,1),3);area('Rim',(1,4,5),1000,(.8,.9,1),3)
    camera=bpy.data.cameras.new('Camera');cam=bpy.data.objects.new('Camera',camera);bpy.context.collection.objects.link(cam);cam.location=(4,-7,4);aim(cam,(0,0,1.35));camera.lens=48;sc.camera=cam
    sc.render.filepath=str(out/'frame-');sc.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=str(out/'scene.blend'))
    bpy.ops.render.render(animation=True)
if __name__=='__main__':main()
