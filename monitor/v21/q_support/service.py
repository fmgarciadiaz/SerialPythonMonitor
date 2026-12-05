"""Select the V21 preparation path from the Q inventory."""
import argparse
import json
import os
from pathlib import Path

from monitor.v21.q_support.prepare import atomic_report
from monitor.v21.q_support.board_owner import board_owner
from monitor.v21.q_support.recovery import RELAY, RecoveryBackend, install_pending_path, pending_path, recover
from monitor.v21.q_support.working_pair import ROOT


APP_CONTAINER = 'scope-v21-main-1'
APP_ROOT = '/home/arduino/ArduinoApps/scope-v21'


def preparation_state(apps, containers, app_directory):
    has_app = any(app.get('name') == 'Scope V21' for app in apps)
    has_container = APP_CONTAINER in containers
    has_relay = RELAY in containers
    if has_app and app_directory and has_container and has_relay:
        return 'installed'
    if has_app or app_directory or has_container or has_relay:
        return 'partial'
    return 'initial'


def inventory(backend):
    apps = json.loads(backend.remote('arduino-app-cli', 'app', 'list', '--format', 'json'))['apps']
    containers = backend.remote('docker', 'ps', '-a', '--format', '{{.Names}}').splitlines()
    app_directory = json.loads(backend.remote(
        'python3', '-c', 'import json, os, sys; print(json.dumps(os.path.lexists(sys.argv[1])))',
        APP_ROOT))
    if not isinstance(apps, list) or type(app_directory) is not bool:
        raise RuntimeError('Inventario de aplicaciones de UNO Q inválido.')
    return apps, preparation_state(apps, containers, app_directory)


def prepare(serial, report_path, *, backend=None, package=None):
    if install_pending_path(serial).exists() or pending_path(serial).exists():
        return recover(serial, report_path, backend=backend)
    state = None
    action = 'prepare_inventory'
    try:
        backend = backend or RecoveryBackend(serial)
        print('1 de 3 · Buscando Scope V21 en el UNO Q…', flush=True)
        _, state = inventory(backend)
        if state == 'installed':
            return recover(serial, report_path, backend=backend)
        if state == 'partial':
            raise RuntimeError('La instalación de Scope V21 está incompleta. Se conservó el contenido del Q para revisión.')
        package = Path(package or os.environ.get('ARDUSCOPIO_V21_INSTALL_PACKAGE') or ROOT/'scope-v21-install.zip')
        if not package.is_file():
            raise RuntimeError('El Q no tiene Scope V21. Colocar scope-v21-install.zip junto al README.')
        from monitor.v21.q_support.initial_package import install_initial, package_payload
        payload = package_payload(package)
        with board_owner(serial, 'Arduscopio Q: primera instalación V21'):
            apps, current = inventory(backend)
            running = backend.remote('docker', 'ps', '--format', '{{.Names}}').splitlines()
            if (current != 'initial'
                    or any(app.get('status') == 'running' for app in apps)
                    or any(name.startswith(('scope-', 'serialmonitor-usb-stream')) for name in running)
                    or 'ESTAB' in backend.remote('ss', '-tn', 'sport', '=', ':8766')):
                raise RuntimeError('El Q está ocupado o cambió de estado; se conservó su contenido.')
            project_containers = backend.remote('docker', 'ps', '-a', '--filter',
                'label=com.docker.compose.project=scope-v21', '--format', '{{.Names}}')
            if project_containers.strip():
                raise RuntimeError('Quedan contenedores de Scope V21 de una instalación anterior.')
            action = 'install_initial'
            atomic_report(report_path, dict(ok=False, action=action, state=state))
            result = install_initial(backend, payload)
        report = dict(ok=True, action=action, state='installed', **result)
    except Exception as exc:
        report = dict(ok=False, action=action, state=state, error=str(exc))
    atomic_report(report_path, report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--package', type=Path)
    args = parser.parse_args()
    report = prepare(args.serial, args.report, package=args.package)
    print('Q preparado; pulsar Conectar' if report['ok'] else 'Error: '+report['error'], flush=True)
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
