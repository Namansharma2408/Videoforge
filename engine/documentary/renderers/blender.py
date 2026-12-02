from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from .base import ShotRenderer


CINEMATIC_SCENE = Path(__file__).with_name("gpu_cinematic_scene.py")


class BlenderRenderer(ShotRenderer):
    engine = "blender"

    def validate(self, shot: dict[str, Any]) -> list[str]:
        if shot.get("template") == "gpu_cinematic":
            if shot.get("params", {}).get("setup") not in ("board", "layers", "aisle"):
                return ["gpu_cinematic setup must be board, layers or aisle"]
        elif shot.get("template") != "gpu_macro_reveal":
            return [f"unsupported Blender template: {shot.get('template')}"]
        return [] if shutil.which("blender") else ["Blender executable not found"]

    def prepare(self, shot: dict[str, Any], work: Path, width: int, height: int, fps: int) -> dict[str, Any]:
        work.mkdir(parents=True, exist_ok=True)
        if shot.get("template") == "gpu_cinematic":
            return {"shot": shot, "work": work, "scene": CINEMATIC_SCENE.resolve(),
                    "width": width, "height": height, "fps": fps,
                    "duration": float(shot["target_seconds"]), "output": work / "shot.mp4",
                    "extra_args": ["--setup", shot["params"]["setup"]]}
        script = r'''import bpy, math, sys
from mathutils import Vector
args=sys.argv[sys.argv.index("--")+1:]; out=args[args.index("--out")+1]; width=int(args[args.index("--width")+1]); height=int(args[args.index("--height")+1]); fps=int(args[args.index("--fps")+1]); seconds=float(args[args.index("--seconds")+1])
bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene; scene.render.engine='BLENDER_EEVEE'; scene.eevee.taa_render_samples=16
scene.render.resolution_x=width; scene.render.resolution_y=height; scene.render.resolution_percentage=50 if width<=1280 else 100; scene.render.fps=fps
scene.frame_end=round(seconds*fps); scene.render.image_settings.file_format='PNG'; scene.render.filepath=out[:-4]+'_frames/'
scene.world.color=(.003,.005,.009); scene.view_settings.view_transform='AgX'
def mat(name,color,metallic=0,rough=.35,emission=0):
 m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True; bs=m.node_tree.nodes.get('Principled BSDF'); bs.inputs['Base Color'].default_value=(*color,1); bs.inputs['Metallic'].default_value=metallic; bs.inputs['Roughness'].default_value=rough
 if emission: bs.inputs['Emission Color'].default_value=(*color,1); bs.inputs['Emission Strength'].default_value=emission
 return m
metal=mat('brushed dark titanium',(.075,.11,.14),.78,.26); edge=mat('satin graphite ceramic',(.018,.032,.04),.32,.3); die_mat=mat('silicon glass',(.012,.026,.04),.45,.18); red=mat('compute region',(.44,.055,.045),.42,.25,.22); teal=mat('signal trace',(.035,.24,.22),.45,.25,.35); gold=mat('copper contact',(.42,.22,.09),.82,.24)
def bevel(obj,width=.06,segments=3):
 mod=obj.modifiers.new('machined edge radius','BEVEL'); mod.width=width; mod.segments=segments
 if width>0: obj.modifiers.new('weighted corner normals','WEIGHTED_NORMAL')
 return obj
def cube(name,dims,loc,material,radius=.05):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=name; o.dimensions=dims; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(material); bevel(o,min(radius,min(dims)*.22)); return o
# Schematic reconstruction: stacked package, die, interposer and repeated compute blocks.
cube('substrate', (5.2,3.9,.34),(0,0,0),edge,.12)
cube('metal package rim',(4.35,3.08,.30),(0,0,.29),metal,.09)
cube('silicon die',(3.05,2.12,.13),(0,0,.50),die_mat,.035)
cube('die active plane',(2.83,1.90,.025),(0,0,.578),edge,.025)
# Repeated regions are schematic compute clusters, not a claimed real die layout.
for y in range(4):
 for x in range(6):
  xx=-1.13+x*.45; yy=-.70+y*.46
  cube('compute cluster',(0.34,.34,.06),(xx,yy,.625), red if (x+y)%4==0 else metal,0)
  if (x+y)%3==0: cube('local interconnect',(0.08,.22,.012),(xx+.18,yy,.663),teal,0)
# Dense contact rows create a real macro texture around the package edge.
for side in (-1,1):
 for i in range(20):
  x=-2.0+i*.21
  cube('copper contact',(0.105,.40,.06),(x,side*1.82,-.14),gold,0)
for side in (-1,1):
 for i in range(14):
  y=-1.36+i*.21
  cube('side contact',(.40,.105,.06),(side*2.42,y,-.14),gold,0)
# Fine signal traces, deliberately sparse so they read as engineered paths.
for i in range(7):
 y=-1.25+i*.40
 cube('signal trace',(1.0,.018,.012),(1.65,y,-.14),teal,0)
 cube('trace terminal',(.055,.055,.018),(1.17,y,-.13),gold,0)
cube('dark ground',(200,200,.10),(0,0,-.47),mat('black studio',(0.006,.009,.013),.08,.52),.02)
# Low macro dolly with a small lateral drift; camera ends on the object, not a UI label.
bpy.ops.object.camera_add(location=(5.9,-7.6,5.2)); cam=bpy.context.object; scene.camera=cam; cam.data.lens=62; cam.data.dof.use_dof=True; cam.data.dof.focus_object=bpy.data.objects.get('silicon die'); cam.data.dof.aperture_fstop=8.0
target=Vector((0,0,.15)); cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler(); cam.keyframe_insert(data_path='location',frame=1); cam.location=Vector((4.5,-7.0,4.6)); cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler(); cam.keyframe_insert(data_path='location',frame=scene.frame_end); cam.keyframe_insert(data_path='rotation_euler',frame=scene.frame_end)
def area(name,loc,power,color,size):
 bpy.ops.object.light_add(type='AREA',location=loc); l=bpy.context.object; l.name=name; l.data.energy=power; l.data.color=color; l.data.shape='DISK'; l.data.size=size; l.rotation_euler=(Vector((0,0,.25))-l.location).to_track_quat('-Z','Y').to_euler()
area('cool soft key',(1,-4,6),720,(.69,.82,1.0),4.0); area('warm edge',(-4,1,3.3),1050,(1.0,.43,.22),2.6); area('top strip',(1,4,5),950,(.24,.73,.74),2.0); area('front fill',(4,-2,1.6),130,(.45,.6,.66),3.0)
# Keep highlights controlled in lighting/material values; Blender 5.2 compositor node groups are configured separately.
if '--still-frame' in args:
 scene.frame_set(min(scene.frame_end,max(1,int(args[args.index('--still-frame')+1]))))
 scene.render.filepath=args[args.index('--still-path')+1]
 bpy.ops.render.render(write_still=True)
else:
 bpy.ops.render.render(animation=True)
'''
        path = work / "scene.py"
        path.write_text(script, encoding="utf-8")
        return {"shot": shot, "work": work, "scene": path, "width": width, "height": height, "fps": fps,
                "duration": float(shot["target_seconds"]), "output": work / "shot.mp4"}

    def render(self, job: dict[str, Any]) -> Path:
        errors = self.validate(job["shot"])
        if errors:
            raise RuntimeError("Blender shot validation failed: " + "; ".join(errors))
        out = job["output"].resolve()
        cmd = ["blender", "-b", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1", "--python", str(job["scene"]), "--", "--out", str(out),
               "--width", str(job["width"]), "--height", str(job["height"]), "--fps", str(job["fps"]), "--seconds", str(job["duration"]), *job.get("extra_args", [])]
        frames_dir = out.with_name(out.stem + "_frames")
        if frames_dir.exists():
            for frame in frames_dir.glob("[0-9][0-9][0-9][0-9].png"):
                frame.unlink()
        with (job["work"] / "blender.log").open("w") as log:
            subprocess.run(cmd, cwd=job["work"], stdout=log, stderr=subprocess.STDOUT, check=True, timeout=1200)
        frames = list(frames_dir.glob("*.png"))
        if len(frames) != round(job["duration"] * job["fps"]):
            raise RuntimeError(f"Blender returned an unexpected frame count for {out}; see {job['work'] / 'blender.log'}")
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-framerate", str(job["fps"]),
                        "-i", str(frames_dir / "%04d.png"), "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:v", "libx264", "-preset", "fast" if job.get("extra_args") else "ultrafast", "-crf", "17" if job.get("extra_args") else "18",
                        "-pix_fmt", "yuv420p", str(out)], check=True, timeout=600)
        return out
