"""Read-only native Ubuntu/Mint hardware report; never detach Windows devices."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import time


def environment_error(system=None,release=None):
    system=platform.system() if system is None else system
    release=platform.release() if release is None else release
    if system!='Linux':return 'Run this report on native Ubuntu/Linux Mint; Windows was not modified'
    if any(value in release.lower() for value in ('microsoft','wsl')):return 'WSL is software-test coverage, not native six-pin/USB acceptance'
    return None


def report(gpu_id='0',device=None,adb='adb',samples=6,expected_brightness=85):
    if type(expected_brightness) is not int or not 0<=expected_brightness<=100:raise ValueError('Expected brightness must be 0–100 percent')
    result=dict(version=1,measured=False,status='BLOCKED',environment=dict(system=platform.system(),release=platform.release()),
                gpuPins=dict(status='NOT_TESTED'),conventional=dict(status='NOT_TESTED'),cooler=dict(status='NOT_TESTED'),errors=[])
    error=environment_error()
    if error:result['errors'].append(error);return result
    from pinmon.linux import LinuxAstralReader,normalize_bdf
    from ryuostudio.linux_sources import LinuxSources
    source=None
    try:
        with LinuxAstralReader(gpu_id) as reader:
            source=LinuxSources(gpu_id=reader.bdf);frames=[]
            for index in range(samples):
                started=time.monotonic();frame=reader.read();elapsed=time.monotonic()-started
                pins=frame.get('pins',[])
                if elapsed>3 or len(pins)!=6 or [p['pin'] for p in pins]!=[1,2,3,4,5,6]:raise ValueError('Six fresh individual channels were not measured')
                frames.append(dict(acquisitionMs=round(elapsed*1000),capturedAtMs=frame['capturedAtMs'],source=frame['source'],pins=pins))
                if index<samples-1:time.sleep(max(.05,1-elapsed))
            result['measured']=True;result['gpuPins']=dict(status='PASS',gpu=frame['gpu'],samples=frames)
            sensors=source.read_gpu()
            if sensors.get('status')=='LIVE' and normalize_bdf(sensors['gpu'].get('pciBusId'))==reader.bdf:
                result['conventional']=dict(status='PASS',sample=sensors)
            else:result['conventional']=dict(status='UNAVAILABLE',sample=sensors)
            result['hostSensors']=source.read_system();result['storage']=source.read_storage()
    except (OSError,RuntimeError,ValueError,KeyError) as error:result['errors'].append(str(error));result['gpuPins']['status']='UNAVAILABLE'
    finally:
        if source is not None and hasattr(source,'close'):source.close()
    if device:
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,127}',device):raise ValueError('Invalid selected cooler serial')
        try:
            def command(args):
                value=subprocess.run([adb,'-s',device,*args],capture_output=True,text=True,timeout=4)
                if value.returncode or len(value.stdout)>8192:raise RuntimeError('Selected cooler command failed')
                return value.stdout.strip()
            if command(['get-state'])!='device' or command(['shell','getprop ro.product.model; getprop ro.serialno']).split()!=['cm16',device]:raise ValueError('Wrong cooler identity')
            brightness=command(['shell','settings get system screen_brightness; settings get system screen_brightness_mode']).split()
            expected=str(round(expected_brightness*255/100))
            result['cooler']=dict(status='PASS' if brightness==[expected,'0'] else 'CHECK_BRIGHTNESS',serial=device,model='cm16',brightnessReadback=brightness,expectedBrightnessPercent=expected_brightness,readOnly=True)
        except (OSError,subprocess.SubprocessError,RuntimeError,ValueError) as error:result['cooler']=dict(status='UNAVAILABLE',error=str(error))
    result['status']='PASS' if result['gpuPins']['status']=='PASS' and result['conventional']['status']=='PASS' and result['cooler']['status']=='PASS' else 'PARTIAL' if result['measured'] else 'BLOCKED'
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gpu-id',default='0');parser.add_argument('--device');parser.add_argument('--adb',default='adb')
    parser.add_argument('--samples',type=int,default=6);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--expected-brightness',type=int,default=85,help='Saved screen brightness to verify, 0–100 percent; does not change it')
    args=parser.parse_args()
    if not 3<=args.samples<=30:parser.error('Use 3–30 independently acquired samples')
    if not 0<=args.expected_brightness<=100:parser.error('Expected brightness must be 0–100 percent')
    if args.output.is_symlink():parser.error('Choose a regular output file')
    value=report(args.gpu_id,args.device,args.adb,args.samples,args.expected_brightness)
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print(json.dumps(dict(status=value['status'],measured=value['measured'],report=str(args.output))))
    return 0 if value['status']=='PASS' else 2


if __name__=='__main__':raise SystemExit(main())
