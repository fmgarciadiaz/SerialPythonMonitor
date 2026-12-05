"""Runtime paths for a checkout and an installed distribution."""
import os
from pathlib import Path
import sys

MODULE_ROOT = Path(__file__).resolve().parent
BUNDLED_ROOT = MODULE_ROOT / '_distribution'
RESOURCE_ROOT = BUNDLED_ROOT if BUNDLED_ROOT.is_dir() else MODULE_ROOT.parents[1]


def user_data_dir():
    if sys.platform == 'darwin':
        return Path.home() / 'Library' / 'Application Support' / 'Arduscopio Q'
    if os.name == 'nt':
        return Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local') / 'Arduscopio Q'
    return Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share') / 'arduscopio-q'


def project_data_dir():
    if (not os.environ.get('ARDUSCOPIO_DATA_DIR') and RESOURCE_ROOT != BUNDLED_ROOT
            and (RESOURCE_ROOT / 'arduino/v21/unoq.json').is_file()):
        return RESOURCE_ROOT
    return None


def data_dir():
    override = os.environ.get('ARDUSCOPIO_DATA_DIR')
    if override:
        return Path(override).expanduser().resolve()
    return project_data_dir() or user_data_dir()


def diagnostics_dir():
    project = project_data_dir()
    return project / 'diagnosticos/resultados_v21' if project else data_dir() / 'diagnosticos'


def preparation_logs_dir():
    project = project_data_dir()
    return project / 'diagnosticos/resultados_autoload_v21' if project else diagnostics_dir() / 'preparar_q'


def captures_dir():
    project = project_data_dir()
    return project / 'capturas/v19' if project else data_dir() / 'capturas'
