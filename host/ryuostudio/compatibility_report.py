"""Bounded read-only build inventory, separate from firmware authorization.

Only structured model/build/geometry fields are exported. Raw output, errors,
serials, tool paths, profile data and host identifiers never enter this schema.
"""
from datetime import datetime
import sys
import re
import subprocess

FORMAT='ryuo-compatibility-report'
STUDIO_VERSION='0.8.1'
IDENTITY_QUERY='getprop ro.product.model; getprop ro.build.display.id; getprop ro.build.fingerprint; getprop sys.boot_completed'
GEOMETRY_QUERY='blockdev --getsize64 /dev/block/mapper/product; blockdev --getsize64 /dev/block/by-name/super'
FIELDS=frozenset(('format','schemaVersion','studioVersion','platform','androidModel','asusFirmwareVersion',
    'firmwareBuildTimestamp','buildIdentity','androidBoot','productBytes','superBytes','geometry',
    'assessment','firmwareImageVerification','recoveryVerification','installationAuthorized','personalDetailsIncluded'))
ENUMS={
    'platform':{'windows','linux','other'},
    'androidModel':{'cm16','unrecognized','unavailable'},
    'buildIdentity':{'reviewed','different','unavailable'},
    'androidBoot':{'ready','not_ready','unavailable'},
    'geometry':{'reviewed','different','unavailable'},
    'assessment':{'reviewed_identity_only','unverified_firmware','unverified_geometry','unrecognized_model','android_not_ready','unavailable'},
}
MESSAGES={
    'reviewed_identity_only':'Reviewed build identity detected. Full image, backup and recovery checks are still required; this report does not authorize installation.',
    'unverified_firmware':'Unverified ASUS firmware. Recovery and installation remain blocked until the exact base is separately verified.',
    'unverified_geometry':'Partition geometry is different or unavailable. Installation remains blocked.',
    'unrecognized_model':'The selected device is not the reviewed cm16 cooler. Installation remains blocked.',
    'android_not_ready':'Android is not ready. No recovery or firmware write was attempted.',
    'unavailable':'Read-only identification was incomplete. Check the selected cooler and connection; no device output or error text is included.',
}


def version(value):
    return value if type(value) is str and re.fullmatch(r'V[0-9]{1,2}(?:\.[0-9]{1,2}){1,3}',value) else None


def build_timestamp(value):
    if type(value) is not str or len(value)>2048:return None
    match=re.search(r'(?:^|[/\.])([0-9]{8}\.[0-9]{6})(?=[:/]|$)',value)
    if match:
        try:
            date=datetime.strptime(match[1],'%Y%m%d.%H%M%S')
            if 2020<=date.year<=2099:return match[1]
        except ValueError:pass
    return None


def size(value,maximum):
    if type(value) is str and re.fullmatch(r'[0-9]{1,11}',value):
        result=int(value)
        if 512<=result<=maximum and result%512==0:return result
    return None


def validate_report(report):
    """Reject additions rather than letting a future raw field enter an export."""
    valid=type(report) is dict and set(report)==FIELDS
    if valid:
        valid=(report['format']==FORMAT and type(report['schemaVersion']) is int and report['schemaVersion']==1
            and type(report['studioVersion']) is str and re.fullmatch(r'[0-9]{1,2}\.[0-9]{1,2}\.[0-9]{1,2}',report['studioVersion']) is not None
            and report['installationAuthorized'] is False and report['personalDetailsIncluded'] is False
            and report['firmwareImageVerification']=='not_run' and report['recoveryVerification']=='not_run'
            and all(type(report[k]) is str and report[k] in values for k,values in ENUMS.items())
            and (report['asusFirmwareVersion'] is None or version(report['asusFirmwareVersion'])==report['asusFirmwareVersion'])
            and (report['firmwareBuildTimestamp'] is None or build_timestamp(report['firmwareBuildTimestamp'])==report['firmwareBuildTimestamp'])
            and all(v is None or type(v) is int and 512<=v<=maximum and v%512==0
                for v,maximum in ((report['productBytes'],8*1024**3),(report['superBytes'],64*1024**3))))
    if not valid:raise ValueError('Unexpected compatibility report format; collect a new report before exporting')
    return dict(report)


def collect_report(transport,reviewed,cancel=None,platform=None):
    """Two fixed ADB reads at most. No serial query, files, fastboot or reboot."""
    result=dict(format=FORMAT,schemaVersion=1,studioVersion=STUDIO_VERSION,
        platform=platform if platform in ENUMS['platform'] else 'windows' if sys.platform=='win32' else 'linux' if sys.platform.startswith('linux') else 'other',
        androidModel='unavailable',asusFirmwareVersion=None,firmwareBuildTimestamp=None,
        buildIdentity='unavailable',androidBoot='unavailable',productBytes=None,superBytes=None,
        geometry='unavailable',assessment='unavailable',firmwareImageVerification='not_run',
        recoveryVerification='not_run',installationAuthorized=False,personalDetailsIncluded=False)
    def stopped():
        if cancel is not None and cancel.is_set():raise ValueError('Read-only report cancelled; no recovery or firmware write was attempted')
    stopped()
    try:
        raw=transport.adb(['shell',IDENTITY_QUERY],timeout=5)
        if type(raw) is not str or len(raw)>8192:return validate_report(result)
        rows=raw.strip().splitlines()
        if len(rows)!=4:return validate_report(result)
        model,label,fingerprint,boot=rows
        result.update(androidModel='cm16' if model=='cm16' else 'unrecognized')
        if model!='cm16':
            result['assessment']='unrecognized_model';return validate_report(result)
        result.update(asusFirmwareVersion=version(label),firmwareBuildTimestamp=build_timestamp(fingerprint),
            buildIdentity='reviewed' if label=='V1.0.11' and fingerprint==reviewed.fingerprint else 'different',
            androidBoot='ready' if boot=='1' else 'not_ready')
        if boot!='1':
            result['assessment']='android_not_ready';return validate_report(result)
    except (OSError,ValueError,subprocess.SubprocessError):
        return validate_report(result)
    stopped()
    try:
        raw=transport.adb(['shell',GEOMETRY_QUERY],timeout=5)
        rows=raw.strip().splitlines() if type(raw) is str and len(raw)<=128 else []
        if len(rows)==2:
            product,super_size=size(rows[0],8*1024**3),size(rows[1],64*1024**3)
            result.update(productBytes=product,superBytes=super_size)
            if product is not None and super_size is not None:
                result['geometry']='reviewed' if (product,super_size)==(reviewed.image_bytes,reviewed.super_bytes) else 'different'
    except (OSError,ValueError,subprocess.SubprocessError):pass
    stopped()
    result['assessment']='unverified_firmware' if result['buildIdentity']!='reviewed' else 'unverified_geometry' if result['geometry']!='reviewed' else 'reviewed_identity_only'
    return validate_report(result)
