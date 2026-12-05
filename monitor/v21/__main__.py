"""Arduscopio Q desktop entrypoint; never opens the Q automatically."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path


def main(argv=None):
    parser=argparse.ArgumentParser(description='Arduscopio Q: adquisición en un proceso separado')
    parser.add_argument('--self-test',action='store_true',help='Run offline tests, including localhost TCP')
    parser.add_argument('--gui',action='store_true',help='Abrir Arduscopio Q; conecta sólo por acción del usuario')
    args=parser.parse_args(argv)
    if args.gui:
        try:
            from monitor.v21.app import main as gui_main
        except (ImportError, RuntimeError, OSError) as exc:
            print(f'No se pudo iniciar Arduscopio Q. Usá Python 3.13 con '
                  f'las dependencias de Arduscopio Q instaladas. Detalle: {exc}', file=sys.stderr)
            return 1
        return gui_main()
    if args.self_test:
        os.environ['PYQTGRAPH_QT_LIB']='PySide6'
        # Qt objects from independent GUI fixtures must not share one process.
        root=Path(__file__).resolve().parents[2]
        env=dict(os.environ)
        env.setdefault('QT_QPA_PLATFORM','offscreen')
        paths = sorted((root/'tests/v21').glob('test_*.py'))
        if not paths:
            print('El autodiagnóstico requiere el repositorio con tests/v21. El paquete instalado solo incluye la aplicación.', file=sys.stderr)
            return 1
        failed=[]
        for path in paths:
            module='.'.join(path.relative_to(root).with_suffix('').parts)
            result=subprocess.run([sys.executable,'-X','faulthandler','-m','unittest',module],cwd=root,env=env)
            if result.returncode:failed.append(module)
        if failed:print('Módulos con fallos: '+', '.join(failed),file=sys.stderr)
        return int(bool(failed))
    print(json.dumps(dict(version=21,binding='PySide6',stage='experimental-integrated',gui_integrated=True,
                          physical_q_enabled=True,firmware_changes=True),indent=2))
    return 0


def launch():
    return main(sys.argv[1:] or ['--gui'])


if __name__=='__main__':raise SystemExit(main())
