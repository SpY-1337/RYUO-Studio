from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pinmon.linux_collector import main

if __name__=='__main__':raise SystemExit(main())
