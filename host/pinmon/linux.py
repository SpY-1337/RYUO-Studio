"""Native read-only Linux Astral sensor discovery and six-pin acquisition.

Protocol/ABI reference: ksokolowski/astral-hwmon (538e6dae), GPL-2.0-only.
This independently implemented userspace adapter does not include its driver.
Only the owner's proven 10de:2b85 / 1043:89e3 board is currently accepted.
"""
from pathlib import Path
import re
import shutil
import subprocess
import time

from .linux_i2c import SmbusBlockReader
from .nvapi import AcquisitionError, decode_pin_frame

IDENTITY = {'vendor':0x10de, 'device':0x2b85, 'subsystem_vendor':0x1043, 'subsystem_device':0x89e3}


def normalize_bdf(value):
    match = re.fullmatch(r'(?:0000)?([0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7])', value) if isinstance(value,str) else None
    return match[1].lower() if match else None


def resolve_bdf(gpu_id, *, runner=subprocess.run, smi=None):
    if not isinstance(gpu_id, str) or not re.fullmatch(r'[A-Za-z0-9:._-]{1,100}', gpu_id):
        raise AcquisitionError('Invalid NVIDIA device identifier')
    direct = normalize_bdf(gpu_id)
    if direct:
        return direct
    executable = smi or shutil.which('nvidia-smi')
    if not executable:
        raise AcquisitionError('nvidia-smi is needed to resolve the selected GPU to its PCI address')
    try:
        result = runner([executable, '--id='+gpu_id, '--query-gpu=pci.bus_id', '--format=csv,noheader,nounits'],
                        capture_output=True, text=True, timeout=1)
        rows = result.stdout.strip().splitlines()
        value = normalize_bdf(rows[0].strip()) if result.returncode == 0 and len(rows) == 1 else None
        if not value:
            raise AcquisitionError('Selected GPU did not resolve to exactly one PCI address')
        return value
    except (OSError, subprocess.SubprocessError) as error:
        raise AcquisitionError(f'Cannot identify the selected GPU: {error}') from error


def text(path, within=None):
    try:
        if within is not None and not path.resolve(strict=True).is_relative_to(within.resolve(strict=True)):
            raise AcquisitionError('Sensor path escapes the selected device')
        with path.open('r', encoding='ascii') as source:
            value = source.read(257)
        if len(value) > 256:
            raise AcquisitionError('Oversized sensor attribute')
        return value.strip()
    except (OSError, UnicodeError) as error:
        raise AcquisitionError(f'Sensor attribute unavailable: {path.name}: {error}') from error


