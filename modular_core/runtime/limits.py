"""Tie the server to the host: a Windows Job there, a supervising parent on POSIX."""

import ctypes as c
from ctypes import wintypes as w
import os
import select
import signal
import subprocess
import sys
import threading
import time


def _available_windows():
    status = (c.c_uint64 * 8)()
    status[0] = c.sizeof(status)
    if not c.windll.kernel32.GlobalMemoryStatusEx(c.byref(status)):
        raise OSError("Cannot read available physical memory")
    return status[2]


def _available_posix():
    try:
        with open("/proc/meminfo", encoding="ascii") as file:
            for line in file:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) * 1024
    except FileNotFoundError:
        pass
    # macOS does not report free pages here. Total memory still rejects hopeless loads.
    for name in ("SC_AVPHYS_PAGES", "SC_PHYS_PAGES"):
        try:
            pages, size = os.sysconf(name), os.sysconf("SC_PAGE_SIZE")
        except (ValueError, OSError):
            continue
        if pages > 0 and size > 0:
            return pages * size
    raise OSError("Cannot read available physical memory")


def check_memory(weight_bytes, workspace, patience=10):
    """Weights are file-backed but need physical memory on top of the working space.

    The system may still be reclaiming the previous model, so wait a few seconds for it.
    """
    deadline = time.monotonic() + patience
    while True:
        available = _available_windows() if os.name == "nt" else _available_posix()
        if available >= weight_bytes + workspace:
            return
        if time.monotonic() < deadline:
            time.sleep(0.25)
            continue
        need = (weight_bytes + workspace) // 1024**2
        raise MemoryError(
            f"Insufficient memory: this model needs {need} MiB, {available // 1024**2} MiB are free"
        )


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


def _constrain(workspace):
    """Zero sets no memory limit."""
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
        limits.basic.flags = 0x2000 | (0x200 if workspace else 0)  # KILL_ON_JOB_CLOSE | JOB_MEMORY
        limits.job = workspace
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


def _die_with(parent):
    """Linux: have the kernel kill the server even if this launcher is SIGKILLed."""
    prctl = c.CDLL(None, use_errno=True).prctl

    def prepare():
        if prctl(1, c.c_ulong(signal.SIGKILL), *[c.c_ulong(0)] * 3):  # PR_SET_PDEATHSIG
            raise OSError(c.get_errno(), "Cannot tie the server to its launcher")
        if os.getppid() != parent:
            os._exit(1)

    return prepare


def _supervise(command):
    """Run the server until it exits or the host goes away.

    POSIX has no Job equivalent that needs no privileges. The 50% CPU cap and the
    commit limit are therefore Windows only. Here check_memory guards the start
    and the thread count bounds CPU use.
    """
    host = os.getppid()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
    # Set here and not by the host: macOS strips DYLD_* from protected interpreters.
    library_path = "DYLD_LIBRARY_PATH" if sys.platform == "darwin" else "LD_LIBRARY_PATH"
    child = subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        env={**os.environ, library_path: os.path.dirname(command[0])},
        preexec_fn=_die_with(os.getpid()) if sys.platform == "linux" else None,
    )
    try:
        # EOF on the host's pipe also covers a crash. The parent check covers
        # processes forked by the host, which inherit the write end.
        while child.poll() is None and os.getppid() == host:
            if select.select([0], [], [], 0.25)[0]:
                break
        return child.returncode or 0
    finally:
        child.kill()
        child.wait()  # Free its memory before the host starts the next model.


if __name__ == "__main__":
    if os.name != "nt":
        sys.exit(_supervise(sys.argv[2:]))
    _constrain(int(sys.argv[1]))
    threading.Thread(target=_watch_host, daemon=True).start()
    sys.exit(
        subprocess.call(
            sys.argv[2:], stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW
        )
    )
