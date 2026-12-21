"""Build original spatial movie loops, on the PC only.

Build dependency: moderngl==5.12.0, glcontext==3.3.0; FFmpeg with libvpx-vp9.
Not required to run Studio. Windows uses WGL, Linux can use --backend egl.
"""
import argparse,hashlib,json,shutil,subprocess,time
from pathlib import Path

FAMILIES=[('portal','Portal / Portal 2 / Aperture Desk Job',0),('half-life','Half-Life / Black Mesa',1),('half-life2','Half-Life 2 / City 17',2),('counter-strike','Counter-Strike / Courtyard',3),('team-fortress','Team Fortress / Frontline',4),('left4dead','Left 4 Dead / Last stand',5),('day-of-defeat','Day of Defeat / Town',6),('dota','Dota / The ancients',7),('ricochet','Ricochet / Floating arena',8),('deathmatch','Deathmatch Classic / Keep',9)]
HERE=Path(__file__).resolve().parent

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--scene',choices=[x[0] for x in FAMILIES]);parser.add_argument('--output',type=Path,default=HERE.parent/'ui/backgrounds');parser.add_argument('--still',type=float);parser.add_argument('--width',type=int,default=2240);parser.add_argument('--backend');parser.add_argument('--force',action='store_true');args=parser.parse_args()
 import moderngl
 ctx=moderngl.create_context(standalone=True,**({'backend':args.backend} if args.backend else {}));print('Build renderer:',ctx.info['GL_RENDERER'],flush=True)
 width=args.width;height=round(width*1080/2240);height+=height%2
 program=ctx.program(vertex_shader='#version 330\nvoid main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(p*2.-1.,0.,1.);}',fragment_shader=(HERE/'cinematic.frag').read_text())
 program['resolution'].value=(width,height);vao=ctx.vertex_array(program,[]);fbo=ctx.simple_framebuffer((width,height),components=3);fbo.use();args.output.mkdir(parents=True,exist_ok=True)
 selected=[x for x in FAMILIES if not args.scene or x[0]==args.scene]
 manifest_path=args.output/'manifest.json';clips={}
 if manifest_path.exists():clips={r['scene']:r for r in json.loads(manifest_path.read_text())['clips']}
 for name,title,code in selected:
  scene='valve-'+name;program['family'].value=code;program['seconds'].value=args.still or 0
  if args.still is not None:
   from PIL import Image
   vao.render(vertices=3);Image.frombytes('RGB',(width,height),fbo.read(components=3,alignment=1)).transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(args.output/(scene+f'-{args.still:g}.png'));continue
  path=args.output/(scene+'.webm');temporary=path.with_suffix('.partial.webm')
  if path.exists() and not args.force:print('Kept',path.name,flush=True);continue
  started=time.monotonic();ffmpeg=shutil.which('ffmpeg')
  if not ffmpeg:raise RuntimeError('FFmpeg is needed only to build the artwork')
  log_path=args.output/(scene+'.render.log')
  with log_path.open('w') as log:
   encoder=subprocess.Popen([ffmpeg,'-y','-hide_banner','-loglevel','warning','-f','rawvideo','-pixel_format','rgb24','-video_size',f'{width}x{height}','-framerate','30','-i','pipe:0','-vf','vflip','-an','-c:v','libvpx-vp9','-deadline','good','-cpu-used','5','-row-mt','1','-threads','6','-b:v','0','-crf','27','-g','60','-pix_fmt','yuv420p',str(temporary)],stdin=subprocess.PIPE,stderr=log,stdout=subprocess.DEVNULL)
   try:
    for frame in range(360):
     program['seconds'].value=frame/30.;vao.render(vertices=3);encoder.stdin.write(fbo.read(components=3,alignment=1))
     if frame%90==0:print(scene,frame,'/ 360',flush=True)
    encoder.stdin.close();returncode=encoder.wait(timeout=120)
    if returncode:raise RuntimeError(log_path.read_text())
   finally:
    if encoder.poll() is None:encoder.kill();encoder.wait()
  if width!=2240:raise ValueError('Production movies must be 2240 x 1080')
  temporary.replace(path);clips[scene]=dict(scene=scene,title=title,file=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),bytes=path.stat().st_size,width=2240,height=1080,fps=30,durationSeconds=12)
  manifest_path.write_text(json.dumps(dict(format='ryuo-background-library',version=1,clips=list(clips.values())),indent=2)+'\n',encoding='utf-8')
  print('Rendered',scene,path.stat().st_size,'bytes',round(time.monotonic()-started,1),'seconds',flush=True)
 fbo.release();vao.release();program.release();ctx.release()

if __name__=='__main__':main()
