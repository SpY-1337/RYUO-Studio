"""Build-only NASA Blue Marble texture with recorded source and attribution."""
from pathlib import Path
import hashlib,html,json,re,urllib.request
ROOT=Path(__file__).resolve().parent/'textures'
PAGE='https://science.nasa.gov/svs/blue-marble-a-seamless-image-mosaic-of-the-earth-wms/'
def main():
    with urllib.request.urlopen(PAGE,timeout=25) as response:body=response.read().decode()
    urls=re.findall(r'https://assets\.science\.nasa\.gov/[^\s"<>]+bluemarble-2048\.png[^\s"<>]*',body)
    if not urls:raise RuntimeError('NASA texture link is unavailable')
    url=html.unescape(urls[0])
    with urllib.request.urlopen(url,timeout=25) as response:data=response.read(15000001)
    if not data.startswith(b'\x89PNG') or len(data)>15000000:raise ValueError('Unexpected NASA texture')
    ROOT.mkdir(exist_ok=True);(ROOT/'earth.png').write_bytes(data)
    (ROOT/'SOURCES.json').write_text(json.dumps({'earth.png':dict(page=PAGE,download=url,credit='Reto Stockli (NASA/GSFC), NASA Earth Observatory / Blue Marble',sha256=hashlib.sha256(data).hexdigest())},indent=2)+'\n')
    print('NASA Blue Marble build texture saved:',len(data),'bytes')
if __name__=='__main__':main()
