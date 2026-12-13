"""hidden_proc.py - start a program on a separate, never shown Windows desktop.
A window started minimized (SW_SHOWMINNOACTIVE) still flashes in the taskbar and can come to the front when the
program shows itself again. A process started on its own desktop has no window on the user's desktop at all: no
taskbar button, no focus change. The program itself runs normally (mGBA renders, runs scripts, writes files).
    p = hidden_proc.Popen([exe, arg, ...], cwd=dir)     # p.wait(timeout) / p.poll() / p.kill() / p.returncode
Set DM3_SHOW_EMU=1 to get the old behaviour (a minimized window on the normal desktop) for watching a run."""
import os, subprocess, ctypes
from ctypes import wintypes
DESKTOP = "dm3_tests"

class STARTUPINFO(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("lpReserved", wintypes.LPWSTR), ("lpDesktop", wintypes.LPWSTR),
                ("lpTitle", wintypes.LPWSTR), ("dwX", wintypes.DWORD), ("dwY", wintypes.DWORD),
                ("dwXSize", wintypes.DWORD), ("dwYSize", wintypes.DWORD), ("dwXCountChars", wintypes.DWORD),
                ("dwYCountChars", wintypes.DWORD), ("dwFillAttribute", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("wShowWindow", wintypes.WORD), ("cbReserved2", wintypes.WORD), ("lpReserved2", ctypes.c_void_p),
                ("hStdInput", wintypes.HANDLE), ("hStdOutput", wintypes.HANDLE), ("hStdError", wintypes.HANDLE)]
class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [("hProcess", wintypes.HANDLE), ("hThread", wintypes.HANDLE), ("dwProcessId", wintypes.DWORD),
                ("dwThreadId", wintypes.DWORD)]

class Popen:
    def __init__(self, cmd, cwd=None):
        self.returncode = None; self._p = None
        if os.environ.get("DM3_SHOW_EMU") == "1":
            si = subprocess.STARTUPINFO(); si.dwFlags |= subprocess.STARTF_USESHOWWINDOW; si.wShowWindow = 7
            self._p = subprocess.Popen(cmd, cwd=cwd, startupinfo=si, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.pid = self._p.pid; return
        u32 = ctypes.WinDLL("user32", use_last_error=True); k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        u32.CreateDesktopW.restype = wintypes.HANDLE
        u32.CreateDesktopW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
        self._desk = u32.CreateDesktopW(DESKTOP, None, None, 0, 0x10000000, None)      # GENERIC_ALL; opens it if it exists
        if not self._desk: raise OSError("CreateDesktop failed: %d" % ctypes.get_last_error())
        si = STARTUPINFO(); si.cb = ctypes.sizeof(si); si.lpDesktop = DESKTOP
        pi = PROCESS_INFORMATION()
        k32.CreateProcessW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.c_void_p, ctypes.c_void_p, wintypes.BOOL,
                                       wintypes.DWORD, ctypes.c_void_p, wintypes.LPCWSTR, ctypes.POINTER(STARTUPINFO),
                                       ctypes.POINTER(PROCESS_INFORMATION)]
        line = ctypes.create_unicode_buffer(subprocess.list2cmdline(cmd))
        if not k32.CreateProcessW(None, line, None, None, False, 0x08000000, None, cwd, ctypes.byref(si), ctypes.byref(pi)):
            err = ctypes.get_last_error()                                                       # (CREATE_NO_WINDOW)
            u32.CloseDesktop(wintypes.HANDLE(self._desk))
            raise OSError("CreateProcess failed: %d" % err)
        k32.CloseHandle(wintypes.HANDLE(pi.hThread))
        self._h = wintypes.HANDLE(pi.hProcess); self.pid = pi.dwProcessId; self._k32 = k32; self._u32 = u32
    def poll(self):
        if self._p: self.returncode = self._p.poll(); return self.returncode
        if self.returncode is None and self._k32.WaitForSingleObject(self._h, 0) == 0: self._done()
        return self.returncode
    def _done(self):
        code = wintypes.DWORD(); self._k32.GetExitCodeProcess(self._h, ctypes.byref(code))
        self.returncode = ctypes.c_int32(code.value).value
        self._k32.CloseHandle(self._h); self._u32.CloseDesktop(wintypes.HANDLE(self._desk))
    def wait(self, timeout=None):
        if self._p: self.returncode = self._p.wait(timeout=timeout); return self.returncode
        if self.returncode is None:
            ms = 0xFFFFFFFF if timeout is None else int(timeout * 1000)
            if self._k32.WaitForSingleObject(self._h, ms) != 0: raise subprocess.TimeoutExpired("hidden process", timeout)
            self._done()
        return self.returncode
    def kill(self):
        if self._p: self._p.kill(); return
        if self.returncode is None: self._k32.TerminateProcess(self._h, 1)
