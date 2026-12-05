# Arduscopio Q · monitor V21

En el entorno de Python 3.13, desde la raíz del repositorio:

```sh
python monitor/v21/app.py
```

También se puede abrir con `python -m monitor.v21 --gui` o con
`arduscopio-q` después de instalar el paquete. **Demo** abre una señal local
de dos canales y permite recorrer la interfaz sin el UNO Q.
[Instalación y dependencias](../../README.md#cómo-instalar).

## Conectar el UNO Q

Seleccioná la placa por USB. Si Scope y el relay ya están activos, pulsá
**Conectar**. Para instalar en un Q con App Lab configurado usá **Preparar Q**
con el [ZIP incluido](../../scope-v21-install.zip). Podés elegir otro ZIP de la
misma edición con `ARDUSCOPIO_V21_INSTALL_PACKAGE`. La preparación verifica
que no haya otra adquisición ni apps activas.

Si una sesión dejó la pareja sin servicio, **Restablecer Q** recarga Scope y
el relay de la misma edición. Verifica la identidad y adquiere muestras a
tasa segura, con A0 apagado. Al terminar, pulsá **Conectar**.

El paquete de Zephyr 1.1.0 pasó la reinstalación desde el ZIP después de apartar
Scope y su relay en un Q preparado. Sigue pendiente la primera instalación
en un Q con imagen de fábrica. [Evidencia y alcance](../../docs/V21_REVISION_LANZAMIENTO.md).

## Uso y código

[Guía de funciones](../../docs/GUIA_FUNCIONES.md) ·
[Tasas de adquisición](../../docs/CONFIGURACION_ADQUISICION.md) ·
[Arquitectura del monitor](../../docs/MONITOR_TECNICO.md).

La aplicación se integra en [app.py](app.py). Los módulos `scope/` y
`analysis/` gestionan vistas y mediciones. `radio/`, `audio/`,
`synth/` y `dsp/` procesan las señales. `receiver/`, `io/` y
`q_support/` gestionan protocolo, sesión y preparación del Q.

El monitor busca ADB en `UNOQ_ADB`, en el PATH y en Arduino15 de macOS,
Linux o Windows. Se verificó la conexión física en macOS. Linux y
Windows tienen pruebas simuladas de búsqueda de ADB.

## Archivos y pruebas

Desde el repositorio, los diagnósticos van a `diagnosticos/resultados_v21`,
los registros de preparación a `diagnosticos/resultados_autoload_v21`,
las capturas a `capturas/v19` y el estado por placa a `.local/q`. En el
paquete instalado los archivos nuevos van a la carpeta de datos del usuario.
`ARDUSCOPIO_DATA_DIR` permite elegir otra ubicación.

Para ejecutar las pruebas locales desde el repositorio:

```sh
python -m monitor.v21 --self-test
```

La suite usa PySide6 en procesos aislados y puede abrir TCP local. Las
pruebas físicas se registran por separado en el
[informe de lanzamiento](../../docs/V21_REVISION_LANZAMIENTO.md).
