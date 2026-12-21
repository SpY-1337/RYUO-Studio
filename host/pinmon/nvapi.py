"""Read the selected Astral's IT8915 through the existing NVIDIA driver.

Protocol reference: Timic3/astral-power-monitoring (public domain/Unlicense).
Only NVIDIA initialization, identification and I2C-read entry points are bound.
"""
import ctypes as ct
from datetime import datetime, timezone
import os
from pathlib import Path
import time


class AcquisitionError(RuntimeError):
    pass


class I2cInfoV3(ct.Structure):
    _fields_ = [("version", ct.c_uint32), ("displayMask", ct.c_uint32),
                ("isDdcPort", ct.c_uint8), ("deviceAddress", ct.c_uint8),
                ("registerAddress", ct.c_void_p), ("registerSize", ct.c_uint32),
                ("data", ct.c_void_p), ("readSize", ct.c_uint32),
                ("deprecatedSpeed", ct.c_uint32), ("speedKhz", ct.c_uint32),
                ("portId", ct.c_uint8), ("isPortIdSet", ct.c_uint32)]


def decode_pin_frame(raw: bytes) -> list[dict]:
    if len(raw) != 24:
        raise AcquisitionError(f"Expected 24 sensor bytes, received {len(raw)}")
    pins = []
    for pin in range(1, 7):
        offset = (6 - pin) * 4
        voltage_mv = int.from_bytes(raw[offset:offset + 2], "big")
        current_ma = int.from_bytes(raw[offset + 2:offset + 4], "big")
        if not 8000 <= voltage_mv <= 16000:
            raise AcquisitionError(f"Pin {pin}: sensor voltage outside decoder sanity range")
        pins.append({"pin": pin, "voltageV": voltage_mv / 1000,
                     "currentA": current_ma / 1000})
    return pins


def select_astral(cards: list[dict]) -> dict:
    matching = [card for card in cards if card["deviceId"] == 0x2B8510DE
                and card["subsystemId"] == 0x89E31043]
    if len(matching) != 1:
        raise AcquisitionError("Expected exactly one ASUS Astral RTX5090, subsystem 89E31043")
    return matching[0]


class AstralReader:
    def __init__(self):
        if os.name != "nt" or ct.sizeof(ct.c_void_p) != 8 or ct.sizeof(I2cInfoV3) != 64:
            raise AcquisitionError("64-bit Windows Python is required")
        self._library = ct.WinDLL(str(Path(os.environ["SystemRoot"]) / "System32" / "nvapi64.dll"))
        query = self._library.nvapi_QueryInterface
        query.argtypes = [ct.c_uint32]
        query.restype = ct.c_void_p

        def bind(identifier, *arguments):
            address = query(identifier)
            if not address:
                raise AcquisitionError(f"NVIDIA read API {identifier:08x} is unavailable")
            return ct.WINFUNCTYPE(ct.c_int, *arguments)(address)

        self._message = bind(0x6C2D048C, ct.c_int, ct.c_void_p)
        initialize = bind(0x0150E828)
        self._check(initialize(), "NvAPI_Initialize")
        self._unload = bind(0xD22BDD7E)
        enumerate_gpus = bind(0xE5AC921F, ct.c_void_p, ct.POINTER(ct.c_uint32))
        identify = bind(0x2DDFB66E, ct.c_void_p, ct.c_void_p, ct.c_void_p, ct.c_void_p, ct.c_void_p)
        full_name = bind(0xCEEE8E9F, ct.c_void_p, ct.c_void_p)
        handles = (ct.c_void_p * 64)()
        count = ct.c_uint32()
        self._check(enumerate_gpus(handles, ct.byref(count)), "NvAPI_EnumPhysicalGPUs")
        if count.value > 64:
            raise AcquisitionError("Invalid NVIDIA GPU count")
        cards = []
        for handle in handles[:count.value]:
            device, subsystem, revision, extended = [ct.c_uint32() for _ in range(4)]
            self._check(identify(handle, ct.byref(device), ct.byref(subsystem),
                                 ct.byref(revision), ct.byref(extended)), "GPU identity")
            name = ct.create_string_buffer(64)
            self._check(full_name(handle, name), "GPU name")
            cards.append({"handle": handle, "name": name.value.decode("utf-8", "replace"),
                          "deviceId": device.value, "subsystemId": subsystem.value})
        self._card = select_astral(cards)
        self._read = bind(0x4D7B0709, ct.c_void_p, ct.POINTER(I2cInfoV3), ct.c_void_p)

    def _check(self, status, operation):
        if status != 0:
            text = ct.create_string_buffer(64)
            self._message(status, text)
            raise AcquisitionError(f"{operation}: NVAPI {status}: {text.value.decode('ascii', 'replace')}")

    def read(self) -> dict:
        register = ct.c_uint8(0x80)
        data = (ct.c_uint8 * 24)()
        info = I2cInfoV3(version=(3 << 16) | ct.sizeof(I2cInfoV3), displayMask=0,
                          isDdcPort=0, deviceAddress=0x2B << 1,
                          registerAddress=ct.addressof(register), registerSize=1,
                          data=ct.addressof(data), readSize=24,
                          deprecatedSpeed=0xFFFF, speedKhz=4, portId=1, isPortIdSet=1)
        status = ct.c_uint32()
        self._check(self._read(self._card["handle"], ct.byref(info), ct.byref(status)), "Astral sensor read")
        raw = bytes(data)
        pins = decode_pin_frame(raw)
        return {"capturedAtMs": time.time_ns() // 1_000_000,
                "source": "NVIDIA NVAPI / Astral IT8915",
                "gpu": {key: value for key, value in self._card.items() if key != "handle"},
                "rawHex": raw.hex(), "pins": pins}

    def close(self):
        if self._unload is not None:
            self._unload()
            self._unload = None


if __name__ == "__main__":
    import argparse
    import json
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=1, choices=range(1, 11))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    reader = AstralReader()
    samples = []
    try:
        for index in range(args.samples):
            sample = reader.read()
            samples.append(sample)
            print(json.dumps(sample), flush=True)
            if index + 1 < args.samples:
                time.sleep(1)
    finally:
        reader.close()
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps({"recordedAtUtc": datetime.now(timezone.utc).isoformat(),
                                           "samples": samples}, indent=2) + "\n", encoding="utf-8")
