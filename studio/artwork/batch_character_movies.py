"""Render distinct games concurrently with a bounded number of Blender workers."""
import argparse,concurrent.futures,json,subprocess,sys,time
from pathlib import Path
from characters import load_recipes
HERE=Path(__file__).resolve().parent

def main():
 p=argparse.ArgumentParser();p.add_argument('--common',type=Path,required=True);p.add_argument('--tools',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--settings',type=Path,required=True);p.add_argument('--jobs',type=int,choices=(1,2),default=2);p.add_argument('--exclude',action='append',default=[]);p.add_argument('--stills',action='store_true');args=p.parse_args();rows=[r for r in load_recipes(HERE/'characters.json') if r['slug'] not in args.exclude];started=time.monotonic();results=[]
 # Prepare shared projection maps once, before launching independent game jobs.
 from build_characters import prepare_projection
 prepare_projection(args.output,args.settings)
 def build(row):
  slug=row['slug'];out=args.output/slug;out.mkdir(parents=True,exist_ok=True);t=time.monotonic()
  cmd=[sys.executable,str(HERE/'build_characters.py'),'--common',str(args.common),'--tools',str(args.tools),'--output',str(args.output),'--settings',str(args.settings),'--slug',slug]
  if not args.stills:cmd.append('--movie')
  with (out/'batch.log').open('w') as log:process=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=4500)
  result=dict(slug=slug,ok=process.returncode==0 and (out/('preview.png' if args.stills else 'movie.webm')).is_file(),seconds=round(time.monotonic()-t,1));print(json.dumps(result),flush=True);return result
 with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
  futures=[pool.submit(build,row) for row in rows]
  for future in concurrent.futures.as_completed(futures):
   results.append(future.result());(args.output.parent/('still-dispatch.json' if args.stills else 'movie-dispatch.json')).write_text(json.dumps(dict(seconds=round(time.monotonic()-started,1),completed=results),indent=2))
 if any(not r['ok'] for r in results):raise SystemExit(1)
if __name__=='__main__':main()
