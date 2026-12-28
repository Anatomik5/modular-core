"""Start the server inside a Windows Job without limiting the host application."""

import ctypes as c
from ctypes import wintypes as w
import os
import subprocess
import sys
import threading

COMMIT_BYTES = 512 * 1024**2


def check_memory(weight_bytes):
    """The job caps commit. File-backed weights still need physical memory."""
    status = (c.c_uint64 * 8)()
    status[0] = c.sizeof(status)
    if not c.windll.kernel32.GlobalMemoryStatusEx(c.byref(status)):
        raise OSError("Cannot read available physical memory")
    if status[2] < weight_bytes + COMMIT_BYTES:
        raise MemoryError("Insufficient memory for GGUF plus 512 MiB of working space")


class _Basic(c.Structure):
    _fields_ = [
        ("process_time", c.c_int64),
        ("job_time", c.c_int64),
        ("flags", w.DWORD),
        ("minimum", c.c_size_t),
        ("maximum", c.c_size_t),
        ("active", w.DWORD),
        ("affinity", c.c_size_t),
        ("priority", w.DWORD),
        ("scheduling", w.DWORD),
    ]


class _Extended(c.Structure):
    _fields_ = [
        ("basic", _Basic),
        ("io", c.c_uint64 * 6),
        ("process", c.c_size_t),
        ("job", c.c_size_t),
        ("peak_process", c.c_size_t),
        ("peak_job", c.c_size_t),
    ]


class _Rate(c.Structure):
    _fields_ = [("flags", w.DWORD), ("rate", w.DWORD)]


def _constrain():
    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.argtypes = [c.c_void_p, w.LPCWSTR]
    kernel.CreateJobObjectW.restype = w.HANDLE
    kernel.GetCurrentProcess.restype = w.HANDLE
    kernel.SetInformationJobObject.argtypes = [w.HANDLE, c.c_int, c.c_void_p, w.DWORD]
    kernel.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    kernel.CloseHandle.argtypes = [w.HANDLE]
    job = kernel.CreateJobObjectW(None, None)
    if not job:
        raise c.WinError(c.get_last_error())
    try:
        limits = _Extended()
        limits.basic.flags = 0x200 | 0x2000  # JOB_MEMORY | KILL_ON_JOB_CLOSE
        limits.job = COMMIT_BYTES
        # Extended limits and CPU rate control (enabled, hard cap in 1/100 percent).
        for info, value in ((9, limits), (15, _Rate(5, 5000))):
            if not kernel.SetInformationJobObject(job, info, c.byref(value), c.sizeof(value)):
                raise c.WinError(c.get_last_error())
        if not kernel.AssignProcessToJobObject(job, kernel.GetCurrentProcess()):
            raise c.WinError(c.get_last_error())
    except BaseException:
        kernel.CloseHandle(job)
        raise
    # Only this short-lived launcher owns the handle. Process exit closes it,
    # terminating the server even if the launcher itself was terminated.


def _watch_host():
    # Only the host keeps the write end of this pipe. EOF also covers a crash.
    try:
        os.read(0, 1)
    finally:
        os._exit(1)


if __name__ == "__main__":
    _constrain()
    threading.Thread(target=_watch_host, daemon=True).start()
    sys.exit(
        subprocess.call(
            sys.argv[1:], stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW
        )
    )
