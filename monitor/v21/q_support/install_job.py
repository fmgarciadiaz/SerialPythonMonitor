"""Board-side V21 paired installation; restore automatically unless committed."""
import fcntl
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

folder = Path(sys.argv[1])
app = '/home/arduino/ArduinoApps/scope-v21'
relay = 'serialmonitor-usb-stream-v21'
firmware = Path(app) / '.cache/sketch/sketch.ino.bin'
baseline_sha, candidate_sha = sys.argv[2:4]
sketch = Path(app) / 'sketch/sketch.ino'
headers = json.loads((folder / 'headers.json').read_text())
if (not isinstance(headers, list) or
        any(not isinstance(name, str) or Path(name).name != name or not name.endswith('.h')
            for name in headers) or len(set(headers)) != len(headers)):
    raise ValueError('Invalid staged header list')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def state(phase):
    temporary = folder / 'status.tmp'
    temporary.write_text(json.dumps({'phase': phase}))
    temporary.replace(folder / 'status.json')


def run(*command):
    subprocess.run(command, check=True)


def restart(binary, expected, source):
    if digest(binary) != expected:
        raise RuntimeError('Unexpected firmware hash')
    run('docker', 'stop', '--time', '3', relay)
    run('arduino-app-cli', 'app', 'stop', app)
    if (folder / 'candidate.relay').exists():
        relay_source = next(Path(m['Source']) for m in json.loads(subprocess.check_output(['docker','inspect',relay],text=True))[0]['Mounts'] if m['Destination']=='/work/unoq_stream')
        if relay_source.name != 'unoq_stream':
            raise RuntimeError('Unexpected relay mount')
        chosen = folder / ('candidate.relay' if source.name == 'candidate.ino' else 'baseline.relay')
        run('docker', 'run', '--rm', '--user', '0:0',
            '--entrypoint', '/bin/cp', '-v', str(folder)+':/trial:ro',
            '-v', str(relay_source.parent)+':/relay', 'q-gcc',
            '/trial/'+chosen.name, '/relay/'+relay_source.name)
    sketch.write_bytes(source.read_bytes())
    for name in headers:
        candidate_file = folder / ('candidate.' + name)
        if not candidate_file.exists():
            continue
        target = sketch.with_name(name)
        if source.name == 'candidate.ino':
            target.write_bytes(candidate_file.read_bytes())
        else:
            original = folder / ('baseline.' + name)
            if original.exists(): target.write_bytes(original.read_bytes())
            else: target.unlink(missing_ok=True)
    temporary = firmware.with_suffix('.spi-timing-tmp')
    temporary.write_bytes(binary.read_bytes())
    temporary.replace(firmware)
    run('gpioset', '-c', 'gpiochip1', '-t0', '38=0')
    try:
        run('gpioset', '-c', 'gpiochip1', '-t0', '70=1')
    finally:
        run('gpioset', '-c', 'gpiochip1', '-t0', '38=1')
    run('arduino-app-cli', 'app', 'start', app, '--no-prepare')
    if digest(firmware) != expected:
        raise RuntimeError('Launcher changed the staged binary')
    run('docker', 'start', relay)


def main():
    with open('/tmp/serialmonitor-v21-recovery.lock', 'a+') as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        candidate = folder / 'candidate.bin'
        backup = folder / 'baseline.bin'
        if digest(firmware) != baseline_sha or digest(candidate) != candidate_sha:
            raise RuntimeError('Preflight firmware hashes differ')
        connections = subprocess.check_output(
            ['ss', '-Htn', 'state', 'established', 'sport', '=', ':8766'])
        if connections.strip():
            raise RuntimeError('Another monitor is connected')
        with backup.open('xb') as out:
            out.write(firmware.read_bytes())
        source_backup = folder / 'baseline.ino'
        with source_backup.open('xb') as out:
            out.write(sketch.read_bytes())
        for name in headers:
            target = sketch.with_name(name)
            if not (folder / ('candidate.' + name)).is_file():
                raise RuntimeError('Missing staged header: '+name)
            if target.exists():
                with (folder / ('baseline.' + name)).open('xb') as out:
                    out.write(target.read_bytes())
        if (folder / 'candidate.relay').exists():
            mounts = json.loads(subprocess.check_output(['docker','inspect',relay],text=True))[0]['Mounts']
            paths = [Path(m['Source']) for m in mounts if m['Destination']=='/work/unoq_stream']
            if len(paths)!=1 or not str(paths[0]).startswith('/home/arduino/.cache/serialmonitor/'):
                raise RuntimeError('Unexpected relay mount')
            with (folder/'baseline.relay').open('xb') as out:
                out.write(paths[0].read_bytes())
        state('loading')
        committed=False
        try:
            restart(candidate, candidate_sha, folder / 'candidate.ino')
            state('ready')
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline and not (folder / 'stop').exists() and not (folder / 'commit').exists():
                time.sleep(.25)
            if (folder / 'commit').exists() and not (folder / 'stop').exists():
                state('committed')
                committed=True
        finally:
            if not committed:
                state('restoring')
                restart(backup, baseline_sha, source_backup)
                state('restored')


if __name__ == '__main__':
    main()
