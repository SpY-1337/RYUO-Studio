"""Build-only batch runner. All game assets and movies remain in --output."""
import argparse,hashlib,json,shutil,subprocess,time
from pathlib import Path
from characters import load_recipes,source_record,validate_render,validate_equipment
from character_projection import Projection
from character_build_state import fingerprint,completed,record_completion,new_workspace

HERE=Path(__file__).resolve().parent

def prepare_projection(output,settings_path):
 settings=json.loads(settings_path.read_text())['settings']
 if settings.get('fold')!='right':raise ValueError('This review library is calibrated for the confirmed right fold')
 folder=output.parent/'projection';record={k:settings[k] for k in ('front','bend','angle','pitch','fold','calibrationConfirmed','brightness')};record['mappingVersion']=2;maps=[folder/'xmap.pgm',folder/'ymap.pgm']
 if (folder/'calibration.json').exists() and all(p.exists() for p in maps) and json.loads((folder/'calibration.json').read_text())==record:return maps
 projection=Projection(**{k:settings[k] for k in ('front','bend','angle','pitch')});maps=projection.write_maps(folder)
 (folder/'calibration.json').write_text(json.dumps(record,indent=2))
 return maps

def warp_still(out,maps,ffmpeg):
 with (out/'projection.log').open('w') as log:
  subprocess.run([ffmpeg,'-y','-hide_banner','-loglevel','warning','-i',str(out/'preview.png'),'-i',str(maps[0]),'-i',str(maps[1]),'-filter_complex','[0:v][1:v][2:v]remap','-frames:v','1',str(out/'preview-curved.png')],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=30)

def prepare_source2(recipe,common,tools,cache):
 cache.mkdir(parents=True,exist_ok=True);game=common/recipe['game'];archive=game/'pak01_dir.vpk';cli=tools/'vrf/Source2Viewer-CLI.exe';sources=[]
 if not cli.is_file():cli=tools/'vrf/Source2Viewer-CLI'
 models=[recipe['model'],*recipe.get('extras',[])]+([recipe['weapon']] if recipe.get('weapon') else [])
 for number,model in enumerate(models):
  target=cache/('model.glb' if number==0 else 'weapon.glb' if model==recipe.get('weapon') else f'extra-{number}.glb');raw=cache/(f'input-{number}.vmdl_c')
  with (cache/(f'export-{number}.log')).open('w',encoding='utf-8') as log:
   subprocess.run([str(cli),'-i',str(archive),'-f',model,'-o',str(raw)],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=120)
   cmd=[str(cli),'-i',str(archive),'-f',model,'-o',str(target),'--gltf_export_format','glb','--gltf_textures_adapt']
   if number==0:cmd+=['--gltf_export_animations','--gltf_animation_list',recipe['sequence']+',idle,Idle,ref']
   if recipe['slug']=='counter-strike-2' and number==0:cmd+=['--gltf_mesh_list','thirdperson_body,thirdperson_default_gloves']
   subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=180)
  record=source_record(raw);record.update(path=str(archive.resolve())+'!/'+model,container=str(archive.resolve()));sources.append(record)
 record=source_record(archive);record['container']=str(archive.resolve());sources.append(record);(cache/'sources.json').write_text(json.dumps(sources,indent=2))

def build_inputs(recipe,common,tools,blender,report=None):
 inputs=[HERE/name for name in ('characters.py','character_build_state.py','build_characters.py','render_characters.py','character_scene.py','character_projection.py','character_motion.py','character_rig_motion.py','character_actions.py','character_action_rig.py','character_equipment.py','character_grip_pose.py','character_equipment_review.py')];inputs.append(blender)
 inputs.extend(p for p in (tools/'vrf').iterdir() if p.suffix.lower() in ('.exe','.dll') or p.name=='Source2Viewer-CLI')
 inputs.extend(p for p in (tools/'sourceio').rglob('*') if p.is_file() and p.suffix.lower() in ('.py','.pyd','.dll','.blend'))
 game=common/recipe['game'];base=common/recipe['game'].split('/')[0]
 inputs.extend(p for p in base.rglob('*_dir.vpk') if not any(v in p.name for v in ('sound','shader')))
 if (game/recipe['model']).is_file():inputs.append(game/recipe['model'])
 if report:inputs.extend(Path(s['container']) for s in report['sources'] if s.get('container'))
 return sorted(set(inputs),key=str)

