"""Installed V21 identity; performance qualification is separate."""
from pathlib import Path
from monitor.v21.receiver.unoq_usb import adb
ROOT=Path(__file__).resolve().parents[3]
RECEIPT=Path(__file__).with_name('installed_pair.json')
def working_identity(serial,runner=adb):
    from monitor.v21.io.live_connection import installed_identity
    return installed_identity(serial,runner=runner,recovery_internal=True)
