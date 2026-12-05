"""Local advisory lock interoperable with V19; no Q/ADB operation.

Keep this context in the process that owns board I/O. A coordinator-only
context does not protect a surviving spawn child after coordinator death.
"""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import tempfile


if os.name == 'nt':
    import msvcrt
else:
    import fcntl


@contextmanager
def board_owner(serial, purpose='monitor V21'):
    key = hashlib.sha256(str(serial).encode()).hexdigest()[:20]
    uid = os.getuid() if hasattr(os, 'getuid') else 'user'
    path = Path(tempfile.gettempdir()) / f'serialmonitor-q-{uid}-{key}.lock'
    # Keep the inode after releasing: unlinking permits two independent locks.
    with path.open('a+', encoding='utf-8') as lock:
        try:
            if os.name == 'nt':
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            lock.seek(0)
            owner = lock.read(200).strip()
            raise RuntimeError(f'Q ocupado por otra sesión ({owner or "adquisición activa"}). '
                               'Cerrar esa sesión antes de conectar.') from None
        try:
            lock.seek(0)
            lock.truncate()
            lock.write(f'PID {os.getpid()} · {purpose}')
            lock.flush()
            yield
        finally:
            if os.name == 'nt':
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
