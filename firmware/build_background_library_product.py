"""Offline v11 receiver using Android's flat app layout to preserve product geometry."""
import argparse
import json
from pathlib import Path
try:
    from . import build_product as builder
except ImportError:
    import build_product as builder

APK_SHA256 = 'f51411f406d38fabe7991ce7e259a3d01e6454c4fcf20362794b40b818e826bf'
APK_BYTES = 57861

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stock', type=Path)
    parser.add_argument('apk', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    builder.validate_file(args.apk, APK_SHA256)
    if args.apk.stat().st_size != APK_BYTES:
        raise builder.BuildError('Reviewed v11 APK size differs')
    builder.APK_HASH, builder.APK_BYTES = APK_SHA256, APK_BYTES
    report = builder.build_candidate(args.stock, args.apk, args.output,
                                     allow_full_readonly=True, flat_app=True)
    print(json.dumps({key: report[key] for key in ('candidate', 'preservation', 'freeSpace', 'appPath')}, indent=2))

if __name__ == '__main__':
    main()
