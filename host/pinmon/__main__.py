import argparse
import json
import math
import os
from pathlib import Path
import shutil
import sys
import threading
import time
import uuid

from .adb import AdbBridge
from .gpu import ConventionalGpu
from .monitor import ImbalanceTracker, SnapshotStore
from .nvapi import AcquisitionError, AstralReader
from .server import create_server
from .peaks import PeakArchive,SessionPeaks,default_path


def collect(reader, conventional, tracker, peaks, clock=time.monotonic, history=None):
    captured_monotonic = clock()
    sample = reader.read()
    sample["_capturedMonotonic"] = captured_monotonic
    errors = []
    try:
        optional = conventional.read()
        oldest = optional.pop('_capturedMonotonic', None)
        diagnostic = optional.pop('_conventional', None)
        sample["gpu"].update(optional)
        if oldest is not None:sample['_capturedMonotonic']=min(captured_monotonic,oldest)
        if diagnostic is not None:
            sample['conventional']=diagnostic
            if diagnostic['status']!='LIVE':errors.append('Conventional GPU readings '+diagnostic['status'].lower())
    except (AcquisitionError, OSError, TimeoutError) as error:
        errors.append(f"Conventional GPU readings unavailable: {error}")
    fresh = clock() - captured_monotonic <= 3
    if isinstance(peaks,SessionPeaks) and peaks.select(sample['gpu']):tracker.invalidate()
    if fresh:
        sample["imbalance"] = tracker.update(sample["pins"], captured_monotonic)
    else:
        tracker.invalidate()
        sample["imbalance"] = {"state": "UNAVAILABLE"}
    for pin in sample["pins"]:
        index = pin["pin"] - 1
        if fresh:
            peaks[index] = max(peaks[index], pin["currentA"])
        pin["peakA"] = peaks[index]
    sample["diagnosticConfig"] = {"minimumMeanA": tracker.minimum_mean_a,
                                  "deviationPct": tracker.deviation_pct,
                                  "spreadA": tracker.spread_a,
                                  "persistSeconds": tracker.persist_s}
    sample["connectorPowerW"] = sum(p["voltageV"] * p["currentA"] for p in sample["pins"])
    sample["errors"] = errors
    if history is not None:history.annotate(sample,fresh=fresh)
    return sample


def sample_once(store, tracker, peaks, reader, conventional, reader_factory=AstralReader, history=None):
    try:
        reader = reader or reader_factory()
        store.publish(collect(reader, conventional, tracker, peaks, history=history))
        return reader
    except Exception as error:
        store.fail(f"{type(error).__name__}: {error}")
        tracker.invalidate()
        if reader is not None:
            try:
                reader.close()
            except Exception:
                pass
        print(f"Sensor acquisition failed: {type(error).__name__}: {error}", flush=True)
        return None


def main():
    parser = argparse.ArgumentParser(description="Read-only Astral current monitor for the Ryuo display")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--log", type=Path)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--serial", help="Exact cooler ADB serial for USB reconnection")
    parser.add_argument("--adb", default=shutil.which("adb"))
    parser.add_argument("--session-id", default=str(uuid.uuid4()))
    parser.add_argument("--parent-pipe", action="store_true")
    parser.add_argument("--history", type=Path, default=default_path(), help="Durable historical peak archive")
    parser.add_argument("--minimum-mean-a", type=float, default=1.0)
    parser.add_argument("--deviation-pct", type=float, default=20.0)
    parser.add_argument("--spread-a", type=float, default=0.5)
    parser.add_argument("--persist-s", type=float, default=3.0)
    parser.add_argument("--clear-s", type=float, default=5.0)
    args = parser.parse_args()
    options = [args.minimum_mean_a, args.deviation_pct, args.spread_a, args.persist_s, args.clear_s]
    if not all(math.isfinite(value) and value > 0 for value in options):
        parser.error("Diagnostic thresholds must be positive finite numbers")
    if not 1 <= args.port <= 65535:
        parser.error("Invalid TCP port")
    tracker = ImbalanceTracker(*options)
    store = SnapshotStore(identity={"collectorPid": os.getpid(), "sessionId": args.session_id})
    stop = threading.Event()
    peaks = SessionPeaks()
    history = PeakArchive(args.history)
    # Bind before opening hardware so competing starts cannot create two readers.
    server = None if args.once else create_server(store, args.port)
    reader = None
    # Optional driver/process latency must not hold the only physical pin loop.
    # The one-shot diagnostic retains its original synchronous age semantics.
    from .conventional_cache import ConventionalCache
    conventional = ConventionalGpu() if args.once else ConventionalCache(ConventionalGpu)
    if args.once:
        try:
            reader = AstralReader()
            store.publish(collect(reader, conventional, tracker, peaks, history=history))
            print(json.dumps(store.snapshot(), allow_nan=False))
        finally:
            history.close()
            conventional.close()
            if reader is not None:reader.close()
        return
    if args.log:
        args.log.parent.mkdir(parents=True, exist_ok=True)

    def run():
        nonlocal reader
        while not stop.is_set():
            start = time.monotonic()
            reader = sample_once(store, tracker, peaks, reader, conventional, history=history)
            if args.log:
                try:
                    if args.log.exists() and args.log.stat().st_size > 10 * 1024 * 1024:
                        args.log.replace(args.log.with_suffix(".previous.jsonl"))
                    with args.log.open("a", encoding="utf-8") as log:
                        log.write(json.dumps(store.snapshot(), allow_nan=False) + "\n")
                except OSError as error:
                    print(f"Telemetry log unavailable: {error}", flush=True)
            stop.wait(max(0.05, 1.0 - (time.monotonic() - start)))

    worker = threading.Thread(target=run, daemon=True)
    bridge = AdbBridge(args.adb, args.serial, args.port) if args.serial and args.adb else None
    bridge_worker = threading.Thread(target=bridge.run, args=(stop,), daemon=True) if bridge else None
    worker.start()
    if args.parent_pipe:
        def parent_watch():
            try:
                while sys.stdin.buffer.read(1):pass
            finally:stop.set();server.shutdown()
        threading.Thread(target=parent_watch,daemon=True).start()
    if bridge_worker:
        bridge_worker.start()
    print(f"Ryuo pin monitor: http://127.0.0.1:{args.port}/api/snapshot", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        worker.join(timeout=5)
        history.close()
        if bridge_worker:
            bridge_worker.join(timeout=5)
        server.server_close()
        conventional.close()
        if not worker.is_alive():
            if reader is not None:reader.close()


if __name__ == "__main__":
    main()
