"""Illustrative screenshots in fresh state: no hardware, processes or owner files."""
import argparse
import copy
import json
from pathlib import Path
import sys
import threading
import time

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'host'))
from ryuostudio.server import create_server
from ryuostudio.settings import SettingsStore,DEFAULTS
from ryuostudio.games import GameStore,GameEngine
from ryuostudio.backgrounds import BackgroundLibrary
from ryuostudio.media_library import MediaLibrary,PersonalBackgrounds
from ryuostudio.photo_library import PhotoLibrary
from ryuostudio.preset_library import PresetLibrary
from ryuostudio.shows import ShowStore
from ryuostudio.show_composer import ShowComposer
from ryuostudio.show_backgrounds import ProgramBackgrounds
from ryuostudio.standalone import StandaloneStore

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--data-dir',required=True,type=Path);parser.add_argument('--port',type=int,default=0);args=parser.parse_args()
    if args.data_dir.exists() or args.data_dir.is_symlink():raise ValueError('Use a new, empty illustrative-preview directory; existing state is never opened')
    args.data_dir.mkdir(parents=True);data=args.data_dir;assets=ROOT/'studio/ui';stop=threading.Event()
    store=SettingsStore(data/'settings.json');settings=copy.deepcopy(DEFAULTS)
    settings.update(front=60,bend=22,angle=56,pitch=30,calibrationConfirmed=True,brightness=85,scene='orbit',contrast=86,motion=35)
    location=dict(name='London · example',region='England',country='United Kingdom',latitude=51.507,longitude=-0.127,timezone='Europe/London')
    settings['weather']['location']=location
    def widget(id,type,title,x,y,w,h,**extra):return dict(id=id,type=type,title=title,x=x,y=y,w=w,h=h,textScale=110,**extra)
    settings['layout']=dict(version=1,mode='custom',widgets=[
        widget('gpu-temp','temperature','GPU temperature',56,230,280,265),widget('gpu-power','power','GPU board power',65,510,261,130),
        widget('gpu-fans','fans','GPU fans',65,661,261,151),widget('gpu-connector','pin-group','GPU connector',470,110,820,610,style='matrix'),
        widget('cpu-package','cpu','CPU package',65,872,327,110),widget('pump-channel','pump','Pump channel',448,872,327,110),
        widget('motherboard','board','Motherboard',831,872,327,110),widget('weather','weather','Local weather',1837,0,403,1080)])
    store.save(0,settings)
    game_store=GameStore(data/'game-profiles.json')
    profiles=[]
    for app,name,process,scene in [(620,'Portal 2','portal2.exe','valve-portal'),(730,'Counter-Strike 2','cs2.exe','valve-counter-strike'),(220,'Half-Life 2','hl2.exe','valve-half-life2'),(440,'Team Fortress 2','tf_win64.exe','valve-team-fortress'),(550,'Left 4 Dead 2','left4dead2.exe','valve-left4dead'),(570,'Dota 2','dota2.exe','valve-dota')]:
        profiles.append(dict(id='steam-'+str(app),name=name,processes=[process],enabled=True,scene=scene,accent='mint',layout=None))
    game_store.save(0,dict(enabled=True,profiles=profiles));games=GameEngine(game_store,detector=lambda:[])
    class Sampler:
        sequence=0
        def snapshot(self):
            self.sequence+=1;now=time.time_ns()//1_000_000
            gpu=dict(name='Example Astral RTX 5090',temperatureC=58.4,memoryTemperatureC=62,powerW=335,utilizationPercent=86,hotspotTemperatureC=67,fans=[dict(fan=1,rpm=1450,percent=49),dict(fan=2,rpm=1460,percent=49)])
            pins=[dict(pin=i+1,currentA=value,voltageV=12.02,peakA=6.4) for i,value in enumerate([4.42,4.50,4.58,4.46,4.52,4.54])]
            frame=dict(schemaVersion=1,status='LIVE',pinSourceOk=True,sourceAgeMs=0,collectorPid=1,sessionId='ILLUSTRATION',sequence=self.sequence,capturedAtMs=now,pins=pins,gpu=gpu,imbalance=dict(state='BALANCED',meanA=4.503,spreadA=.16,maxDeviationPct=1.85,worstPin=1),diagnosticConfig=dict(minimumMeanA=1,deviationPct=20,spreadA=.5,persistSeconds=3),errors=[])
            system=dict(status='LIVE',source='Illustrative example',sourceAgeMs=0,cpu=dict(temperatureC=51,packageTemperatureC=58,loadPercent=33,usagePercent=33,voltageV=1.17,powerW=86,speedMHz=5100),motherboard=dict(temperatureC=31,chipsetTemperatureC=48),fans=[dict(channel='Water Pump+ 1',rpm=3146)],memory=dict(loadPercent=42,temperatureC=38),disk=dict(activityPercent=9,temperatureC=41,readBytesPerSecond=34000000,writeBytesPerSecond=9000000))
            return dict(studioSchemaVersion=1,sampledAtMs=now,bridgeAgeMs=0,gpuSnapshot=frame,gpuSensors=dict(status='LIVE',sourceAgeMs=0,gpu=gpu),system=system,storageAgeMs=0,storage=[dict(id='C:',totalBytes=2000000000000,freeBytes=1200000000000,usedBytes=800000000000)],capabilities=dict(platform='illustration',simulated=True,simulationKind='illustration'))
    class Weather:
        def snapshot(self):return dict(schemaVersion=1,status='LIVE',location=location,ageMs=0,observedAtMs=time.time_ns()//1000000,data=dict(weatherCode=2,isDay=True,temperatureC=18,feelsLikeC=18,highC=20,lowC=12,humidityPct=61,windKph=12))
        def search(self,q):return [location]
        def refresh(self):pass
    class DemoFirmware:
        def snapshot(self):return dict(state='IDLE',busy=False,enabled=False,canInstall=False,canCancel=False,id=None,serial='DEMO-COOLER',message='Illustrative preview. No USB device is connected; installation is disabled.',model='ASUS ROG RYUO IV SLC 360 ARGB',testedBase='ASUS V1.0.11 / 20261114.100507',receiver='0.11.0')
        def action(self,value):raise ValueError('Illustrative preview never contacts or writes a device')
    media=MediaLibrary(data/'media');photos=PhotoLibrary(data/'photos');presets=PresetLibrary(assets/'presets')
    def resolve(kind,source):
        if kind=='preset':return presets.resolve(source)
        if kind=='photo':return photos.resolve(source)
        if kind=='video':return media.root/(source+'.webm')
        raise ValueError('Unknown illustrative media')
    shows=ShowComposer(data/'programs',ShowStore(data/'shows.json'),resolve)
    backgrounds=ProgramBackgrounds(PersonalBackgrounds(BackgroundLibrary(assets/'backgrounds'),media),shows,store,presets)
    server=create_server(Sampler(),store,assets,args.port,preview_only=True,weather=Weather(),games=games,backgrounds=backgrounds,standalone=StandaloneStore(data/'standalone.json'),media=media,photos=photos,presets=presets,shows=shows,firmware=DemoFirmware())
    threading.Thread(target=games.run,args=(stop,),daemon=True).start()
    print(json.dumps(dict(url='http://127.0.0.1:'+str(server.server_port)+'/',pid=__import__('os').getpid(),simulated=True,hardwareOpened=False)),flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:stop.set();server.server_close();shows.close();photos.close();media.close()
if __name__=='__main__':main()
