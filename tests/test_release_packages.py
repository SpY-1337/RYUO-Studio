"""Release artifacts include only verified manifest payloads, never local state."""
import hashlib,io,json,subprocess,sys,tarfile,tempfile,unittest,zipfile
from pathlib import Path

SCRIPT=Path(__file__).resolve().parents[1]/'studio/release.py'

class ReleaseTests(unittest.TestCase):
    def fixture(self,root):
        bundle=root/'windows';bundle.mkdir();(bundle/'runtime').mkdir()
        payloads={'RYUO Studio.exe':b'controlled launcher','runtime/python.exe':b'controlled private runtime','README.md':b'controlled instructions'}
        rows=[]
        for name,data in payloads.items():
            (bundle/name).write_bytes(data);rows.append(dict(path=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
        (bundle/'manifest.json').write_text(json.dumps(dict(product='RYUO Studio',version='0.7.2',files=rows)))
        (bundle/'game-statistics.json').write_text('unlisted personal state must never ship')
        linux=root/'linux.tar.gz';data=b'#!/bin/sh\nexit 0\n';name='start-studio'
        manifest=json.dumps(dict(product='RYUO Studio',version='0.7.2',files=[dict(path=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest())])).encode()
        with tarfile.open(linux,'w:gz') as archive:
            for path,raw in [(name,data),('manifest.json',manifest)]:
                item=tarfile.TarInfo('RYUO-Studio-0.7.2/'+path);item.size=len(raw);item.mode=0o755 if path==name else 0o644;archive.addfile(item,io.BytesIO(raw))
        return bundle,linux

    def run_release(self,bundle,linux,output):
        self.assertTrue(SCRIPT.exists(),'Verified release packager is missing')
        return subprocess.run([sys.executable,str(SCRIPT),'--windows-bundle',str(bundle),'--linux-archive',str(linux),'--output',str(output)],capture_output=True,text=True,timeout=15)

    def test_only_verified_payloads_ship_and_both_platform_hashes_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);bundle,linux=self.fixture(root);out=root/'release';result=self.run_release(bundle,linux,out)
            self.assertEqual(result.returncode,0,result.stderr)
            report=json.loads((out/'release.json').read_text());self.assertEqual(report['version'],'0.7.2')
            for item in report['artifacts']:
                self.assertEqual(hashlib.sha256((out/item['file']).read_bytes()).hexdigest(),item['sha256'])
            with zipfile.ZipFile(out/'RYUO-Studio-0.7.2-windows-x64.zip') as archive:
                self.assertEqual(archive.read('RYUO-Studio-0.7.2-windows/RYUO Studio.exe'),b'controlled launcher')
                self.assertFalse(any('game-statistics.json' in name for name in archive.namelist()))
                self.assertIn('RYUO-Studio-0.7.2-windows/SHA256SUMS.txt',archive.namelist())
            self.assertEqual((out/'RYUO-Studio-0.7.2-linux.tar.gz').read_bytes(),linux.read_bytes())

    def test_tampered_payload_is_rejected_before_a_release_is_published(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);bundle,linux=self.fixture(root);(bundle/'RYUO Studio.exe').write_bytes(b'tampered')
            result=self.run_release(bundle,linux,root/'release')
            self.assertNotEqual(result.returncode,0)
            self.assertFalse((root/'release/release.json').exists())
            self.assertFalse(list(root.glob('release/*.zip')))

    def test_linked_package_input_cannot_supply_payloads(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);bundle,linux=self.fixture(root);outside=root/'outside.exe';outside.write_bytes((bundle/'RYUO Studio.exe').read_bytes());(bundle/'RYUO Studio.exe').unlink()
            try:(bundle/'RYUO Studio.exe').symlink_to(outside)
            except OSError:self.skipTest('OS does not permit creation of test symlinks')
            result=self.run_release(bundle,linux,root/'release');self.assertNotEqual(result.returncode,0);self.assertFalse((root/'release/release.json').exists())

if __name__=='__main__':unittest.main()
