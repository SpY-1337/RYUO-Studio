"""Package only the reversible changes to the independently audited v11 product."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
from ryuostudio.firmware import RELEASE,sha_file
from ryuostudio.product_patch import make_patch,apply_patch

APK_SHA256='f51411f406d38fabe7991ce7e259a3d01e6454c4fcf20362794b40b818e826bf'

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('stock','custom','apk','output'):parser.add_argument(name,type=Path)
    args=parser.parse_args()
    for path,digest in ((args.stock,RELEASE.stock_hash),(args.custom,RELEASE.custom_hash),(args.apk,APK_SHA256)):
        if path.is_symlink() or sha_file(path)!=digest:raise ValueError('Input differs from the independently reviewed release')
    if args.output.exists() or args.output.is_symlink():raise ValueError('Use a new, empty output path')
    stock=args.stock.read_bytes();custom=args.custom.read_bytes();delta=make_patch(stock,custom)
    assert apply_patch(stock,delta)==custom and apply_patch(custom,delta)==stock
    args.output.mkdir(parents=True)
    (args.output/'dashboard.product.patch').write_bytes(delta);shutil.copyfile(args.apk,args.output/'dashboard.apk')
    files=[dict(file=p.name,bytes=p.stat().st_size,sha256=sha_file(p)) for p in sorted(args.output.iterdir())]
    record=dict(format='ryuo-firmware-delta',version=1,receiverVersion='0.11.0',model='ASUS ROG RYUO IV SLC 360 ARGB',testedAsusVersion='V1.0.11',testedBuild='20261114.100507',stockProductSha256=RELEASE.stock_hash,customProductSha256=RELEASE.custom_hash,productBytes=RELEASE.image_bytes,files=files,vendorFullFirmwareIncluded=False,privateSigningKeyIncluded=False)
    (args.output/'manifest.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(record,indent=2))
if __name__=='__main__':main()
