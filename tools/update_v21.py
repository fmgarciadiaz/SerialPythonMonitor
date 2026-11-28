"""Update the running V21 pair on UNO Q with current sources."""
import json
import shlex
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from monitor.v20.board_owner import board_owner
from monitor.v20.q_support.board import source_files

ADB = '/Users/fmgarciadiaz/Library/Arduino15/packages/arduino/tools/adb/32.0.0/adb'

def adb(serial, *args):
    return subprocess.check_output([ADB, '-s', serial, *args], text=True, stderr=subprocess.STDOUT)

def shell(serial, *args):
    return adb(serial, 'shell', shlex.join(args))

def main():
    serial = '1060031107'
    with board_owner(serial, 'V21 update'):
        connections = shell(serial, 'sh', '-c', 'ss -tn state established | grep ":8766" || true')
        if connections.strip():
            raise RuntimeError('Cerrar el monitor GUI antes de actualizar V21: conexión TCP activa en :8766')

        remote = '/home/arduino/ArduinoApps/scope-v21'
        stage = '/home/arduino/.cache/serialmonitor/v21-initial'
        shell(serial, 'mkdir', '-p', stage)

        print('1. Empaquetando y transfiriendo fuentes V21 a la placa...', flush=True)
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / 'sources.zip'
            with zipfile.ZipFile(archive, 'w') as z:
                for group, folder in [('app', ROOT / 'arduino/v21/oscilloscope'), ('relay', ROOT / 'arduino/v21/relay')]:
                    for f in source_files(folder):
                        z.write(f, group + '/' + f.relative_to(folder).as_posix())
            adb(serial, 'push', str(archive), stage + '/sources.zip')

        shell(serial, 'python3', '-c',
              'import zipfile,sys;zipfile.ZipFile(sys.argv[1]+"/sources.zip").extractall(sys.argv[1])', stage)

        print('2. Compilando relay V21 en el contenedor q-gcc...', flush=True)
        shell(serial, 'docker', 'run', '--rm', '--user', '0:0', '-v', stage + '/relay:/build', 'q-gcc',
              'cc', '-O2', '-std=c11', '-Wall', '-Wextra', '/build/unoq_config_stream.c', '-lm', '-o', '/build/unoq_stream')

        print('3. Deteniendo relay y app anteriores...', flush=True)
        shell(serial, 'docker', 'rm', '-f', 'serialmonitor-usb-stream-v21')
        shell(serial, 'arduino-app-cli', 'app', 'stop', remote)

        print('4. Actualizando fuentes en ArduinoApps/scope-v21...', flush=True)
        shell(serial, 'cp', '-a', stage + '/app/.', remote)

        print('5. Ejecutando pulso de reset de hardware...', flush=True)
        shell(serial, 'gpioset', '-c', 'gpiochip1', '-t0', '38=0')
        try:
            shell(serial, 'gpioset', '-c', 'gpiochip1', '-t0', '70=1')
        finally:
            shell(serial, 'gpioset', '-c', 'gpiochip1', '-t0', '38=1')

        time.sleep(1)

        print('6. Compilando e iniciando Scope V21 en el MCU...', flush=True)
        shell(serial, 'arduino-app-cli', 'app', 'start', remote)

        print('7. Lanzando contenedor de relay serialmonitor-usb-stream-v21...', flush=True)
        shell(serial, 'docker', 'run', '-d', '--name', 'serialmonitor-usb-stream-v21',
              '--net', 'host', '--user', '0:0', '--cap-add', 'SYS_NICE',
              '--security-opt', 'no-new-privileges',
              '--device', '/dev/spidev0.0:/dev/spidev0.0:rw',
              '--device', '/dev/gpiochip1:/dev/gpiochip1:rw',
              '-v', stage + '/relay/unoq_stream:/work/unoq_stream:ro',
              '--mount', 'type=bind,src=/sys/devices/system/cpu/cpufreq/policy0/scaling_governor,dst=/scope_cpu_governor',
              '--entrypoint', '/work/unoq_stream',
              'ghcr.io/arduino/app-bricks/python-apps-base:0.12.0')

        time.sleep(2)
        logs = shell(serial, 'docker', 'logs', '--tail', '10', 'serialmonitor-usb-stream-v21')
        print('Logs del relay V21 tras inicio:\n' + logs, flush=True)
        print('¡Scope V21 actualizado y corriendo con éxito en la placa!', flush=True)

if __name__ == '__main__':
    main()
