from pathlib import Path
import sys

# Linux's standard Python -I excludes the script directory. Resolve the bundled
# host package explicitly, matching the Windows private runtime's fixed _pth.
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ryuostudio.__main__ import main

if __name__ == '__main__':
    main()
