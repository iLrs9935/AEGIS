# functions/func_system.py
import base64
import os
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

SAFE_POWER_MODE = False

try:
    from functions.func_actions import stop_event
except ImportError:
    stop_event = None


def execute_sleep(duration: float) -> bool:
    """
    [HAL] 线程挂起与时间线停滞 (已改造为可中断休眠)
    """
    try:
        if stop_event:
            is_interrupted = stop_event.wait(timeout=duration)
            if is_interrupted:
                print("🛑 沉睡被人工介入强制中断！")
                return False
        else:
            time.sleep(duration)
        return True
    except Exception as e:
        print(f"等待执行异常: {e}")
        return False


def _power_log_path() -> Path:
    base = Path(sys.executable).parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parents[1]
    directory = base / 'logs'
    try:
        directory.mkdir(parents=True, exist_ok=True)
        with (directory / 'power-helper.log').open('a', encoding='utf-8'):
            pass
    except OSError:
        directory = Path(tempfile.gettempdir()) / 'AEGIS' / 'logs'
        directory.mkdir(parents=True, exist_ok=True)
    return directory / 'power-helper.log'


def _start_hibernate_after_exit(executable: str, log_path: Path) -> bool:
    """Acknowledge a hidden helper holding our process handle before exiting.

    It only issues /h AFTER this process exits, and disarms if we stay alive
    for a minute. PowerShell survives closing the Python/PyInstaller runtime.
    """
    import ctypes
    from ctypes import wintypes
    from functions.func_process import external_dll_search, external_process_environment

    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
    kernel.CreateEventW.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    event_name = 'Local\\AEGIS-Hibernate-' + uuid.uuid4().hex
    ready = kernel.CreateEventW(None, True, False, event_name)
    if not ready:
        raise ctypes.WinError(ctypes.get_last_error())

    def quote(value):
        return "'" + str(value).replace("'", "''") + "'"

    script = f"""
$ErrorActionPreference = 'Stop'
$logPath = {quote(log_path)}
function Write-PowerLog([string] $message) {{
    # Readers must not interfere with power actions or result recording.
    try {{
        $stream = [System.IO.File]::Open($logPath, 'Append', 'Write', 'ReadWrite')
        $writer = [System.IO.StreamWriter]::new($stream, [System.Text.UTF8Encoding]::new($false))
        try {{ $writer.WriteLine((Get-Date -Format o) + ' ' + $message) }}
        finally {{ $writer.Dispose() }}
    }} catch {{ }}
}}
try {{
    $owner = [System.Diagnostics.Process]::GetProcessById({os.getpid()})
    $null = $owner.Handle
    $ready = [System.Threading.EventWaitHandle]::OpenExisting({quote(event_name)})
    $null = $ready.Set()
    $ready.Dispose()
    if (-not $owner.WaitForExit(60000)) {{
        Write-PowerLog 'CANCELLED: AEGIS did not exit; hibernation was not requested.'
        exit 1
    }}
    Write-PowerLog 'AEGIS exited; requesting S4 hibernation.'
    & {quote(executable)} /h 2>&1 | Out-String | ForEach-Object {{
        if ($_.Trim()) {{ Write-PowerLog $_.Trim() }}
    }}
    if ($LASTEXITCODE -ne 0) {{
        Write-PowerLog ('ERROR: shutdown /h failed: ' + $LASTEXITCODE)
        exit 1
    }}
    Write-PowerLog 'Hibernation command completed successfully.'
}} catch {{
    Write-PowerLog ('ERROR: ' + $_.Exception.Message)
    exit 1
}} finally {{
    if ($owner) {{ $owner.Dispose() }}
}}
"""
    powershell = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    helper = None
    armed = False
    try:
        with external_dll_search():
            helper = subprocess.Popen(
                [str(powershell), '-NoProfile', '-NonInteractive', '-WindowStyle', 'Hidden',
                 '-EncodedCommand', base64.b64encode(script.encode('utf-16-le')).decode('ascii')],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP,
                close_fds=True, env=external_process_environment(),
            )
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if stop_event and stop_event.is_set():
                return False
            if kernel.WaitForSingleObject(ready, 100) == 0:
                armed = helper.poll() is None
                return armed
            if helper.poll() is not None:
                return False
        return False
    finally:
        kernel.CloseHandle(ready)
        if helper is not None and not armed and helper.poll() is None:
            helper.kill()
            helper.wait(timeout=5)


def execute_delayed_hibernate(delay_seconds: int) -> bool:
    """Cancellable delay, then arm hibernation until AFTER AEGIS exits.

    True means the helper is ready, not that the machine has hibernated.
    The caller must exit immediately after a successful handoff.
    """
    if SAFE_POWER_MODE:
        return True
    try:
        if not execute_sleep(delay_seconds) or (stop_event and stop_event.is_set()):
            return False
        executable = os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32', 'shutdown.exe')
        return _start_hibernate_after_exit(executable, _power_log_path())
    except Exception as e:
        print(f"脱机休眠指令发送失败: {e}")
        return False


def execute_self_destruct() -> None:
    """
    [HAL] 物理切断主进程
    暴力拔管，无视所有 Python 线程锁和 Qt 框架事件循环
    """
    if SAFE_POWER_MODE:
        return
    try:
        os._exit(0)
    except Exception as e:
        print(f"自毁程序执行异常: {e}")
