"""Conventional sensors through nvidia-smi and read-only NVML fan queries."""
import csv
import ctypes as ct
import io
import math
import os
from pathlib import Path
import subprocess

from .nvapi import AcquisitionError


def _number(text):
    try:
        value = float(text.strip())
        return value if math.isfinite(value) else None
    except ValueError:
        return None


def parse_smi_csv(text):
    try:
        rows = list(csv.reader(io.StringIO(text), skipinitialspace=True))
    except csv.Error as error:
        raise AcquisitionError(f"Malformed NVIDIA sensor response: {error}") from error
    for row in rows:
        if len(row) != 8:
            continue
        try:
            matches = int(row[0], 16) == 0x89E31043
        except ValueError:
            continue
        if matches:
            return {"pciBusId": row[1].strip(), "name": row[2].strip(),
                    "temperatureC": _number(row[3]), "memoryTemperatureC": _number(row[4]),
                    "hotspotTemperatureC": None, "powerW": _number(row[5]),
                    "fanPercent": _number(row[6]), "utilizationPercent": _number(row[7])}
    raise AcquisitionError("nvidia-smi did not return the selected Astral")


def query_smi(runner=subprocess.run):
    fields = "pci.sub_device_id,pci.bus_id,name,temperature.gpu,temperature.memory,power.draw,fan.speed,utilization.gpu"
    command = [str(Path(os.environ["SystemRoot"]) / "System32" / "nvidia-smi.exe"),
               f"--query-gpu={fields}", "--format=csv,noheader,nounits"]
    try:
        result = runner(command, capture_output=True, text=True, timeout=1,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError, UnicodeError) as error:
        raise AcquisitionError(f"nvidia-smi query failed: {error}") from error
    if result.returncode != 0:
        raise AcquisitionError("nvidia-smi could not query conventional GPU sensors")
    return result.stdout


class FanSpeedInfo(ct.Structure):
    _fields_ = [("version", ct.c_uint32), ("fan", ct.c_uint32), ("speed", ct.c_uint32)]


class ConventionalGpu:
    def __init__(self):
        self._nvml = None
        self._device = ct.c_void_p()
        self._bus = None
        try:
            self._nvml = ct.WinDLL(str(Path(os.environ["SystemRoot"]) / "System32" / "nvml.dll"))
            self._nvml.nvmlInit_v2.restype = ct.c_int
            if self._nvml.nvmlInit_v2() != 0:
                self._nvml = None
            else:
                self._nvml.nvmlDeviceGetHandleByPciBusId_v2.argtypes = [ct.c_char_p, ct.POINTER(ct.c_void_p)]
                self._nvml.nvmlDeviceGetNumFans.argtypes = [ct.c_void_p, ct.POINTER(ct.c_uint32)]
                self._nvml.nvmlDeviceGetFanSpeed_v2.argtypes = [ct.c_void_p, ct.c_uint32, ct.POINTER(ct.c_uint32)]
                self._nvml.nvmlDeviceGetFanSpeedRPM.argtypes = [ct.c_void_p, ct.POINTER(FanSpeedInfo)]
        except (OSError, AttributeError):
            self._nvml = None

    def read(self):
        data = parse_smi_csv(query_smi())
        data["fans"] = self._fans(data["pciBusId"])
        return data

    def _fans(self, bus):
        if self._nvml is None:
            return []
        if self._bus != bus:
            if self._nvml.nvmlDeviceGetHandleByPciBusId_v2(bus.encode("ascii"), ct.byref(self._device)) != 0:
                return []
            self._bus = bus
        count = ct.c_uint32()
        if self._nvml.nvmlDeviceGetNumFans(self._device, ct.byref(count)) != 0 or count.value > 16:
            return []
        fans = []
        for index in range(count.value):
            percentage = ct.c_uint32()
            rpm = FanSpeedInfo(version=(1 << 24) | ct.sizeof(FanSpeedInfo), fan=index)
            rpm_ok = self._nvml.nvmlDeviceGetFanSpeedRPM(self._device, ct.byref(rpm)) == 0
            pct_ok = self._nvml.nvmlDeviceGetFanSpeed_v2(self._device, index, ct.byref(percentage)) == 0
            fans.append({"fan": index + 1, "rpm": rpm.speed if rpm_ok else None,
                         "percent": percentage.value if pct_ok else None})
        return fans

    def close(self):
        if self._nvml is not None:
            self._nvml.nvmlShutdown()
            self._nvml = None
