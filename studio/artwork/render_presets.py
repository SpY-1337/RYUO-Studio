"""Render30 original GPU-authored movie loops; development-only dependencies."""
import argparse,hashlib,json,os,shutil,subprocess,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=HERE.parent/'ui/presets');parser.add_argument('--scene');parser.add_argument('--still',type=float);parser.add_argument('--force',action='store_true');parser.add_argument('--backend');args=parser.parse_args()
    import moderngl
    from PIL import Image
    ctx=moderngl.create_context(standalone=True,**({'backend':args.backend} if args.backend else {}))
    print('Preset build renderer:',ctx.info['GL_RENDERER'],flush=True)
    program=ctx.program(vertex_shader='#version330\nvoid main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(p*2.-1.,0.,1.);}'.replace('#version330','#version 330'),fragment_shader=(HERE/'presets.frag').read_text())
    texture=Image.open(HERE/'textures/earth.png').convert('RGB');earth=ctx.texture(texture.size,3,texture.tobytes());earth.build_mipmaps();earth.use(0);program['earth'].value=0
    width,height=2240,1080;program['resolution'].value=(width,height);vao=ctx.vertex_array(program,[]);fbo=ctx.simple_framebuffer((width,height),components=3);fbo.use()
    args.output.mkdir(parents=True,exist_ok=True);concepts=json.loads((args.output/'catalog.json').read_text())['presets']
    manifest_path=args.output/'manifest.json';entries={}
    if manifest_path.exists():entries={c['id']:c for c in json.loads(manifest_path.read_text())['clips']}
    source_sha=hashlib.sha256((HERE/'presets.frag').read_bytes()+(HERE/'textures/earth.png').read_bytes()).hexdigest()
    selected=[(index,c) for index,c in enumerate(concepts) if args.scene is None or c['id']==args.scene]
    # Render the six review choices first; all30 are still published by this run.
    priority=['orbital-earth','event-horizon','neural-pathways','cyberpunk-rooftop','aurora-valley','dimensional-gateways']
    selected.sort(key=lambda row:priority.index(row[1]['id']) if row[1]['id'] in priority else 6+row[0])
    flags=dict(creationflags=subprocess.CREATE_NO_WINDOW) if os.name=='nt' else {}
    for code,concept in selected:
        ident=concept['id'];program['family'].value=code;path=args.output/(ident+'.webm');poster=args.output/(ident+'.jpg')
        if args.still is not None:
            program['seconds'].value=args.still;vao.render(vertices=3);Image.frombytes('RGB',(width,height),fbo.read(components=3,alignment=1)).transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(args.output/(ident+'-still.jpg'),quality=94);continue
        if not args.force and path.is_file() and poster.is_file() and ident in entries and entries[ident]['sha256']==sha(path) and entries[ident].get('artworkSourceSha256')==source_sha:print('Kept',ident,flush=True);continue
        temporary=args.output/(ident+'.partial.webm');started=time.monotonic();log=args.output/(ident+'.render.log')
        with log.open('wb') as errors:
            encoder=subprocess.Popen([shutil.which('ffmpeg'),'-y','-hide_banner','-loglevel','error','-f','rawvideo','-pixel_format','rgb24','-video_size',f'{width}x{height}','-framerate','30','-i','pipe:0','-vf','vflip','-an','-c:v','libvpx-vp9','-deadline','realtime','-cpu-used','6','-row-mt','1','-threads','4','-b:v','0','-crf','28','-g','60','-pix_fmt','yuv420p',str(temporary)],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=errors,**flags)
            try:
                for frame in range(360):
                    program['seconds'].value=frame/30.;vao.render(vertices=3);raw=fbo.read(components=3,alignment=1);encoder.stdin.write(raw)
                    if frame==90:Image.frombytes('RGB',(width,height),raw).transpose(Image.Transpose.FLIP_TOP_BOTTOM).resize((560,270),Image.Resampling.LANCZOS).save(poster,quality=91)
                    if frame%120==0:print(ident,frame,'/360',flush=True)
                    time.sleep(.003)
                encoder.stdin.close()
                if encoder.wait(timeout=60):raise RuntimeError(log.read_text(errors='replace'))
            finally:
                if encoder.poll() is None:encoder.kill();encoder.wait()
        probe=json.loads(subprocess.check_output([shutil.which('ffprobe'),'-v','error','-show_streams','-show_format','-of','json',str(temporary)],timeout=15,**flags))
        stream=probe['streams'][0]
        if stream['codec_name']!='vp9' or (stream['width'],stream['height'])!=(2240,1080) or abs(float(probe['format']['duration'])-12)>.1:raise ValueError('Invalid rendered preset')
        os.replace(temporary,path);entries[ident]=dict(id=ident,file=path.name,poster=poster.name,posterSha256=sha(poster),sha256=sha(path),bytes=path.stat().st_size,width=2240,height=1080,fps=30,durationSeconds=12,artworkSourceSha256=source_sha)
        temp=manifest_path.with_suffix('.tmp');temp.write_text(json.dumps(dict(format='ryuo-preset-library',version=1,clips=list(entries.values())),indent=2)+'\n');os.replace(temp,manifest_path)
        print('Rendered',ident,path.stat().st_size,'bytes',round(time.monotonic()-started,1),'seconds',flush=True)
    fbo.release();vao.release();program.release();ctx.release()
if __name__=='__main__':main()
