"""Portable entry point; the interface and bridge are shared with Windows."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
from ryuostudio.linux_launcher import main

if __name__=='__main__':raise SystemExit(main())
