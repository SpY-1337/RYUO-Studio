"""Real OS scans must not retain allocations on every one-second game scan."""
import gc
import os
from pathlib import Path
import sys
import tracemalloc
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'host'))
from ryuostudio.games import windows_process_names


@unittest.skipUnless(os.name == 'nt', 'Uses the actual Windows process snapshot API')
class WindowsProcessMemoryTests(unittest.TestCase):
    def test_repeated_game_detection_has_bounded_retained_memory(self):
        for _ in range(5):
            windows_process_names()
        gc.collect()
        tracemalloc.start()
        try:
            before = tracemalloc.get_traced_memory()[0]
            for _ in range(100):
                names = windows_process_names()
            gc.collect()
            retained = tracemalloc.get_traced_memory()[0] - before
            self.assertIn(Path(sys.executable).name.casefold(), {name.casefold() for name in names})
            self.assertLess(retained, 128 * 1024, f'100 real game process scans retained {retained} bytes after GC')
        finally:
            tracemalloc.stop()
