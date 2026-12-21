"""Read-only PC artwork review. Never maps a device port or writes Studio settings."""
import argparse,json,mimetypes,sys
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen

HERE=Path(__file__).resolve().parent;REPO=HERE.parents[1]
sys.path.insert(0,str(HERE));sys.path.insert(0,str(REPO/'host'))
from characters import load_recipes
from ryuostudio.server import ASSETS
from ryuostudio.backgrounds import byte_range

def create_preview_server(output,settings,source,port=0):
 output=Path(output).resolve();rows=load_recipes(HERE/'characters.json');slugs={r['slug'] for r in rows};settings=json.loads(json.dumps(settings));ui=HERE.parent/'ui'
 if source:
  parsed=urlsplit(source)
  if parsed.scheme!='http' or parsed.hostname!='127.0.0.1' or parsed.username or parsed.password or parsed.path!='/api/snapshot' or not parsed.port or parsed.query or parsed.fragment:raise ValueError('Use the existing loopback snapshot endpoint')
 class Handler(BaseHTTPRequestHandler):
  def log_message(self,*args):pass
  def setup(self):super().setup();self.connection.settimeout(3)
  def json(self,code,value):self.send(code,json.dumps(value,allow_nan=False).encode(),'application/json; charset=utf-8')
  def send(self,code,data,kind):
   self.send_response(code);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; media-src 'self'; connect-src 'self'; object-src 'none'; frame-ancestors 'none'");self.end_headers()
   if self.command!='HEAD':
    try:self.wfile.write(data)
    except (OSError,TimeoutError):pass
  def do_POST(self):self.json(405,dict(error='Artwork preview is read-only'))
  do_PUT=do_POST;do_DELETE=do_POST
  def do_HEAD(self):self.do_GET()
  def do_GET(self):
   if self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}':return self.json(403,dict(error='Untrusted host'))
   if self.path=='/api/settings':return self.json(200,settings)
   if self.path=='/api/backgrounds':return self.json(200,dict(format='ryuo-background-library',version=1,storage='pc',clips=[]))
   if self.path=='/api/catalog':
    result=[]
    for r in rows:
     folder=output/r['slug'];record={k:r[k] for k in ('appId','slug','title','character','family')};record.update(still=(folder/'preview.png').is_file(),movie=(folder/'movie.webm').is_file(),curved=(folder/'preview-curved.png').is_file())
     try:
      report=json.loads((folder/'provenance.json').read_text());record.update(character=report['character'],motion=report['motion'],animation=report['animation'],triangles=report['triangles'],texturedMaterials=report['texturedMaterials'])
      kinds={actor['motion'] for actor in report.get('castEvidence',[])}
      if len(kinds)>1:record['motionLabel']='Original and authored full-body actions'
     except (OSError,ValueError,KeyError):pass
     try:record['videoRevision']=json.loads((folder/'completion.json').read_text())['outputs']['movie.webm']['sha256']
     except (OSError,ValueError,KeyError,TypeError):record['videoRevision']=None
     result.append(record)
    return self.json(200,dict(titles=result))
   if self.path=='/api/snapshot':
    try:
     if not source:raise OSError('No live source')
     with urlopen(source,timeout=2) as response:data=response.read(1048577)
     if len(data)>1048576:raise ValueError('Snapshot too large')
     value=json.loads(data)
     if not isinstance(value,dict):raise ValueError('Invalid snapshot')
     return self.json(200,value)
    except (OSError,ValueError):return self.json(200,dict(status='UNAVAILABLE',error='Live Studio telemetry is unavailable'))
   path=None
   if self.path in ('/','/review-gallery.html','/review-gallery.css','/review-gallery.mjs'):path=HERE/('review-gallery.html' if self.path=='/' else self.path[1:])
   elif self.path=='/art/character-hud.mjs':path=HERE/'character-hud.mjs'
   elif self.path.startswith('/ui/') and self.path[4:] in ASSETS:path=ui/self.path[4:]
   elif self.path[1:] in ASSETS:path=ui/self.path[1:]
   elif self.path.startswith('/media/'):
    parts=self.path.split('/')
    if len(parts)==4 and parts[2] in slugs and parts[3] in ('preview.png','preview-curved.png','movie.webm'):path=output/parts[2]/parts[3]
   if path is None or not path.is_file() or path.is_symlink():return self.json(404,dict(error='Not found'))
   if path.suffix=='.webm':
    try:
     size=path.stat().st_size;start,end,partial=byte_range(self.headers.get('Range'),size)
    except ValueError:return self.json(416,dict(error='Invalid range'))
    self.send_response(206 if partial else 200);self.send_header('Content-Type','video/webm');self.send_header('Content-Length',str(end-start+1));self.send_header('Accept-Ranges','bytes');self.send_header('Cache-Control','no-store')
    if partial:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
    self.end_headers()
    if self.command=='HEAD':return
    try:
     with path.open('rb') as stream:
      stream.seek(start);remaining=end-start+1
      while remaining:
       block=stream.read(min(65536,remaining))
       if not block:break
       self.wfile.write(block);remaining-=len(block)
    except (OSError,TimeoutError):pass
    return
   return self.send(200,path.read_bytes(),('text/javascript' if path.suffix=='.mjs' else mimetypes.guess_type(path.name)[0] or 'application/octet-stream'))
 return ThreadingHTTPServer(('127.0.0.1',port),Handler)

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--settings',type=Path,required=True);p.add_argument('--source');p.add_argument('--port',type=int,default=0);args=p.parse_args();settings=json.loads(args.settings.read_text());server=create_preview_server(args.output,settings,args.source,args.port);record=dict(url=f'http://127.0.0.1:{server.server_port}/',readOnly=True,settings=str(args.settings));(args.output.parent/'preview-server.json').write_text(json.dumps(record));print(json.dumps(record),flush=True)
 try:server.serve_forever()
 finally:server.server_close()
if __name__=='__main__':main()