class LinuxAstralReader:
    def __init__(self, gpu_id='0', *, root=Path('/'), runner=subprocess.run, smi=None,
                 transport_factory=SmbusBlockReader):
        self.root = Path(root).resolve()
        self.bdf = resolve_bdf(gpu_id, runner=runner, smi=smi)
        self.pci = self.root/'sys/bus/pci/devices'/self.bdf
        self.transport = None
        self.channels = None
        self.closed = False
        self._identity()
        # Search the selected PCI subtree only. rglob does not traverse symlinked
        # subsystem/driver trees, and each discovered path is rechecked below.
        names = list(self.pci.resolve().glob('**/hwmon*/name'))[:256]
        matches = [p.parent for p in names if p.resolve().is_relative_to(self.pci.resolve())
                   and text(p, self.pci) == 'astral12vhpwr']
        if matches:
            if len(matches) != 1 or not any(re.fullmatch(r'\d+-002b', p.name) for p in matches[0].parents if p != self.pci):
                raise AcquisitionError('Ambiguous Astral hwmon sensor identity')
            self.hwmon = matches[0].resolve()
            self.channels = self._channels()
            self.source = 'Linux hwmon / Astral IT8915'
            return
        adapters = []
        for name in list(self.pci.resolve().glob('**/i2c-*/name'))[:128]:
            if name.resolve().is_relative_to(self.pci.resolve()) and re.fullmatch(r'NVIDIA i2c adapter 1 at [0-9a-fA-F:.]+', text(name, self.pci)):
                adapters.append(name.parent)
        if len(adapters) != 1:
            raise AcquisitionError('Expected one NVIDIA i2c adapter 1 belonging to the selected GPU')
        adapter = adapters[0]
        bus = adapter.name.removeprefix('i2c-')
        if not bus.isdigit():
            raise AcquisitionError('Invalid selected I2C adapter number')
        if (adapter/f'{bus}-002b'/'driver').exists():
            raise AcquisitionError('Astral sensor is already bound to a kernel driver; expose its hwmon interface')
        # i2c-dev exports dev under i2c-dev/i2c-N on real systems; fixtures may
        # expose it directly. The major/minor check prevents node substitution.
        dev = adapter/'i2c-dev'/adapter.name/'dev'
        if not dev.exists():
            dev = adapter/'dev'
        value = text(dev, self.pci)
        if not re.fullmatch(r'\d+:\d+', value):
            raise AcquisitionError('Load i2c-dev to expose the selected sensor adapter')
        expected = tuple(int(v) for v in value.split(':'))
        self.transport = transport_factory(self.root/'dev'/adapter.name, expected_rdev=expected)
        self.source = 'Linux SMBus I2C block / Astral IT8915'

    def _identity(self):
        try:
            resolved = self.pci.resolve(strict=True)
            if not resolved.is_relative_to(self.root/'sys'):
                raise AcquisitionError('PCI device path escapes sysfs')
            valid = all(int(text(self.pci/key, self.pci), 16) == value for key, value in IDENTITY.items())
            valid = valid and int(text(self.pci/'class', self.pci), 16) >> 16 == 3
            if not valid:
                raise AcquisitionError('Selected GPU is not the supported Astral RTX 5090 (1043:89e3)')
        except (OSError, ValueError) as error:
            raise AcquisitionError(f'Selected GPU identity unavailable: {error}') from error

    def _channels(self):
        found = {}
        for path in list(self.hwmon.glob('*_label'))[:128]:
            match = re.fullmatch(r'12VHPWR Pin([1-6]) (Voltage|Current)', text(path, self.hwmon))
            if not match:
                continue
            key = (int(match[1]), match[2])
            if key in found:
                raise AcquisitionError('Duplicate Astral hwmon channel label')
            prefix = 'in' if match[2] == 'Voltage' else 'curr'
            if not re.fullmatch(prefix+r'\d+_label', path.name):
                raise AcquisitionError('Invalid Astral hwmon channel type')
            value_path = path.with_name(path.name.replace('_label','_input'))
            text(value_path, self.hwmon)
            found[key] = value_path
        keys = [(pin, kind) for pin in range(1,7) for kind in ('Voltage','Current')]
        if set(found) != set(keys):
            raise AcquisitionError('All six labelled current and voltage channels are required')
        return [found[key] for key in keys]

    def _hwmon_values(self):
        try:
            values = tuple(int(text(path, self.hwmon)) for path in self.channels)
            if any(not 8000 <= values[i] <= 16000 or not 0 <= values[i+1] <= 65535 for i in range(0,12,2)):
                raise ValueError('sensor value outside decoder sanity range')
            return values
        except ValueError as error:
            raise AcquisitionError(f'Invalid Astral hwmon frame: {error}') from error

    def read(self):
        if self.closed:
            raise AcquisitionError('Astral reader is closed')
        self._identity()
        if self.channels is not None:
            previous = self._hwmon_values()
            for _ in range(2):
                values = self._hwmon_values()
                if values == previous:
                    break
                previous = values
            else:
                raise AcquisitionError('Cannot obtain a coherent hwmon frame')
            # Use the same decoder/order/sanity checks as Windows.
            raw = b''.join(values[i].to_bytes(2,'big')+values[i+1].to_bytes(2,'big') for i in range(10,-1,-2))
        else:
            raw = self.transport.read()
        return {'capturedAtMs':time.time_ns()//1_000_000, 'source':self.source,
                'gpu':{'name':'ASUS ROG Astral RTX 5090', 'pciBusId':self.bdf,
                       'deviceId':0x2B8510DE, 'subsystemId':0x89E31043},
                'rawHex':raw.hex(), 'pins':decode_pin_frame(raw)}

    def close(self):
        self.closed = True
        if self.transport is not None:
            self.transport.close()
            self.transport = None

    def __enter__(self): return self
    def __exit__(self, *args): self.close()
