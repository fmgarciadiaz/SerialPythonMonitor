"""Export a verified V21 candidate bundle for first-install qualification."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import zipfile

from monitor.v21.q_support.board import Board
from monitor.v21.q_support.board_owner import board_owner
from monitor.v21.q_support.recovery import RecoveryBackend
from monitor.v21.q_support.working_pair import RECEIPT, ROOT


def sha(data):
    return hashlib.sha256(data).hexdigest()


def assemble(output, manifest, receipt, files, binaries, tools_contract):
    """Validate all candidate bytes before creating the ZIP."""
    for name, expected in manifest['files_sha256'].items():
        if sha(files[name]) != expected:
            raise ValueError(f'Fuente distinta del manifiesto: {name}')
    app_sources = {name.removeprefix('oscilloscope/'): sha(data) for name, data in files.items()
                   if name.startswith('oscilloscope/')}
    if app_sources != receipt['sources']:
        raise ValueError('Las fuentes de Scope V21 no coinciden con el recibo instalado.')
    for name, key in (('sketch.ino.bin', 'firmware_sha256'), ('relay.bin', 'relay_sha256')):
        if sha(binaries[name]) != receipt['identity'][key]:
            raise ValueError(f'Binario distinto del recibo: {name}')
    with zipfile.ZipFile(output, 'x', zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(files.items()):
            archive.writestr(f'sources/{name}', data)
        for name, data in sorted(binaries.items()):
            archive.writestr(f'binaries/{name}', data)
        for name, data in (('manifest.json', manifest), ('installed_pair.json', receipt),
                           ('unoq.json', tools_contract)):
            archive.writestr(name, json.dumps(data, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    root = ROOT / 'arduino/v21'
    manifest = json.loads((root / 'manifest.json').read_text())
    contract = json.loads((root / 'unoq.json').read_text())
    board = Board(dict(contract, serial=args.serial))
    with board_owner(args.serial, 'Empaquetar V21'), tempfile.TemporaryDirectory() as directory:
        receipt = json.loads(RECEIPT.read_text())
        baseline = RecoveryBackend(args.serial).preflight()
        binaries = {}
        for filename, key in (('sketch.ino.bin', 'firmware'), ('relay.bin', 'relay_binary')):
            target = Path(directory) / filename
            board.run('pull', baseline[key], str(target), capture=True)
            binaries[filename] = target.read_bytes()
        files = {name: (root / name).read_bytes() for name in manifest['files_sha256']}
        # Documentation and host-specific hints do not belong to the board payload.
        portable_contract = {key: contract[key] for key in ('name', 'remote_app', 'fqbn',
                             'ready_boot', 'container', 'tcp_port', 'memory_contract')}
        assemble(args.output, manifest, receipt, files, binaries, portable_contract)
    print(f'Paquete candidato V21 verificado: {args.output}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