def inspect_movie(path):
 value=json.loads(subprocess.check_output([shutil.which('ffprobe'),'-v','error','-count_frames','-show_entries','stream=codec_name,codec_type,width,height,avg_frame_rate,nb_read_frames','-show_entries','format=duration,size','-of','json',str(path)],timeout=60));streams=value.get('streams',[])
 if len(streams)!=1:raise ValueError('Expected one silent video stream')
 video=streams[0]
 for key,want in [('codec_name','vp9'),('codec_type','video'),('width',2240),('height',1080),('avg_frame_rate','30/1'),('nb_read_frames','360')]:
  if video.get(key)!=want:raise ValueError('Unexpected movie '+key)
 if abs(float(value['format']['duration'])-12)>.002 or not 0<int(value['format']['size'])<=268435456:raise ValueError('Unexpected movie duration or size')
 return value

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--common',type=Path,required=True);p.add_argument('--tools',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--slug');p.add_argument('--movie',action='store_true');p.add_argument('--force',action='store_true');p.add_argument('--settings',type=Path);p.add_argument('--warp-stills',action='store_true');args=p.parse_args()
 blender=next(p for p in (args.tools/'blender').rglob('*') if p.name in ('blender.exe','blender') and p.is_file());ffmpeg=shutil.which('ffmpeg');rows=load_recipes(HERE/'characters.json');results=[];args.output.mkdir(parents=True,exist_ok=True)
 maps=prepare_projection(args.output,args.settings) if args.settings else None
 for recipe in rows:
  slug=recipe['slug']
  if args.slug and args.slug!=slug:continue
  out=args.output/slug;out.mkdir(exist_ok=True);movie=out/'movie.webm';started=time.monotonic()
  if args.warp_stills:
   if not maps:raise ValueError('Curved stills require --settings')
   warp_still(out,maps,ffmpeg);print('PROJECTED',slug,flush=True);continue
  calibration=json.loads(args.settings.read_text())['settings'] if args.settings else {}
  calibration={k:calibration[k] for k in ('front','bend','angle','pitch','fold') if k in calibration}
  old_report=None
  try:old_report=validate_render(json.loads((out/'provenance.json').read_text()))
  except (OSError,ValueError,KeyError):pass
  if args.movie and not args.force:
   try:
    inputs=build_inputs(recipe,args.common,args.tools,blender,old_report);signature=fingerprint(recipe,inputs,calibration)
    if completed(out,signature):print('VERIFIED_KEPT',slug,flush=True);continue
   except (OSError,ValueError):pass
  try:
   workspace=new_workspace(out)
   if recipe['engine']=='source2':
    from character_actions import cast
    actors=cast(recipe) if recipe.get('cast') else [recipe]
    for i,actor in enumerate(actors):prepare_source2(actor,args.common,args.tools,workspace/('actor-'+str(i)) if recipe.get('cast') else workspace)
   cmd=[str(blender),'-b','--factory-startup','--python-exit-code','1','--python',str(HERE/'render_characters.py'),'--','--common',str(args.common),'--tools',str(args.tools),'--output',str(args.output),'--workspace',str(workspace),'--slug',slug]
   if args.movie:cmd+=['--movie']
   with (out/'render.log').open('w',encoding='utf-8') as log:subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=3600)
   report=validate_equipment(recipe,validate_render(json.loads((out/'provenance.json').read_text())))
   if maps:warp_still(out,maps,ffmpeg)
   if args.movie:
    partial=out/'movie.partial.webm'
    with (out/'encode.log').open('w') as log:
     cmd=[ffmpeg,'-y','-hide_banner','-loglevel','warning','-framerate','30','-i',str(workspace/'frames/%04d.png')]
     if maps:cmd+=['-i',str(maps[0]),'-i',str(maps[1]),'-filter_complex','[0:v][1:v][2:v]remap']
     cmd+=['-frames:v','360','-an','-c:v','libvpx-vp9','-deadline','good','-cpu-used','5','-row-mt','1','-threads','6','-b:v','0','-crf','25','-g','60','-pix_fmt','yuv420p',str(partial)]
     subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=600)
    proof=inspect_movie(partial);partial.replace(movie);report['movieVerification']=proof;(out/'provenance.json').write_text(json.dumps(report,indent=2)+'\n')
    inputs=build_inputs(recipe,args.common,args.tools,blender,report);signature=fingerprint(recipe,inputs,calibration);record_completion(out,signature,inputs)
   result=dict(slug=slug,status='built',seconds=round(time.monotonic()-started,1),motion=report['motion']);print('BUILT',json.dumps(result),flush=True);results.append(result)
  except Exception as e:result=dict(slug=slug,status='failed',error=str(e));print('FAILED',json.dumps(result),flush=True);results.append(result)
 (args.output/((args.slug+'-' if args.slug else '')+('movie-build.json' if args.movie else 'still-build.json'))).write_text(json.dumps(results,indent=2)+'\n')
 if any(r['status']=='failed' for r in results):raise SystemExit(1)
if __name__=='__main__':main()
