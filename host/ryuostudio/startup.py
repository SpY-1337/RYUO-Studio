"""Current-user Windows login registration for the native portable launcher."""
from pathlib import Path
import os,threading

class WindowsStartup:
    def __init__(self,launcher=None,registry_root=None):
        self.launcher=None if launcher is None else Path(launcher)
        self.supported=os.name=='nt' and self.launcher is not None
        self.lock=threading.RLock()
        self.run=(registry_root+r'\Run') if registry_root else r'Software\Microsoft\Windows\CurrentVersion\Run'
        self.approval=(registry_root+r'\StartupApproved') if registry_root else r'Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run'
        self.command=None
        if self.supported:
            value=str(self.launcher)
            if not self.launcher.is_absolute() or self.launcher.name.casefold()!='ryuo studio.exe' or any(c in value for c in ('"','\r','\n','\0')):raise ValueError('Use the native Studio launcher')
            self.launcher=self.launcher.resolve()
            self.command='"'+str(self.launcher)+'" --startup'
            if len(self.command)>260:raise ValueError('The Windows startup path is too long')
    def _read(self,key):
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,key) as handle:return winreg.QueryValueEx(handle,'RYUO Studio')
        except FileNotFoundError:return None
    def snapshot(self):
        with self.lock:
            if not self.supported:return dict(supported=False,enabled=False,status='UNSUPPORTED',message='Login startup is available in the native Windows app. Use your desktop startup settings on Linux.')
            import winreg
            try:
                value=self._read(self.run)
                if value is None:return dict(supported=True,enabled=False,status='DISABLED',message='Studio will start when you open it.')
                if value!=(self.command,winreg.REG_SZ):return dict(supported=True,enabled=False,status='CONFLICT',message='Another Studio startup entry was preserved. Manage it in Windows Startup Apps.')
                approval=self._read(self.approval)
                if approval is not None and (approval[1]!=winreg.REG_BINARY or len(approval[0])<4 or int.from_bytes(approval[0][:4],'little') not in (2,6)):
                    return dict(supported=True,enabled=False,status='BLOCKED',message='Windows has disabled this startup entry. Enable RYUO Studio in Windows Startup Apps.')
                return dict(supported=True,enabled=True,status='ENABLED',message='Studio starts minimized at your Windows login. Keep this portable folder in its current location.')
            except OSError:return dict(supported=True,enabled=False,status='ERROR',message='Windows startup settings could not be read.')
    def action(self,body):
        if type(body) is not dict or set(body)!={'enabled'} or type(body['enabled']) is not bool:raise ValueError('Choose whether Studio starts with Windows')
        with self.lock:
            state=self.snapshot()
            if not self.supported or state['status'] in ('CONFLICT','ERROR') or body['enabled'] and state['status']=='BLOCKED':raise ValueError(state['message'])
            import winreg
            if body['enabled']:
                if not self.launcher.is_file():raise ValueError('The native Studio launcher could not be found')
                with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,self.run,0,winreg.KEY_SET_VALUE) as key:winreg.SetValueEx(key,'RYUO Studio',0,winreg.REG_SZ,self.command)
            elif state['status']!='DISABLED':
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER,self.run,0,winreg.KEY_SET_VALUE) as key:winreg.DeleteValue(key,'RYUO Studio')
            result=self.snapshot()
            if result['enabled']!=body['enabled']:raise OSError('Windows did not confirm the startup change')
            return result
