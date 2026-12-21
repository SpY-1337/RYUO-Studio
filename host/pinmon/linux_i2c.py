"""One fixed read-only IT8915 transaction using Linux's SMBus-I2C block ABI.

The NVIDIA adapter requires SMBus I2C block reads (not I2C_RDWR). No forced
slave selection, bus scans, register writes or adapter settings are exposed.
"""
import ctypes as ct
import os
from pathlib import Path
import stat

from .nvapi import AcquisitionError

I2C_SLAVE = 0x0703
I2C_FUNCS = 0x0705
I2C_SMBUS = 0x0720
I2C_FUNC_SMBUS_READ_I2C_BLOCK = 0x04000000


class SmbusData(ct.Union):
    _fields_ = [('byte', ct.c_uint8), ('word', ct.c_uint16), ('block', ct.c_uint8 * 34)]


class SmbusIoctl(ct.Structure):
    _fields_ = [('read_write', ct.c_uint8), ('command', ct.c_uint8),
                ('size', ct.c_uint32), ('data', ct.POINTER(SmbusData))]


class SmbusBlockReader:
    def __init__(self, path: Path, *, expected_rdev=None, ioctl=None):
        self.fd = None
        try:
            self.fd = os.open(path, os.O_RDWR | getattr(os, 'O_CLOEXEC', 0) | getattr(os, 'O_NOFOLLOW', 0))
            device = os.fstat(self.fd)
            if not stat.S_ISCHR(device.st_mode):
                raise AcquisitionError('Selected I2C node is not a character device')
            if expected_rdev is not None and (os.major(device.st_rdev), os.minor(device.st_rdev)) != expected_rdev:
                raise AcquisitionError('I2C device identity changed during open')
            if ioctl is None:
                self._libc = ct.CDLL(None, use_errno=True)
                self._libc.ioctl.restype = ct.c_int
                ioctl = self._libc.ioctl
            self._ioctl = ioctl
            functionality = ct.c_ulong()
            self._call(I2C_FUNCS, ct.byref(functionality))
            if not functionality.value & I2C_FUNC_SMBUS_READ_I2C_BLOCK:
                raise AcquisitionError('Adapter does not support SMBus I2C block reads')
            self._call(I2C_SLAVE, 0x2b)  # Never I2C_SLAVE_FORCE; an existing driver wins.
        except (OSError, AcquisitionError) as error:
            self.close()
            raise AcquisitionError(f'Cannot open the selected Astral I2C sensor: {error}') from error

    def _call(self, operation, argument):
        if self._ioctl(self.fd, operation, argument) < 0:
            code = ct.get_errno()
            raise OSError(code, os.strerror(code))

    def read(self):
        if self.fd is None:
            raise AcquisitionError('I2C reader is closed')
        try:
            data = SmbusData()
            data.block[0] = 24
            request = SmbusIoctl(read_write=1, command=0x80, size=8, data=ct.pointer(data))
            self._call(I2C_SMBUS, ct.byref(request))
            if data.block[0] != 24:
                raise AcquisitionError(f'Expected 24 sensor bytes, received {data.block[0]}')
            return bytes(data.block[1:25])
        except (OSError, AcquisitionError) as error:
            self.close()
            raise AcquisitionError(f'Astral SMBus read failed: {error}') from error

    def close(self):
        if self.fd is not None:
            fd, self.fd = self.fd, None
            os.close(fd)
