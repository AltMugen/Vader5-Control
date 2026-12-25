"""One-shot restart of the bundled Windows app through the OS UAC prompt.

The handoff contains selection data only: never device identity, a dry-run
token, a completion marker, a write/backup command or an executable path.
"""
from pathlib import Path
import json
import os
import re
import secrets
import sys
import time

TOKEN = re.compile(r'[0-9a-f]{32}\Z')
MAX_TICKET = 65536
MAX_AGE = 900
MODES = ('automatic','manual','backup')


def trusted_launcher(root=None, executable=None):
    if sys.platform != 'win32' and root is None:
        return None
    root=Path(root or Path(__file__).resolve().parents[2]).resolve()
    exe=Path(executable or sys.executable).resolve()
    launcher=root/'Vader5-Control.exe'
    try:
        if (root/'BUILD-COMMIT').is_file() and launcher.is_file() and not launcher.is_symlink() and exe==(root/'runtime'/'python.exe').resolve():
            return launcher
    except OSError:
        pass
    return None


def ticket_path(config, token):
    if not isinstance(token,str) or not TOKEN.fullmatch(token):
        raise ValueError('Invalid restart token')
    return Path(config)/('admin-restart-'+token+'.json')


def parse_args(args):
    if len(args)!=3 or args[0]!='--elevated-restart' or not re.fullmatch(r'[1-9][0-9]{0,9}',args[1]) or not TOKEN.fullmatch(args[2]):
        raise ValueError('Invalid elevated restart arguments')
    pid=int(args[1])
    if not 0<pid<=0xffffffff:raise ValueError('Invalid restart PID')
    return pid,args[2]


def create_ticket(config,mode,files,backup_loader=''):
    if mode not in MODES:raise ValueError('Invalid restart mode')
    token=secrets.token_hex(16);path=ticket_path(config,token)
    value={'schema':1,'pid':os.getpid(),'created':time.time(),'mode':mode,'files':list(files),'backupLoader':backup_loader}
    raw=json.dumps(value,ensure_ascii=False).encode('utf-8')
    if len(raw)>MAX_TICKET:raise ValueError('Restart selection too large')
    Path(config).mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,'O_BINARY',0),0o600)
    with os.fdopen(fd,'wb') as stream:stream.write(raw)
    return path,token


def read_ticket(config,pid,token):
    path=ticket_path(config,token)
    if path.is_symlink() or not path.is_file():raise ValueError('Restart ticket missing')
    with path.open('rb') as stream:raw=stream.read(MAX_TICKET+1)
    if len(raw)>MAX_TICKET:raise ValueError('Restart ticket too large')
    obj=json.loads(raw)
    if not isinstance(obj,dict) or set(obj)!={'schema','pid','created','mode','files','backupLoader'} or obj['schema']!=1 or obj['pid']!=pid or obj['mode'] not in MODES:
        raise ValueError('Invalid restart ticket')
    if not isinstance(obj['created'],(int,float)) or not 0<=time.time()-obj['created']<=MAX_AGE:
        raise ValueError('Restart ticket expired')
    if not isinstance(obj['files'],list) or len(obj['files'])>6 or not all(isinstance(p,str) and 0<len(p)<=4096 and Path(p).is_absolute() for p in obj['files']):
        raise ValueError('Invalid restart files')
    if not isinstance(obj['backupLoader'],str) or (obj['backupLoader'] and not Path(obj['backupLoader']).is_absolute()):
        raise ValueError('Invalid backup loader')
    return obj


def wait_for_pid(pid,timeout_ms=15000):
    """Wait for the actual old Python process, not its GUI launcher."""
    import ctypes
    from ctypes import wintypes
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    kernel.OpenProcess.restype=wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD]
    kernel.WaitForSingleObject.restype=wintypes.DWORD
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    handle=kernel.OpenProcess(0x00100000,False,pid)
    if not handle:return ctypes.get_last_error()==87
    try:return kernel.WaitForSingleObject(handle,timeout_ms)==0
    finally:kernel.CloseHandle(handle)


def runas(launcher,pid,token):
    """Return False on UAC cancellation; never invoke a shell or accept UAC."""
    import ctypes
    from ctypes import wintypes
    class ShellExecuteInfo(ctypes.Structure):
        _fields_=[('cbSize',wintypes.DWORD),('fMask',wintypes.ULONG),('hwnd',wintypes.HWND),('lpVerb',wintypes.LPCWSTR),('lpFile',wintypes.LPCWSTR),('lpParameters',wintypes.LPCWSTR),('lpDirectory',wintypes.LPCWSTR),('nShow',ctypes.c_int),('hInstApp',wintypes.HINSTANCE),('lpIDList',ctypes.c_void_p),('lpClass',wintypes.LPCWSTR),('hkeyClass',wintypes.HKEY),('dwHotKey',wintypes.DWORD),('hIcon',wintypes.HANDLE),('hProcess',wintypes.HANDLE)]
    parse_args(['--elevated-restart',str(pid),token])
    info=ShellExecuteInfo();info.cbSize=ctypes.sizeof(info);info.fMask=0x40
    info.lpVerb='runas';info.lpFile=str(launcher);info.lpParameters=f'--elevated-restart {pid} {token}';info.lpDirectory=str(launcher.parent);info.nShow=1
    shell=ctypes.WinDLL('shell32',use_last_error=True)
    shell.ShellExecuteExW.argtypes=[ctypes.POINTER(ShellExecuteInfo)]
    shell.ShellExecuteExW.restype=wintypes.BOOL
    if not shell.ShellExecuteExW(ctypes.byref(info)):
        error=ctypes.get_last_error()
        if error==1223:return False
        raise ctypes.WinError(error)
    if not info.hProcess:
        raise OSError('UAC launch did not return a process handle')
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    kernel.CloseHandle(info.hProcess)
    return True


def request_restart(config,launcher,mode,files,backup_loader='',*,launch=runas):
    path,token=create_ticket(config,mode,files,backup_loader)
    try:
        if launch(launcher,os.getpid(),token):return True
    except Exception:
        path.unlink(missing_ok=True)
        raise
    path.unlink(missing_ok=True)
    return False
