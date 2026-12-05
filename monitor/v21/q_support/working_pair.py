"""Installed V21 identity; performance qualification is separate."""
from pathlib import Path
import hashlib
import json
from monitor.v21.receiver.unoq_usb import adb
from monitor.v21.paths import RESOURCE_ROOT as ROOT, data_dir, project_data_dir, user_data_dir
RECEIPT=Path(__file__).with_name('installed_pair.json')


def board_key(serial):
    return hashlib.sha256(str(serial).encode()).hexdigest()[:20]


def user_receipt_path(serial):
    project = project_data_dir()
    state = project / '.local' if project else data_dir()
    return state / 'q' / board_key(serial) / 'installed_pair.json'


def previous_user_receipt_path(serial):
    if project_data_dir() is not None:
        return user_data_dir() / 'q' / board_key(serial) / 'installed_pair.json'
    return None


def read_receipt(serial=None):
    path = user_receipt_path(serial) if serial is not None else RECEIPT
    if serial is not None and not path.is_file():
        previous = previous_user_receipt_path(serial)
        if previous is not None and previous.is_file():
            path = previous
    return json.loads((path if path.is_file() else RECEIPT).read_text())


def working_identity(serial,runner=adb):
    from monitor.v21.io.live_connection import installed_identity
    return installed_identity(serial,runner=runner,recovery_internal=True)
