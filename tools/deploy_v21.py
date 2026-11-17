"""Read-only preflight for the independent V21 deployment."""
import json,shlex,subprocess,sys,tempfile,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from monitor.v20.board_owner import board_owner
from monitor.v20.q_support.board import source_files
ADB='/Users/fmgarciadiaz/Library/Arduino15/packages/arduino/tools/adb/32.0.0/adb'
def adb(serial,*args):
 return subprocess.check_output([ADB,'-s',serial,*args],text=True,stderr=subprocess.STDOUT)
def shell(serial,*args):return adb(serial,'shell',shlex.join(args))
def main():
 serial='1060031107'
 with board_owner(serial,'V21 installation'):
  # Deployment is forbidden while a desktop receiver owns the TCP connection.
  connections=shell(serial,'sh','-c','ss -tn state established | grep ":8766" || true')
  if connections.strip():raise RuntimeError('Cerrar monitor antes de instalar V21: TCP activo')
  names=shell(serial,'docker','ps','--format','{{.Names}}').splitlines()
  app='scope-v20-20261031-225916-main-1'
  if set(names)!={app,'serialmonitor-usb-stream-v20'}:raise RuntimeError('Estado Q inesperado: '+repr(names))
  exists=shell(serial,'python3','-c','import os;print(os.path.lexists("/home/arduino/ArduinoApps/scope-v21"))').strip()
  if exists!='False':raise RuntimeError('V21 ya existe; revisar antes de sobrescribir')
  print(json.dumps(dict(preflight=True,serial=serial,active=names)),flush=True)
  remote='/home/arduino/ArduinoApps/scope-v21'
  stage='/home/arduino/.cache/serialmonitor/v21-initial'
  # Preserve existing apps; only create previously absent V21 paths.
  shell(serial,'mkdir','-p',stage)
  with tempfile.TemporaryDirectory() as temp:
   archive=Path(temp)/'sources.zip'
   with zipfile.ZipFile(archive,'w') as z:
    for group,folder in [('app',ROOT/'arduino/v21/oscilloscope'),('relay',ROOT/'arduino/v21/relay')]:
     for f in source_files(folder):z.write(f,group+'/'+f.relative_to(folder).as_posix())
   adb(serial,'push',str(archive),stage+'/sources.zip')
  shell(serial,'python3','-c','import zipfile,sys;zipfile.ZipFile(sys.argv[1]+"/sources.zip").extractall(sys.argv[1])',stage)
  print('Compilando relay V21',flush=True)
  shell(serial,'docker','run','--rm','--user','0:0','-v',stage+'/relay:/build','q-gcc','cc','-O2','-std=c11','-Wall','-Wextra','/build/unoq_config_stream.c','-lm','-o','/build/unoq_stream')
  shell(serial,'cp','-a',stage+'/app',remote)
  shell(serial,'docker','stop','--time','3','serialmonitor-usb-stream-v20')
  shell(serial,'arduino-app-cli','app','stop','/home/arduino/ArduinoApps/scope-v20-20261031-225916')
  shell(serial,'gpioset','-c','gpiochip1','-t0','38=0')
  try:shell(serial,'gpioset','-c','gpiochip1','-t0','70=1')
  finally:shell(serial,'gpioset','-c','gpiochip1','-t0','38=1')
  print('Compilando y cargando Scope V21',flush=True)
  shell(serial,'arduino-app-cli','app','start',remote)
  shell(serial,'docker','run','-d','--name','serialmonitor-usb-stream-v21','--net','host','--user','0:0','--cap-add','SYS_NICE','--security-opt','no-new-privileges','--device','/dev/spidev0.0:/dev/spidev0.0:rw','--device','/dev/gpiochip1:/dev/gpiochip1:rw','-v',stage+'/relay/unoq_stream:/work/unoq_stream:ro','--mount','type=bind,src=/sys/devices/system/cpu/cpufreq/policy0/scaling_governor,dst=/scope_cpu_governor','--entrypoint','/work/unoq_stream','ghcr.io/arduino/app-bricks/python-apps-base:0.12.0')
  print(shell(serial,'docker','ps','--format','{{.Names}}'),flush=True)
if __name__=='__main__':main()
