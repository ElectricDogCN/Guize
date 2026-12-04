"""Keep Linux source-file access notifications for the registered fixture inode."""

from contextlib import contextmanager
from ctypes import CDLL, get_errno
import os
from pathlib import Path
from struct import Struct
from time import monotonic_ns


IN_OPEN = 0x20
IN_ACCESS = 0x01
IN_CLOSE_NOWRITE = 0x10
IN_Q_OVERFLOW = 0x4000
EVENT = Struct("iIII")
TRACKED = IN_OPEN | IN_ACCESS | IN_CLOSE_NOWRITE


@contextmanager
def watch_file(path: Path):
    """Use a fresh descriptor so observed events begin with this request interval."""
    path = path.resolve(strict=True)
    libc = CDLL(None, use_errno=True)
    descriptor = libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
    if descriptor < 0:
        issue = get_errno()
        raise OSError(issue, os.strerror(issue))
    try:
        identity = path.stat()
        start = monotonic_ns()
        watch = libc.inotify_add_watch(descriptor, os.fsencode(path), TRACKED)
        if watch < 0:
            issue = get_errno()
            raise OSError(issue, os.strerror(issue))

        def observe():
            notifications = read_notifications(descriptor, watch)
            finish = monotonic_ns()
            after = path.stat()
            if (identity.st_dev, identity.st_ino) != (after.st_dev, after.st_ino):
                raise ValueError("The observed source inode changed during the request")
            return {**notifications, "device": identity.st_dev, "inode": identity.st_ino,
                    "watchStartedMonotonicNs": start, "watchReadMonotonicNs": finish}

        yield observe
    finally:
        os.close(descriptor)


def read_notifications(descriptor: int, watch: int) -> dict:
    masks = []
    while True:
        try:
            raw = os.read(descriptor, 4096)
        except BlockingIOError:
            break
        offset = 0
        while offset < len(raw):
            observed, mask, _, name_size = EVENT.unpack_from(raw, offset)
            if (mask & IN_Q_OVERFLOW) or observed != watch or name_size or mask & ~TRACKED:
                raise ValueError("Incomplete or unrelated source-file access notifications")
            masks.append(mask)
            offset += EVENT.size + name_size
        if offset != len(raw):
            raise ValueError("Incomplete kernel notification")
    return {"openNotifications": sum(bool(mask & IN_OPEN) for mask in masks),
            "readNotifications": sum(bool(mask & IN_ACCESS) for mask in masks), "eventMasks": masks}
