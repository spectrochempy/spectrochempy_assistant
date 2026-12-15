"""Filesystem operations used by software recovery. Paths on disk keep their original spelling."""

import errno
import ntpath
import os
import shutil
import stat
import time
from functools import cache
from pathlib import Path


def windows_path(path):
    value = os.fspath(path).replace("/", "\\")
    prefix = "\\\\?\\"
    if value.startswith("\\\\.\\"):
        raise ValueError("Software recovery requires an absolute drive or UNC path")
    if value[:8].upper() == prefix + "UNC\\":
        value = "\\\\" + value[8:]
    elif value.startswith(prefix):
        value = value[4:]
    value = ntpath.normpath(value)
    drive, tail = ntpath.splitdrive(value)
    if drive.startswith("\\\\") and len(drive[2:].split("\\")) == 2 and all(drive[2:].split("\\")):
        return prefix + "UNC\\" + value[2:]
    if len(drive) == 2 and drive[0].isascii() and drive[0].isalpha() and drive[1] == ":" and tail.startswith("\\"):
        return prefix + value
    raise ValueError("Software recovery requires an absolute drive or UNC path")


def native_path(path):
    return Path(windows_path(path)) if os.name == "nt" else Path(path)


class FilesystemError(OSError):
    def __init__(self, operation, error, paths):
        self.operation = operation
        winerror = getattr(error, "winerror", None)
        errno_code = error.errno
        self.lengths = tuple(len(str(path).encode("utf-16-le", errors="surrogatepass")) // 2 for path in paths)
        if winerror in {32, 33}:
            advice = "Close programs using this workspace, then retry."
        elif winerror == 206 or errno_code == errno.ENAMETOOLONG:
            advice = "A path or file name is too long. Use a shorter workspace path or file name."
        elif winerror in {39, 112} or errno_code == errno.ENOSPC:
            advice = "Free disk space on the workspace drive, then retry."
        elif winerror == 1314:
            advice = "Windows refused to create a symbolic link. Choose a software environment without symbolic links."
        elif winerror == 5 or errno_code in {errno.EACCES, errno.EPERM}:
            advice = "Check access permissions on this workspace or use a folder you own."
        else:
            advice = "Check the workspace drive and see workspace-management.log."
        super().__init__(f"Software recovery could not {operation}. {advice}")
        self.winerror = winerror
        self.errno = errno_code

    def diagnostic(self):
        return (f"{self.operation}: {type(self.__cause__).__name__}; "
                f"winerror={self.winerror}, errno={self.errno}, path lengths={self.lengths}")


def call(operation, action, *paths):
    """Retry Win32 sharing/lock violations only, with a bounded delay."""
    for attempt in range(5):
        try:
            return action(*(native_path(path) for path in paths))
        except OSError as exc:
            if attempt == 4 or getattr(exc, "winerror", None) not in {32, 33}:
                raise FilesystemError(operation, exc, paths) from exc
            time.sleep(0.05 * 2**attempt)


@cache
def _windows_file_api():
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                       wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    create.restype = wintypes.HANDLE
    close = kernel.CloseHandle
    close.argtypes = [wintypes.HANDLE]
    close.restype = wintypes.BOOL
    copy = kernel.CopyFileW
    copy.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.BOOL]
    copy.restype = wintypes.BOOL
    return ctypes, wintypes.HANDLE(-1).value, create, close, copy


