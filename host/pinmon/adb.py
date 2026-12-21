"""Bounded reconnection for the explicitly selected display's loopback mapping."""
import subprocess
import time


class AdbBridge:
    def __init__(self, executable, serial, port, runner=subprocess.run, clock=time.monotonic):
        self.executable, self.serial, self.port = executable, serial, port
        self.runner, self.clock = runner, clock
        self._next = 0
        self._backoff = 2
        self._state = "DISCONNECTED"

    def _command(self, *arguments):
        return self.runner([self.executable, "-s", self.serial, *arguments],
                           capture_output=True, text=True, timeout=2,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def poll(self):
        now = self.clock()
        if now < self._next:
            return self._state
        try:
            state = self._command("get-state")
            if state.returncode != 0 or state.stdout.strip() != "device":
                raise OSError("Selected cooler is offline")
            result = self._command("reverse", "--list")
            if result.returncode != 0:
                raise OSError("Cannot read USB mapping")
            wanted = f"tcp:{self.port}"
            mappings = [line.split() for line in result.stdout.splitlines()]
            matching = [parts for parts in mappings if len(parts) >= 3 and parts[-2] == wanted]
            if matching and any(parts[-1] != wanted for parts in matching):
                self._state = "PORT_IN_USE"
            else:
                if not matching and self._command("reverse", wanted, wanted).returncode != 0:
                    raise OSError("USB mapping failed")
                self._state = "READY"
            self._backoff = 2
            self._next = now + 2
        except (OSError, subprocess.SubprocessError):
            self._state = "DISCONNECTED"
            self._next = now + self._backoff
            self._backoff = min(10, self._backoff * 2)
        return self._state

    def run(self, stop):
        previous = None
        while not stop.is_set():
            state = self.poll()
            if state != previous:
                print(f"Display USB: {state}", flush=True)
                previous = state
            stop.wait(0.5)
