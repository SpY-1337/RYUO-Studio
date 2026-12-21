import contextlib
import importlib.util
import io
import json
import hashlib
import os,subprocess
from pathlib import Path
import tarfile
import tempfile
import unittest

def firmware_inputs(source,root):
    names=['LICENSE','THIRD_PARTY.md','docs/FIRMWARE-INSTALLATION.md','docs/FIRMWARE-SUPPORT.md','docs/COMPATIBILITY-REPORT.md']+['studio/ui/firmware/'+name for name in ('manifest.json','dashboard.apk','dashboard.product.patch')]
    for name in names:
        target=root/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((source/name).read_bytes())


class ValvePackageTests(unittest.TestCase):
    @unittest.skipUnless(os.name=='posix','Execute packaged shell launchers on POSIX')
    def test_linux_launcher_runs_from_a_windows_crlf_checkout(self):
        source=Path(__file__).resolve().parents[1]
        spec=importlib.util.spec_from_file_location('crlf_package',source/'studio/package_linux.py');package=importlib.util.module_from_spec(spec);spec.loader.exec_module(package)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);package.ROOT=root
            for folder in ('host/ryuostudio','host/pinmon','studio/ui'):(root/folder).mkdir(parents=True,exist_ok=True)
            firmware_inputs(source,root)
            for name in ('host/run_studio.py','host/run_linux_collector.py','host/native_acceptance.py','studio/README-LINUX.md','studio/RELEASE-NOTES.md','studio/GAME-PROFILES.md','studio/STREAMED-BACKGROUNDS.md','studio/AFTER-HOURS.md','studio/BACKGROUND-LIBRARY.md'):(root/name).write_text('controlled fixture\n')
            (root/'studio/linux.py').write_text("import sys\nprint('PACKAGED_LAUNCH '+sys.argv[-1])\n")
            (root/'studio/start-studio.sh').write_bytes((source/'studio/start-studio.sh').read_bytes().replace(b'\r\n',b'\n').replace(b'\n',b'\r\n'))
            with contextlib.redirect_stdout(io.StringIO()):package.main()
            unpacked=root/'unpacked'
            with tarfile.open(next((root/'studio/dist').glob('*.tar.gz'))) as archive:archive.extractall(unpacked,filter='data')
            result=subprocess.run([str(unpacked/'RYUO-Studio-0.8.1/start-studio'),'--help'],capture_output=True,text=True,timeout=5)
            self.assertEqual(result.returncode,0,result.stderr);self.assertEqual(result.stdout.strip(),'PACKAGED_LAUNCH --help')

    def test_linux_archive_carries_the_same_animation_catalog(self):
        source=Path(__file__).resolve().parents[1]
        spec=importlib.util.spec_from_file_location('valve_package',source/'studio/package_linux.py');package=importlib.util.module_from_spec(spec);spec.loader.exec_module(package)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);package.ROOT=root
            for folder in ('host/ryuostudio','host/pinmon','studio/ui'):(root/folder).mkdir(parents=True,exist_ok=True)
            firmware_inputs(source,root)
            paths=['studio/ui/valve-scenes.json','studio/ui/valve-scenes.mjs','studio/ui/video-backgrounds.mjs','host/ryuostudio/backgrounds.py','host/run_studio.py','host/run_linux_collector.py','host/native_acceptance.py','studio/linux.py','studio/start-studio.sh','studio/README-LINUX.md','studio/GAME-PROFILES.md','studio/STREAMED-BACKGROUNDS.md','studio/AFTER-HOURS.md','studio/BACKGROUND-LIBRARY.md']
            paths.append('studio/RELEASE-NOTES.md')
            for name in paths:
                target=root/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((source/name).read_bytes())
            media=root/'studio/ui/backgrounds';media.mkdir();catalog=json.loads((source/'studio/ui/backgrounds/manifest.json').read_text());catalog['clips']=[c for c in catalog['clips'] if c['scene']=='valve-portal']
            (media/'manifest.json').write_text(json.dumps(catalog));movie='studio/ui/backgrounds/valve-portal.webm';(root/movie).write_bytes((source/movie).read_bytes())
            with contextlib.redirect_stdout(io.StringIO()):package.main()
            with tarfile.open(next((root/'studio/dist').glob('*.tar.gz'))) as archive:
                member=next((n for n in archive.getnames() if n.endswith('/studio/ui/valve-scenes.json')),None)
                self.assertIsNotNone(member,'Linux users need the same background catalog')
                self.assertEqual(archive.extractfile(member).read(),(source/'studio/ui/valve-scenes.json').read_bytes())
                movie_member=next(n for n in archive.getnames() if n.endswith('/'+movie));self.assertEqual(archive.extractfile(movie_member).read(),(source/movie).read_bytes())
                manifest=json.load(archive.extractfile('RYUO-Studio-0.8.1/manifest.json'));records={e['path']:e for e in manifest['files']}
                self.assertEqual(records[movie]['sha256'],hashlib.sha256((source/movie).read_bytes()).hexdigest());self.assertIn('studio/ui/backgrounds/manifest.json',records);self.assertEqual(archive.getmember('RYUO-Studio-0.8.1/start-studio').mode,0o755)
                self.assertEqual(records['studio/ui/firmware/dashboard.product.patch']['sha256'],hashlib.sha256((source/'studio/ui/firmware/dashboard.product.patch').read_bytes()).hexdigest())


if __name__=='__main__':unittest.main()
