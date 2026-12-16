"""Threads that come and go, as a server's, and the descriptors they leave open.

``open_descriptors`` lists this process's descriptors in ``/dev/fd`` (Linux
and macOS).
"""

import os
import threading
from collections.abc import Callable
from pathlib import Path


def one_thread_each[T](call: Callable[[], T], count: int) -> list[T]:
    """Run ``call`` ``count`` times, each in a new thread that ends before the next.

    Returns the answers: one is missing for each call that raised.
    """
    answers: list[T] = []
    for _ in range(count):
        thread = threading.Thread(target=lambda: answers.append(call()))
        thread.start()
        thread.join()
    return answers


def open_descriptors(path: Path) -> int:
    """Return how many of this process's descriptors are open on ``path``.

    A descriptor counts when it names the file's device and inode.
    """
    wanted = path.stat()
    count = 0
    for name in os.listdir("/dev/fd"):
        try:
            found = os.fstat(int(name))
        except OSError:  # the listing's own descriptor, closed meanwhile
            continue
        count += (found.st_dev, found.st_ino) == (wanted.st_dev, wanted.st_ino)
    return count
