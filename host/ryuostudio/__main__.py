"""Private Studio process; EOF from its native parent closes owned resources."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
from .server import create_server
from .settings import SettingsStore
from .sources import StudioSampler
from .collector_lifecycle import WindowsCollector
from .display import PanelBrightness
from .weather import WeatherSource
from .games import GameStore,GameEngine
from .device_link import studio_device_link
from .backgrounds import BackgroundLibrary
from .game_statistics import GameStatistics
from .startup import WindowsStartup
from .standalone import StandaloneStore
from .media_library import MediaLibrary,PersonalBackgrounds
from .photo_library import PhotoLibrary
from .preset_library import PresetLibrary
from .shows import ShowStore,digest_id,linked
from .show_composer import ShowComposer
from .show_backgrounds import ProgramBackgrounds
from .device_config import DeviceConfig
from .firmware import FirmwareManager

def watch_parent(stream,stop,shutdown,resume=None):
    try:
        while True:
            signal=stream.read(1)
            if not signal:break
            if signal==b'R' and resume is not None:resume()
    finally:
        stop.set();shutdown()

def main():
    parser=argparse.ArgumentParser(description='RYUO Studio local bridge')
    parser.add_argument('--assets',type=Path,required=True); parser.add_argument('--data-dir',type=Path,required=True)
    parser.add_argument('--port',type=int,default=0); parser.add_argument('--parent-pipe',action='store_true')
    parser.add_argument('--no-collector-start',action='store_true')
    parser.add_argument('--no-display-control',action='store_true',help='Read-only lifecycle probe: do not start physical brightness control')
    parser.add_argument('--preview-only',action='store_true',help='Separate PC preview; disables device brightness control')
    parser.add_argument('--device',help='Explicit cm16 serial; otherwise use the saved selection or one uniquely detected cooler')
    parser.add_argument('--adb',help='Path to platform-tools adb')
    parser.add_argument('--gpu-id',default='0',help='Linux NVIDIA device index, UUID or PCI bus ID')
    parser.add_argument('--launcher-exe',help='Owned native Windows launcher for current-user login startup')
    args=parser.parse_args()
    if not 0<=args.port<=65535: parser.error('Invalid loopback port')
    if args.preview_only and args.device:parser.error('A desktop preview cannot connect a physical device')
    args.data_dir.mkdir(parents=True,exist_ok=True)
    device_config=DeviceConfig(args.data_dir/'device.json')
    connection=device_config.resolve(serial=args.device,adb=args.adb) if not args.preview_only else dict(serial=None,adb=args.adb,fastboot=None)
    selected=connection['serial'];operation_lock=threading.RLock();maintenance=threading.Event()
    platform_sources=None
    if os.name!='nt':
        from .linux_sources import LinuxSources
        platform_sources=LinuxSources(gpu_id=args.gpu_id)
    settings=SettingsStore(args.data_dir/'settings.json');sampler=StudioSampler(platform_sources=platform_sources);stop=threading.Event()
    owned=None;linux_owned=None;statistics=None;media=None;photos=None;shows=None
    server=None;device_server=None;device_worker=None;brightness_worker=None;weather_worker=None;device_link=None;game_worker=None;link_worker=None
    if os.name=='nt' and not args.no_collector_start and not args.preview_only:
        owned=WindowsCollector(args.data_dir,stop=stop)
    try:
        if os.name!='nt' and not args.no_collector_start and not args.preview_only:
            from .linux_collector import OwnedLinuxCollector
            candidate=OwnedLinuxCollector(args.data_dir,args.gpu_id)
            try:
                linux_owned=candidate.start()
                sampler.collector_url=linux_owned.url;sampler.collector_identity=linux_owned.identity
            except RuntimeError as error:
                sampler.linux_pin_error=str(error)
        # An unavailable Linux reader leaves Studio usable for configuration and
        # firmware checks, but must never forward an unowned pin source.
        feed_selected=selected if os.name=='nt' or linux_owned is not None else None
        display=None if args.no_display_control or args.preview_only or not feed_selected else PanelBrightness(settings,adb=connection['adb'],serial=feed_selected,operation_lock=operation_lock,maintenance=maintenance)
        device_link=studio_device_link(os.name,display,serial=feed_selected if display is not None else None,adb=connection['adb'],operation_lock=operation_lock,maintenance=maintenance)
        def firmware_resume():
            if device_link is not None:device_link.request_recovery()
            if display is not None:display.request_reapply()
        firmware=FirmwareManager(args.data_dir/'firmware-backups',args.assets/'firmware',serial=selected,adb=connection['adb'],fastboot=connection['fastboot'],operation_lock=operation_lock,maintenance=maintenance,on_resume=firmware_resume,enabled=not args.preview_only and not args.no_display_control,allow_device_changes=os.name=='nt')
        games=GameEngine(GameStore(args.data_dir/'game-profiles.json'))
        if not args.preview_only:statistics=GameStatistics(args.data_dir,games).start()
        weather=WeatherSource(settings,appearance=games.effective)
        game_worker=threading.Thread(target=games.run,args=(stop,),daemon=True);game_worker.start()
        weather_worker=threading.Thread(target=weather.run,args=(stop,),daemon=True);weather_worker.start()
        standalone=StandaloneStore(args.data_dir/'standalone.json')
        from .media_budget import MediaBudget
        quota=MediaBudget([args.data_dir/name for name in ('media','photos','programs')],archive_root=args.data_dir/'media-archive')
        media=MediaLibrary(args.data_dir/'media',quota=quota);photos=PhotoLibrary(args.data_dir/'photos',quota=quota)
        presets=PresetLibrary(args.assets/'presets')
        def resolve(kind,source):
            if kind=='photo':return photos.resolve(source)
            if kind=='preset':return presets.resolve(source)
            if kind=='video':
                stream,_=media.open('/api/backgrounds/'+source+'.webm');stream.close();return media.root/(source+'.webm')
            raise ValueError('Unknown show media')
        shows=ShowComposer(args.data_dir/'programs',ShowStore(args.data_dir/'shows.json'),resolve,quota=quota)
        backgrounds=ProgramBackgrounds(PersonalBackgrounds(BackgroundLibrary(args.assets/'backgrounds'),media),shows,settings,presets)
        startup=WindowsStartup(args.launcher_exe if os.name=='nt' and not args.preview_only else None)
        server=create_server(sampler,settings,args.assets,args.port,display=display,weather=weather,preview_only=args.preview_only,games=games,device_link=device_link,backgrounds=backgrounds,statistics=statistics,startup=startup,standalone=standalone,media=media,shows=shows,photos=photos,presets=presets,firmware=firmware,device_config=device_config,device_options=connection)
        device_server=create_server(sampler,settings,args.assets,read_only=True,weather=weather,games=games,backgrounds=backgrounds,statistics=statistics,standalone=standalone)
        while device_server.server_port<1024 or device_server.server_port==8765:
            device_server.server_close(); device_server=create_server(sampler,settings,args.assets,read_only=True,weather=weather,games=games,backgrounds=backgrounds,statistics=statistics,standalone=standalone)
        device_worker=threading.Thread(target=device_server.serve_forever,kwargs={'poll_interval':.2},daemon=True); device_worker.start()
        if device_link is not None:
            link_worker=threading.Thread(target=device_link.run,args=(device_server.server_port,stop),kwargs={'pin_port':8765},daemon=True);link_worker.start()
        if display is not None:
            brightness_worker=threading.Thread(target=display.run,args=(stop,),daemon=True);brightness_worker.start()
        callback=owned.ensure_running if owned is not None else None
        worker=threading.Thread(target=sampler.run,args=(stop,callback),daemon=True); worker.start()
        if args.parent_pipe:
            threading.Thread(target=watch_parent,args=(sys.stdin.buffer,stop,server.shutdown,None if device_link is None else device_link.request_recovery),daemon=True).start()
        print(json.dumps(dict(url='http://127.0.0.1:'+str(server.server_port)+'/',
                              deviceUrl='http://127.0.0.1:'+str(device_server.server_port)+'/',deviceReadOnly=True,pid=os.getpid())),flush=True)
        try: server.serve_forever(poll_interval=.2)
        except KeyboardInterrupt: pass
        finally:
            stop.set(); server.server_close(); worker.join(timeout=2)
    finally:
        stop.set()
        if shows is not None:shows.close()
        if photos is not None:photos.close()
        if media is not None:media.close()
        if link_worker is not None:link_worker.join(timeout=5.2)
        if brightness_worker is not None:brightness_worker.join(timeout=3.2)
        if weather_worker is not None:weather_worker.join(timeout=.2)
        if game_worker is not None:game_worker.join(timeout=1.5)
        if device_server is not None:
            if device_link is not None and not device_link.close():print('Owned Linux device link could not be released.',file=sys.stderr)
            if device_link is None and not args.device and display is not None and not display.release_device_link(device_server.server_port):
                print('Owned cooler display forwarding could not be released before shutdown.',file=sys.stderr)
            if device_worker is not None and device_worker.is_alive():device_server.shutdown();device_worker.join(timeout=2)
            device_server.server_close()
        if server is not None:server.server_close()
        if owned is not None:owned.close()
        if linux_owned is not None:linux_owned.close()
        if statistics is not None:statistics.close()

if __name__=='__main__': main()
