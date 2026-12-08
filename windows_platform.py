"""Small Windows API adapter; no UI hooks or external service access."""
import ctypes
import hashlib
from ctypes import wintypes as wt
from common import APP_HOME, TITLE


class Windows:
    def __init__(self):
        self.u = ctypes.WinDLL('user32', use_last_error=True)
        self.k = ctypes.WinDLL('kernel32', use_last_error=True)
        self.u.OpenInputDesktop.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
        self.u.OpenInputDesktop.restype = wt.HANDLE
        self.u.CloseDesktop.argtypes = [wt.HANDLE]
        self.u.GetUserObjectInformationW.argtypes = [wt.HANDLE, ctypes.c_int, wt.LPVOID, wt.DWORD, ctypes.POINTER(wt.DWORD)]
        self.k.GetTickCount.restype = wt.DWORD
        self.k.CreateMutexW.argtypes = [wt.LPVOID, wt.BOOL, wt.LPCWSTR]
        self.k.CreateMutexW.restype = wt.HANDLE
        self.k.CloseHandle.argtypes = [wt.HANDLE]
        self.u.FindWindowW.argtypes = [wt.LPCWSTR, wt.LPCWSTR]
        self.u.FindWindowW.restype = wt.HWND
        self.u.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
        self.u.SetForegroundWindow.argtypes = [wt.HWND]
        self.u.LockWorkStation.restype = wt.BOOL
        self.u.GetProcessWindowStation.restype = wt.HANDLE
        self.u.GetThreadDesktop.argtypes = [wt.DWORD]
        self.u.GetThreadDesktop.restype = wt.HANDLE
        self.k.GetCurrentThreadId.restype = wt.DWORD
        self.k.CreateEventW.argtypes = [wt.LPVOID, wt.BOOL, wt.BOOL, wt.LPCWSTR]
        self.k.CreateEventW.restype = wt.HANDLE
        self.k.SetEvent.argtypes = [wt.HANDLE]
        self.k.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
        self.k.WaitForSingleObject.restype = wt.DWORD
        self.show_event = None

    def object_name(self, handle):
        name = ctypes.create_unicode_buffer(256)
        needed = wt.DWORD()
        if not self.u.GetUserObjectInformationW(handle, 2, name, ctypes.sizeof(name), ctypes.byref(needed)):
            raise ctypes.WinError(ctypes.get_last_error())
        return name.value

    def desktop_identity(self):
        return self.object_name(self.u.GetProcessWindowStation()) + '\\' + self.object_name(
            self.u.GetThreadDesktop(self.k.GetCurrentThreadId()))

    def singleton(self):
        desktop = self.desktop_identity()
        if desktop.casefold() != 'winsta0\\default':
            raise RuntimeError('护眼助手必须在你的正常Windows桌面运行。请从资源管理器双击启动入口；不能从隔离桌面启动监测。')
        suffix = hashlib.sha256((str(APP_HOME).casefold() + '|' + desktop.casefold()).encode()).hexdigest()[:16]
        self.show_event = self.k.CreateEventW(None, False, False, 'Local\\EyeGuardOSS_Show_' + suffix)
        if not self.show_event:
            raise ctypes.WinError(ctypes.get_last_error())
        handle = self.k.CreateMutexW(None, False, 'Local\\EyeGuardOSS_' + suffix)
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        if ctypes.get_last_error() == 183:
            self.k.SetEvent(self.show_event)
            window = self.u.FindWindowW(None, TITLE)
            if window:
                self.u.ShowWindow(window, 9)
                self.u.SetForegroundWindow(window)
            self.k.CloseHandle(handle)
            self.k.CloseHandle(self.show_event)
            self.show_event = None
            return None
        return handle

    def consume_show_request(self):
        return bool(self.show_event and self.k.WaitForSingleObject(self.show_event, 0) == 0)

    def sample(self):
        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [('cbSize', wt.UINT), ('dwTime', wt.DWORD)]
        info = LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(info)
        if not self.u.GetLastInputInfo(ctypes.byref(info)):
            raise ctypes.WinError(ctypes.get_last_error())
        idle = ((self.k.GetTickCount() - info.dwTime) & 0xffffffff) / 1000
        desktop = self.u.OpenInputDesktop(0, False, 1)
        interactive = False
        if desktop:
            try:
                name = ctypes.create_unicode_buffer(256)
                needed = wt.DWORD()
                if not self.u.GetUserObjectInformationW(desktop, 2, name, ctypes.sizeof(name), ctypes.byref(needed)):
                    raise ctypes.WinError(ctypes.get_last_error())
                interactive = name.value.casefold() == 'default'
            finally:
                self.u.CloseDesktop(desktop)
        return idle, interactive

    def lock(self):
        if not self.u.LockWorkStation():
            raise ctypes.WinError(ctypes.get_last_error())
