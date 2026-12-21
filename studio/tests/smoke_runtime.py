"""Run with the bundled Python, isolated and without bytecode writes."""
from pathlib import Path
import sys
import ctypes
import ssl
import ryuostudio
import pinmon

bundle=Path(sys.executable).resolve().parent.parent
assert sys.flags.isolated and sys.flags.dont_write_bytecode
assert Path(ryuostudio.__file__).resolve().is_relative_to(bundle/'host')
assert Path(pinmon.__file__).resolve().is_relative_to(bundle/'host')
assert 'site' not in sys.modules
print('Private runtime isolation and imports passed')
