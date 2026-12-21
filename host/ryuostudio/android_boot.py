"""Read-only Android boot identity/readiness shared by selected-device controls."""
import math
import re
from typing import NamedTuple
from uuid import UUID

BOOT_STATE='cat /proc/sys/kernel/random/boot_id; cat /proc/uptime; getprop sys.boot_completed; am get-started-user-state 0'
IDENTITY='getprop ro.product.model; getprop ro.serialno'
SELECTED_STATE=IDENTITY+'; '+BOOT_STATE

class AndroidBoot(NamedTuple):
    identity:str
    uptime:float
    ready:bool

def selected_boot(output,serial,extra=0):
    rows=output.splitlines()
    if len(rows)!=6+extra or rows[:2]!=['cm16',serial]:raise ValueError('Selected device identity/state unavailable')
    return parse_boot('\n'.join(rows[2:6])),rows[6:]

def parse_boot(output):
    rows=output.splitlines()
    if len(rows)!=4 or len(rows[0])!=36:raise ValueError('Android boot state unavailable')
    identity=UUID(rows[0])
    if not identity.int or str(identity)!=rows[0]:raise ValueError('Invalid Android boot identity')
    times=rows[1].split()
    if len(times)!=2 or any(not re.fullmatch(r'[0-9]{1,12}(?:\.[0-9]{1,6})?',s) for s in times):raise ValueError('Invalid Android uptime')
    uptime=float(times[0])
    if not math.isfinite(uptime) or uptime>1e9:raise ValueError('Invalid Android uptime')
    if rows[2] not in ('','0','1') or rows[3] not in ('BOOTING','RUNNING_LOCKED','RUNNING_UNLOCKING','RUNNING_UNLOCKED','STOPPING','SHUTDOWN'):
        raise ValueError('Android boot readiness unavailable')
    return AndroidBoot(str(identity),uptime,rows[2]=='1' and rows[3]=='RUNNING_UNLOCKED')
