"""Stage the verified Q resources alongside the V21 modules in a wheel."""
from pathlib import Path
import shutil
from zipfile import ZipFile

from setuptools import setup
from setuptools.command.build_py import build_py


class BuildMonitor(build_py):
    def run(self):
        super().run()
        root = Path(self.build_lib) / 'monitor' / 'v21' / '_distribution'
        scope = root / 'arduino' / 'v21'
        scope.mkdir(parents=True, exist_ok=True)
        bundle = Path('scope-v21-install.zip')
        shutil.copyfile(bundle, root / bundle.name)
        for name in ('manifest.json', 'unoq.json'):
            shutil.copyfile(Path('arduino/v21') / name, scope / name)
        with ZipFile(bundle) as archive:
            for entry in archive.namelist():
                if not entry.startswith('sources/'):
                    continue
                relative = Path(entry.removeprefix('sources/'))
                if relative.is_absolute() or '..' in relative.parts:
                    raise ValueError(f'Ruta inválida en el paquete de Scope: {entry}')
                target = scope / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read(entry))


setup(cmdclass={'build_py': BuildMonitor})
