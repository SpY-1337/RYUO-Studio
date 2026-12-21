import importlib
import json
from pathlib import Path
import sys
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "host"))


class ServerTests(unittest.TestCase):
    def test_loopback_endpoint_returns_explicit_waiting_json_without_cache(self):
        try:
            module = importlib.import_module("pinmon.server")
            monitor = importlib.import_module("pinmon.monitor")
        except ImportError:
            self.fail("The local telemetry endpoint is not implemented")
        server = module.create_server(monitor.SnapshotStore(), port=0)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            self.assertEqual(server.server_address[0], "127.0.0.1")
            root = f"http://127.0.0.1:{server.server_address[1]}"
            with urlopen(root + "/api/snapshot", timeout=2) as response:
                data = json.load(response)
                self.assertEqual(data["schemaVersion"], 1)
                self.assertEqual(data["status"], "WAITING")
                self.assertFalse(data["pinSourceOk"])
                self.assertEqual(data["pins"], [])
                self.assertIn("no-store", response.headers["Cache-Control"])
            with self.assertRaises(HTTPError) as error:
                urlopen(root + "/host-files", timeout=2)
            self.assertEqual(error.exception.code, 404)
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