def open_file(path, mode, *, encoding=None):
    if os.name != "nt":
        return path.open(mode, encoding=encoding)
    import msvcrt

    # Python's CRT open can collapse ERROR_SHARING_VIOLATION to EACCES.
    # Open via Win32 first to preserve the original error and sharing mode.
    ctypes, invalid_handle, create, close, _ = _windows_file_api()
    read = mode in {"r", "rb"}
    append = mode == "a"
    if read:
        access, disposition = 0x80000000, 3  # GENERIC_READ, OPEN_EXISTING
    elif append:
        access, disposition = 0x84, 4  # FILE_APPEND_DATA | FILE_READ_ATTRIBUTES, OPEN_ALWAYS
    else:
        access, disposition = 0x40000000, 1  # GENERIC_WRITE, CREATE_NEW
    share = 7 if read or append else 1  # SHARE_READ | SHARE_WRITE | SHARE_DELETE / SHARE_READ
    handle = create(str(path), access, share, None, disposition, 0x00200080, None)
    if handle == invalid_handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        flags = os.O_BINARY | (os.O_RDONLY if read else os.O_WRONLY)
        if append:
            flags |= os.O_APPEND
        descriptor = msvcrt.open_osfhandle(handle, flags)
    except BaseException:
        close(handle)
        raise
    try:
        return os.fdopen(descriptor, mode if read or append else "w", encoding=encoding)
    except BaseException:
        os.close(descriptor)
        raise



def read_bytes(path):
    with open_file(path, "rb") as handle:
        return handle.read()

def copy_file(source, destination):
    if os.name != "nt":
        shutil.copy2(source, destination)
        return
    ctypes, _, _, _, copy = _windows_file_api()
    if not copy(str(source), str(destination), False):
        raise ctypes.WinError(ctypes.get_last_error())


@cache
def _find_file_api():
    # FindFirstFile reports the tag from the directory entry without opening
    # the target. Windows lstat can follow reparse points it does not recognize.
    import ctypes
    from ctypes import wintypes

    class FindData(ctypes.Structure):
        _fields_ = [
            ("attributes", wintypes.DWORD),
            ("created", wintypes.FILETIME), ("accessed", wintypes.FILETIME), ("written", wintypes.FILETIME),
            ("size_high", wintypes.DWORD), ("size_low", wintypes.DWORD),
            ("tag", wintypes.DWORD), ("reserved", wintypes.DWORD),
            ("name", wintypes.WCHAR * 260), ("short_name", wintypes.WCHAR * 14),
        ]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    find = kernel.FindFirstFileW
    find.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(FindData)]
    find.restype = wintypes.HANDLE
    close = kernel.FindClose
    close.argtypes = [wintypes.HANDLE]
    close.restype = wintypes.BOOL
    return ctypes, wintypes.HANDLE(-1).value, FindData, find, close


def _windows_reparse_tag(path):
    ctypes, invalid_handle, find_data, find, close = _find_file_api()
    data = find_data()
    handle = find(str(path), ctypes.byref(data))
    if handle == invalid_handle:
        raise ctypes.WinError(ctypes.get_last_error())
    close(handle)
    return data.tag if data.attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT else None


def _entry(path):
    try:
        if os.name == "nt":
            tag = _windows_reparse_tag(path)
            if tag == stat.IO_REPARSE_TAG_SYMLINK:
                return "symlink", None
            if tag == stat.IO_REPARSE_TAG_MOUNT_POINT:
                return "junction", None
            if tag is not None:
                return "reparse point", None
        info = path.lstat()
    except FileNotFoundError:
        return None, None
    if stat.S_ISLNK(info.st_mode):
        return "symlink", info
    if stat.S_ISDIR(info.st_mode):
        return "directory", info
    if stat.S_ISREG(info.st_mode):
        return ("hard link" if info.st_nlink > 1 else "file"), info
    return "special file", info


def entry(path):
    return call("inspect an entry", _entry, path)


def children(path):
    names = call("enumerate a directory", lambda directory: sorted(item.name for item in directory.iterdir()), path)
    return [path / name for name in names]


def mkdir(path, *, parents=False, exist_ok=False):
    call("create a directory", lambda p: p.mkdir(mode=0o700, parents=parents, exist_ok=exist_ok), path)


def rename(source, target):
    call("rename a software entry", Path.rename, source, target)


def remove_tree(path):
    def remove_readonly(function, name, exc_info):
        error = exc_info[1]
        if os.name != "nt" or not isinstance(error, PermissionError):
            raise error
        kind, _ = _entry(Path(name))
        if kind not in {"file", "directory"}:
            raise error
        os.chmod(name, stat.S_IWRITE)
        function(name)

    call("clean up recovery staging", lambda p: shutil.rmtree(p, onerror=remove_readonly), path)
