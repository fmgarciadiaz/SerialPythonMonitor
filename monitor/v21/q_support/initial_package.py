"""First-install qualification for a source- and receipt-matched V21 package."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import tempfile
import zipfile

from monitor.v21.memory_contract import verify_board
from monitor.v21.q_support.backend import ProductionBackend
from monitor.v21.q_support.board import Board
from monitor.v21.q_support.working_pair import RECEIPT, ROOT


def package_payload(path):
    root = ROOT / 'arduino/v21'
    contract = json.loads((root/'unoq.json').read_text())
    manifest = json.loads((root/'manifest.json').read_text())
    receipt = json.loads(RECEIPT.read_text())
    expected = {'manifest.json', 'installed_pair.json', 'unoq.json',
                'binaries/sketch.ino.bin', 'binaries/relay.bin'}
    expected.update('sources/'+name for name in manifest['files_sha256'])
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(expected) or set(names) != expected:
            raise ValueError('El ZIP V21 tiene archivos faltantes, repetidos o inesperados.')
        if (json.loads(archive.read('manifest.json')) != manifest
                or json.loads(archive.read('installed_pair.json')) != receipt):
            raise ValueError('El ZIP no corresponde a esta edición de V21.')
        package_contract = json.loads(archive.read('unoq.json'))
        portable = ('name', 'remote_app', 'fqbn', 'ready_boot', 'container',
                    'tcp_port', 'memory_contract')
        if package_contract != {key: contract[key] for key in portable}:
            raise ValueError('El ZIP contiene un contrato de placa distinto.')
        files = {}
        for name, digest in manifest['files_sha256'].items():
            relative = PurePosixPath(name)
            if relative.is_absolute() or '..' in relative.parts:
                raise ValueError('Ruta de fuente inválida.')
            data = archive.read('sources/'+name)
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError('Fuente alterada en el ZIP: '+name)
            files[name] = data
        app = {name.removeprefix('oscilloscope/'): data for name, data in files.items()
               if name.startswith('oscilloscope/')}
        if {name: hashlib.sha256(data).hexdigest() for name, data in app.items()} != receipt['sources']:
            raise ValueError('Las fuentes de Scope no coinciden con el recibo.')
        relay = archive.read('binaries/relay.bin')
        firmware = archive.read('binaries/sketch.ino.bin')
        for name, binary in (('relay', relay), ('firmware', firmware)):
            if hashlib.sha256(binary).hexdigest() != receipt['identity'][name+'_sha256']:
                raise ValueError('Binario alterado en el ZIP: '+name)
    return contract, receipt, app, relay


def install_initial(backend, package):
    """Run under the host board lock after proving V21 and other owners absent."""
    contract, receipt, sources, relay_bin = package
    board = Board(contract, serial=backend.serial)
    if board.serial != backend.serial:
        raise RuntimeError('UNOQ_SERIAL no coincide con el Q seleccionado.')
    relay = ProductionBackend({}, board=board)
    app_created = False
    relay_attempted = False
    relay_staged = False
    try:
        with tempfile.TemporaryDirectory(prefix='arduscopio-v21-install-') as directory:
            folder = Path(directory)
            board.local = folder/'oscilloscope'
            for name, data in sources.items():
                path = board.local/name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            print('2 de 3 · Verificando paquete y compilación para este Q…', flush=True)
            compiled = folder/'compiled'
            board.compile(compiled)
            firmware_hash = receipt['identity']['firmware_sha256']
            if hashlib.sha256((compiled/'sketch.ino.bin').read_bytes()).hexdigest() != firmware_hash:
                raise RuntimeError('El compilador del Q no reproduce el firmware del paquete V21.')
            # A clean Q can obtain the pinned BSP during this first compilation.
            verify_board(board)
            local_relay = folder/'unoq_stream'
            local_relay.write_bytes(relay_bin)
            board.shell('mkdir', relay.new_relay)
            relay_staged = True
            board.run('push', str(local_relay), relay.new_relay+'/unoq_stream')
            board.shell('chmod', '755', relay.new_relay+'/unoq_stream')
            if backend.sha(relay.new_relay+'/unoq_stream') != receipt['identity']['relay_sha256']:
                raise RuntimeError('El relay transferido al Q difiere del paquete V21.')
            print('3 de 3 · Importando Scope V21…', flush=True)
            board.create()
            app_created = True
            print('Compilando y cargando Scope V21…', flush=True)
            board.start(initial=True)
            remote_firmware = board.remote+'/.cache/sketch/sketch.ino.bin'
            if backend.sha(remote_firmware) != firmware_hash:
                raise RuntimeError('El firmware compilado por App Lab difiere del paquete V21.')
            print('Iniciando y verificando relay V21…', flush=True)
            relay_attempted = True
            relay.start_new_relay({}, {'candidate_identity': receipt['identity']})
        state = backend.preflight(receipt)
        return dict(identity=state['identity'], verification=backend.safe_profile(state['identity']))
    except Exception as failure:
        cleanup_errors = []
        if relay_staged and not relay_attempted:
            try:
                board.shell('rm', '-f', relay.new_relay+'/unoq_stream')
                board.shell('rmdir', relay.new_relay)
            except Exception as exc:
                cleanup_errors.append(str(exc))
        if relay_attempted and relay.new_relay_id is None:
            try:
                names = backend.remote('docker', 'ps', '-a', '--format', '{{.Names}}').splitlines()
                if contract['container'] in names:
                    info = backend.inspect(contract['container'])
                    if any(mount.get('Destination') == '/work/unoq_stream'
                           and mount.get('Source') == relay.new_relay+'/unoq_stream'
                           for mount in info.get('Mounts', [])):
                        relay.new_relay_id = info['Id']
                    else:
                        cleanup_errors.append('No se pudo identificar el relay creado por esta instalación.')
            except Exception as exc:
                cleanup_errors.append(str(exc))
        if relay.new_relay_id is not None:
            try:
                board.shell('docker', 'stop', '--time', '3', relay.new_relay_id)
            except Exception as exc:
                cleanup_errors.append(str(exc))
        if app_created:
            try:
                board.stop()
            except Exception as exc:
                cleanup_errors.append(str(exc))
        if cleanup_errors:
            raise RuntimeError(f'{failure}. Apagado incompleto: '+'. '.join(cleanup_errors)) from failure
        raise
