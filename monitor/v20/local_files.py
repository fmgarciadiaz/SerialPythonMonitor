"""Bounded materialization of cloud-only macOS files before hardware I/O."""
import json
from pathlib import Path
import subprocess
import sys
import time

DATALESS=0x40000000

def cloud_only(paths):
    result=[]
    for path in paths:
        path=Path(path)
        try:flags=getattr(path.stat(),'st_flags',0)
        except FileNotFoundError:continue  # Existing hash/read checks report missing proof.
        if flags&DATALESS:result.append(path)
    return result

def request_download(paths):
    # No shell: JSON paths are data passed to Foundation, never commands.
    code="ObjC.import('Foundation'); var paths="+json.dumps([str(p.resolve()) for p in paths])+"; var ok=0; for(var i=0;i<paths.length;i++){if($.NSFileManager.defaultManager.startDownloadingUbiquitousItemAtURLError($.NSURL.fileURLWithPath(paths[i]),null))ok++;} console.log(ok);"
    subprocess.run(['osascript','-l','JavaScript','-e',code],check=True,
                   stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=3)

def require_local(paths,timeout=10,*,platform=None,request=None,cold=None,clock=time.monotonic,sleep=time.sleep):
    if (sys.platform if platform is None else platform)!='darwin':return
    cold=cloud_only if cold is None else cold
    remaining=cold(list(paths))
    if not remaining:return
    deadline=clock()+timeout
    try:(request_download if request is None else request)(remaining)
    except (OSError,subprocess.SubprocessError) as exc:
        raise RuntimeError('Hay archivos V20 sólo en iCloud y no se pudo solicitar su descarga. En Finder elegir Mantener descargado para el proyecto; después volver a Conectar. El Q no se reinició.') from exc
    while remaining:
        if clock()>=deadline:
            raise RuntimeError(f'Esperando descarga local de {len(remaining)} archivos V20 de iCloud. Volver a Conectar cuando termine o elegir Mantener descargado en Finder. El Q no se reinició.')
        sleep(.05);remaining=cold(remaining)
