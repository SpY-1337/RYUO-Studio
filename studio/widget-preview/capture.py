"""Capture and exercise only an owned, invisible headless browser against the preview server."""
from argparse import ArgumentParser
import base64
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler, Request
from urllib.parse import urlsplit

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):return None

opener=build_opener(ProxyHandler({}),NoRedirect())


class CDP:
    def __init__(self, url):
        import websocket  # Optional development helper, never a Studio runtime dependency.
        self.ws = websocket.create_connection(url, suppress_origin=True, timeout=6)
        self.sequence = 0
        self.errors = []

    def call(self, method, params=None):
        self.sequence += 1
        identity = self.sequence
        self.ws.send(json.dumps(dict(id=identity, method=method, params=params or {})))
        while True:
            value = json.loads(self.ws.recv())
            if value.get('method') == 'Runtime.exceptionThrown':
                self.errors.append(value['params'])
            if value.get('id') == identity:
                if 'error' in value:
                    raise RuntimeError(value['error'])
                return value.get('result', {})

    def evaluate(self, expression):
        result = self.call('Runtime.evaluate', dict(expression=expression, returnByValue=True, awaitPromise=True))
        if result.get('exceptionDetails'):
            raise RuntimeError(result['exceptionDetails'])
        return result.get('result', {}).get('value')

    def wait(self, expression, timeout=8):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            try:
                if self.evaluate(expression):
                    return
            except RuntimeError as error:
                if 'Inspected target navigated or closed' not in str(error) and 'Execution context was destroyed' not in str(error):
                    raise
            time.sleep(.1)
        raise TimeoutError(expression)

    def screenshot(self, path, full=False):
        options = dict(format='png', captureBeyondViewport=full)
        if full:
            size = self.call('Page.getLayoutMetrics')['cssContentSize']
            options['clip'] = dict(x=0, y=0, width=size['width'], height=size['height'], scale=1)
        image = self.call('Page.captureScreenshot', options)
        path.write_bytes(base64.b64decode(image['data']))


def capture(url, output, browser, seed=None):
    address=urlsplit(url)
    if address.scheme!='http' or address.hostname!='127.0.0.1' or not address.port or address.username or address.password or address.path not in ('','/') or address.query or address.fragment:
        raise ValueError('Use the isolated literal loopback preview URL')
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    with opener.open(url.rstrip('/') + '/api/bootstrap', timeout=2) as response:
        bootstrap=json.load(response)
    if bootstrap.get('previewOnly') is not True:
        raise ValueError('Refusing to control a live Studio service')
    if seed is not None:
        body=json.dumps(dict(revision=bootstrap['revision'],settings=json.loads(seed.read_text(encoding='utf-8'))['settings'])).encode()
        request=Request(url.rstrip('/')+'/api/settings',data=body,headers={'Content-Type':'application/json','X-Ryuo-Session':bootstrap['sessionToken'],'Origin':url.rstrip('/')},method='POST')
        with opener.open(request,timeout=2) as response:json.load(response)
    with tempfile.TemporaryDirectory(prefix='owned-headless-', dir=output) as profile:
        assert Path(profile).resolve().is_relative_to(output)
        command = [str(browser), '--headless=new', '--no-first-run', '--no-default-browser-check',
                   '--disable-background-networking', '--disable-extensions', '--disable-sync',
                   '--disable-component-update', '--disable-gpu', '--use-angle=swiftshader',
                   '--enable-unsafe-swiftshader', '--remote-debugging-port=0', '--remote-debugging-address=127.0.0.1',
                   '--user-data-dir=' + profile, '--window-size=1600,1080', 'about:blank']
        with (output / 'headless-browser.log').open('w', encoding='utf-8') as log:
            process = subprocess.Popen(command, stdout=log, stderr=log,
                                       creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            cdp = None
            receipt = dict(isolatedHeadless=True, softwareRenderingRequested=True, desktopInput=False,
                           origin=url, checks={})
            try:
                active = Path(profile) / 'DevToolsActivePort'
                until = time.monotonic() + 10
                while not active.exists() and time.monotonic() < until:
                    if process.poll() is not None:
                        raise RuntimeError('Owned headless browser exited before debugging became available')
                    time.sleep(.1)
                port = int(active.read_text().splitlines()[0])
                with opener.open(f'http://127.0.0.1:{port}/json/list', timeout=2) as response:
                    page = next(item for item in json.load(response) if item['type'] == 'page')
                cdp = CDP(page['webSocketDebuggerUrl'])
                cdp.call('Page.enable');cdp.call('Runtime.enable')
                cdp.call('Emulation.setDeviceMetricsOverride', dict(width=1600, height=1080, deviceScaleFactor=1, mobile=False))
                cdp.call('Emulation.setEmulatedMedia', dict(features=[dict(name='prefers-reduced-motion', value='reduce')]))
                cdp.call('Page.navigate', dict(url=url.rstrip('/') + '/styles'))
                cdp.wait("document.body?.dataset.ready==='true'")
                cdp.screenshot(output / 'six-connector-styles.png', True)
                receipt['checks']['sixGalleryPanels'] = cdp.evaluate("document.querySelectorAll('article canvas').length===6")
                cdp.call('Page.navigate', dict(url=url))
                cdp.wait("window.RyuoStudio&&document.querySelector('#pin-style')?.options.length===7&&document.querySelector('#draft-state')?.textContent==='Saved on this computer'&&document.querySelector('#simulation-banner')?.textContent.includes('illustrative')")
                receipt['checks']['oneLegacyConnectorTarget'] = cdp.evaluate("document.querySelectorAll('[data-widget-id=\"gpu-pins\"]').length===1&&document.querySelectorAll('[data-widget-id=\"pin-1\"]').length===0")
                receipt['checks']['illustrationDisclosed'] = cdp.evaluate("document.querySelector('#simulation-banner').textContent.includes('illustrative')")
                before = cdp.evaluate("RyuoStudio.captureDraft().settings.layout.widgets.filter(w=>w.type==='pin').map(w=>({pin:w.pin,x:w.x,y:w.y,w:w.w,h:w.h}))")
                target = cdp.evaluate("(()=>{const r=document.querySelector('[data-widget-id=\"gpu-pins\"]').getBoundingClientRect(),s=document.querySelector('#flat-surface').getBoundingClientRect();return{x:r.x+r.width*.5,y:r.y+r.height*.5,dx:20*s.width/2240,dy:10*s.height/1080};})()")
                for kind,x,y,buttons in [('mouseMoved',target['x'],target['y'],0),('mousePressed',target['x'],target['y'],1),('mouseMoved',target['x']+target['dx'],target['y']+target['dy'],1),('mouseReleased',target['x']+target['dx'],target['y']+target['dy'],0)]:
                    cdp.call('Input.dispatchMouseEvent', dict(type=kind,x=x,y=y,button='left' if buttons or kind=='mouseReleased' else 'none',buttons=buttons,clickCount=1))
                after = cdp.evaluate("RyuoStudio.captureDraft().settings.layout.widgets.filter(w=>w.type==='pin').map(w=>({pin:w.pin,x:w.x,y:w.y,w:w.w,h:w.h}))")
                receipt['checks']['oneDragMovesAllSix'] = len(before)==len(after)==6 and all(abs(b['x']-a['x']-20)<.002 and abs(b['y']-a['y']-10)<.002 for a,b in zip(before,after))
                cdp.evaluate("document.querySelector('#undo').click()")
                restored = cdp.evaluate("RyuoStudio.captureDraft().settings.layout.widgets.filter(w=>w.type==='pin').map(w=>({pin:w.pin,x:w.x,y:w.y,w:w.w,h:w.h}))")
                receipt['checks']['undoRestoresConfirmedPins'] = restored == before
                corner=cdp.evaluate("(()=>{const r=document.querySelector('[data-widget-id=\"gpu-pins\"] .resize-handle').getBoundingClientRect(),s=document.querySelector('#flat-surface').getBoundingClientRect();return{x:r.x+r.width/2,y:r.y+r.height/2,dx:20*s.width/2240,dy:10*s.height/1080};})()")
                for kind,x,y,buttons in [('mouseMoved',corner['x'],corner['y'],0),('mousePressed',corner['x'],corner['y'],1),('mouseMoved',corner['x']+corner['dx'],corner['y']+corner['dy'],1),('mouseReleased',corner['x']+corner['dx'],corner['y']+corner['dy'],0)]:
                    cdp.call('Input.dispatchMouseEvent',dict(type=kind,x=x,y=y,button='left' if buttons or kind=='mouseReleased' else 'none',buttons=buttons,clickCount=1))
                resized=cdp.evaluate("RyuoStudio.captureDraft().settings.layout.widgets.filter(w=>w.type==='pin').map(w=>({pin:w.pin,x:w.x,y:w.y,w:w.w,h:w.h}))")
                receipt['checks']['oneResizeResizesAllSix']=len(resized)==6 and all(b['w']>a['w'] and b['h']>a['h'] for a,b in zip(before,resized))
                cdp.evaluate("document.querySelector('#undo').click()")
                priorScales=cdp.evaluate("RyuoStudio.captureDraft().settings.layout.widgets.filter(w=>w.type==='pin').map(w=>w.textScale)")
                cdp.evaluate("document.querySelector('#text-scale').value='120';document.querySelector('#text-scale').dispatchEvent(new Event('input',{bubbles:true}));document.querySelector('#text-scale').dispatchEvent(new Event('change',{bubbles:true}))")
                scales=cdp.evaluate("RyuoStudio.captureDraft().settings.layout.widgets.filter(w=>w.type==='pin').map(w=>w.textScale)")
                receipt['checks']['legacyTextScaleRemainsOneStableControl']=cdp.evaluate("document.querySelector('#text-scale').value==='120'") and len(scales)==6 and all(abs(b-a*1.2)<.002 for a,b in zip(priorScales,scales))
                cdp.evaluate("document.querySelector('#undo').click()")
                cdp.evaluate("document.querySelector('#pin-style').value='thermal';document.querySelector('#pin-style').dispatchEvent(new Event('change',{bubbles:true}))")
                cdp.wait("document.querySelector('#pin-style').value==='thermal'")
                receipt['checks']['restyleProducesOneCanonicalGroup'] = cdp.evaluate("(()=>{const w=RyuoStudio.captureDraft().settings.layout.widgets;return w.filter(x=>x.type==='pin-group'&&x.style==='thermal').length===1&&!w.some(x=>x.type==='pin');})()")
                cdp.screenshot(output / 'studio-thermal-flat.png')
                cdp.evaluate("document.querySelector('[data-view=\"folded\"]').click()")
                time.sleep(.3)
                receipt['checks']['foldedPreviewAvailable'] = cdp.evaluate("!document.querySelector('#folded-canvas').hidden")
                cdp.screenshot(output / 'studio-thermal-folded.png')
                cdp.evaluate("document.querySelector('#save').click()")
                cdp.wait("document.querySelector('#draft-state').textContent==='Saved on this computer'")
                origin=cdp.evaluate('performance.timeOrigin')
                cdp.call('Page.reload')
                cdp.wait("performance.timeOrigin!=="+str(origin)+"&&window.RyuoStudio&&document.querySelector('#pin-style')?.value==='thermal'&&document.querySelector('#draft-state')?.textContent==='Saved on this computer'&&document.querySelector('#feed-state')?.textContent.includes('Illustrative preview')")
                receipt['checks']['temporarySaveReloadKeepsStyle'] = True
                receipt['checks']['confirmedGeometryAnd85Retained'] = cdp.evaluate("(()=>{const s=RyuoStudio.captureDraft().settings;return s.brightness===85&&s.front===60&&s.bend===22&&s.angle===56&&s.pitch===30&&s.fold==='right'&&s.calibrationConfirmed;})()")
                cdp.evaluate("document.querySelector('#return-arrange').click();document.querySelector('#library-tab').click();[...document.querySelectorAll('.add-item')].find(n=>n.getAttribute('aria-label')==='Add Chipset temperature').click()")
                receipt['checks']['chipsetTileUsesReportedValue']=cdp.evaluate("document.querySelector('#selected-reading').textContent.includes('52')&&document.querySelector('#sensor-choice').value==='chipset'")
                receipt['chipsetReading']=cdp.evaluate("document.querySelector('#selected-reading').textContent")
                cdp.evaluate("document.querySelector('#sensor-choice').value='cpu-voltage';document.querySelector('#sensor-choice').dispatchEvent(new Event('change',{bubbles:true}))")
                receipt['checks']['cpuVoltageTilePreservesPrecision']=cdp.evaluate("document.querySelector('#selected-reading').textContent.includes('1.355')")
                receipt['voltageReading']=cdp.evaluate("document.querySelector('#selected-reading').textContent")
                cdp.evaluate("document.querySelector('#library-tab').click();[...document.querySelectorAll('.add-item')].find(n=>n.getAttribute('aria-label')==='Add Named motherboard fan').click();document.querySelector('#fan-channel').value='AIO Pump';document.querySelector('#fan-channel').dispatchEvent(new Event('change',{bubbles:true}))")
                receipt['checks']['exactFanChoicePreservesZeroRpm']=cdp.evaluate("document.querySelector('#selected-reading').textContent.trim()==='0 RPM'&&document.querySelector('#reading-status').textContent==='Live'")
                receipt['runtimeErrors'] = cdp.errors
                receipt['ok'] = all(receipt['checks'].values()) and not cdp.errors
            finally:
                (output / 'browser-checks.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
                if cdp:
                    try:cdp.call('Browser.close')
                    except Exception:pass
                    cdp.ws.close()
                try:process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    # This handle owns only the headless helper started above.
                    process.terminate();process.wait(timeout=5)
        return receipt


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--url', required=True)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--browser', type=Path, default=Path('C:/Program Files/Google/Chrome/Application/chrome.exe'))
    parser.add_argument('--seed',type=Path,help='Reset only a verified temporary preview from this read-only settings record.')
    args = parser.parse_args()
    if not args.url.startswith('http://127.0.0.1:'):
        raise ValueError('Use the isolated local preview URL')
    result = capture(args.url, args.output, args.browser,args.seed)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result['ok'] else 1)
