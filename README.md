# Arduscopio Q · Osciloscopio, generador y radio AM para UNO Q

Uso gratuito **no comercial**, con cita **«Arduscopio Q, Fernando Garcia Diaz»**.
Para uso comercial, contactar al autor. [Licencia](LICENSE.md) ·
[Dependencias y distribución](licencias/TERCEROS.md).

[![GitHub](https://img.shields.io/badge/GitHub-Arduscopio_Q-181717?logo=github)](https://github.com/fmgarciadiaz/SerialPythonMonitor)
[![Último commit](https://img.shields.io/github/last-commit/fmgarciadiaz/SerialPythonMonitor?logo=github)](https://github.com/fmgarciadiaz/SerialPythonMonitor/commits)
[![Stars](https://img.shields.io/github/stars/fmgarciadiaz/SerialPythonMonitor?style=flat&logo=github)](https://github.com/fmgarciadiaz/SerialPythonMonitor/stargazers)
![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Qt](https://img.shields.io/badge/GUI-PySide6%20%7C%20pyqtgraph-41CD52?logo=qt&logoColor=white)
![Arduino](https://img.shields.io/badge/Arduino-UNO%20Q-00979D?logo=arduino&logoColor=white)
![Firmware](https://img.shields.io/badge/Firmware-C%2FC%2B%2B%20%7C%20Zephyr-5965e0)

Conectá un circuito y mirá cómo cambia su voltaje. Después descubrí qué
frecuencias lo componen, medí cómo responde y usá el generador para probarlo.
También podés grabar señales, escuchar audio por la salida del instrumento o
crear sonidos con el sintetizador.

El monitor de computadora, el instrumento UNO Q y un programa de enlace trabajan
en conjunto: el monitor muestra y analiza, el microcontrolador toma y genera
señales, y el enlace transporta los datos entre ambos. La interfaz está hecha en
Python; el análisis usa herramientas numéricas y el microcontrolador ejecuta
conversiones sincronizadas por hardware.

Las capturas y animaciones son demostraciones sintéticas; no acreditan
validación física. [Arquitectura del sistema](docs/ARQUITECTURA.md) ·
[Versiones, fuentes y respaldos](docs/VERSIONES.md) ·
[Plan de trabajo](Plan%20de%20trabajo.md).

## V(t) · osciloscopio

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/monitor_vt.png">
  <img src="assets/monitor_vt.gif" alt="Arduscopio Q · V(t), señal cuadrada y respuesta RC simulada">
</picture>

[Ver imagen estática](assets/monitor_vt.png).

Conectá la entrada de un circuito y observá su voltaje a lo largo del tiempo. Escalas, posición, trigger y captura SINGLE ayudan a detenerte en la forma de onda que querés estudiar.

El selector ofrece hasta **2,50 MS/s en CH1 a 8 bits** en los perfiles de desarrollo. A esa tasa, Generador Radio admite salida de 20 kHz. La holgura sostenida sigue en evaluación.
[Tasas y alcance de las pruebas](docs/V21_MARGEN_ACTUAL.md).

[Controles y detalles de V(t)](docs/GUIA_FUNCIONES.md#vt).

## FFT · espectro de frecuencia

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/monitor_fft_spectrum.png">
  <img src="assets/monitor_fft_spectrum.gif" alt="Arduscopio Q · FFT con dos entradas sintéticas">
</picture>

[Ver imagen estática](assets/monitor_fft_spectrum.png).

La FFT convierte la forma de onda en una vista de sus frecuencias: así podés reconocer tonos, armónicos y cambios de amplitud. Elegí Spectrum, Power, Distortion o Transfer según qué quieras comparar.

[Controles y detalles de FFT](docs/GUIA_FUNCIONES.md#fft).

## Heatmap · evolución espectral

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/monitor_heatmap.png">
  <img src="assets/monitor_heatmap.gif" alt="Arduscopio Q · heatmap de dos canales sintéticos">
</picture>

[Ver imagen estática](assets/monitor_heatmap.png).

El heatmap apila espectros en el tiempo. Los colores ayudan a distinguir tonos que permanecen, barridos que se desplazan y cambios breves.

[Controles y detalles de Heatmap](docs/GUIA_FUNCIONES.md#heatmap).

## Bode · respuesta del circuito

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/monitor_bode.png">
  <img src="assets/monitor_bode.gif" alt="Arduscopio Q · Bode de un filtro RC simulado">
</picture>

[Ver imagen estática](assets/monitor_bode.png).

Aplicá una señal conocida y compará la entrada con la salida del circuito. Bode resume cuánto cambia la amplitud y el desfase a distintas frecuencias.

[Controles y detalles de Bode](docs/GUIA_FUNCIONES.md#bode).

## Generador · señales por A0

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/monitor_generator.png">
  <img src="assets/monitor_generator.gif" alt="Arduscopio Q · controles del generador y trazas de demostración">
</picture>

[Ver imagen estática](assets/monitor_generator.png).

Enviá un seno, una cuadrada, un triángulo o una rampa por A0. Podés recorrer un rango de frecuencias con un barrido o aplicar un pulso para observar cómo responde el circuito.

[Controles y detalles de Generador](docs/GUIA_FUNCIONES.md#generador).

## Wav · grabación y reproducción

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/monitor_wav.png">
  <img src="assets/monitor_wav.gif" alt="Arduscopio Q · panel Wav con trazas de demostración; sin reproducción física">
</picture>

[Ver imagen estática](assets/monitor_wav.png).

Guardá las dos entradas como archivo de audio o reproducí un WAV por A0. Elegí canal izquierdo, derecho o mezcla; la salida del instrumento es mono.

[Controles y detalles de WAV](docs/GUIA_FUNCIONES.md#wav).

## Synth · FM, ondas y modelos físicos

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/monitor_synth.png">
  <img src="assets/monitor_synth.gif" alt="Arduscopio Q · panel Synth con trazas de demostración; sin reproducción física">
</picture>

[Ver imagen estática](assets/monitor_synth.png).

Tocá desde el teclado en pantalla o conectá un controlador MIDI. Elegí un preset, ajustá la modulación FM o explorá los modelos físicos de guitarra y piano. La salida A0 admite hasta **20 voces a 40 kHz** o **25 a 20 kHz**.

[Controles y detalles de Synth](docs/GUIA_FUNCIONES.md#synth).

## RADIO · recepción AM y sintonía

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/monitor_radio_710.png">
  <img src="assets/monitor_radio_710.gif" alt="Arduscopio Q · simulación AM a 710 kHz y FFT recortada">
</picture>

[Ver imagen estática](assets/monitor_radio_710.png).

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/monitor_radio_equ.png">
  <img src="assets/monitor_radio_equ.gif" alt="Arduscopio Q · indicadores de audio del Generador Radio, demostración">
</picture>

[Ver imagen estática](assets/monitor_radio_equ.png).

Usá CH1 para recibir una señal AM, explorar la banda y sintonizar una portadora.
Con **Recortar radios** podés ver las emisoras detectadas lado a lado en la FFT.
Generador Radio lleva a A0 el audio demodulado, directo o filtrado, y muestra
en sus barras LED cómo se distribuye la energía de graves a agudos.

[Controles y detalles de Radio](docs/GUIA_FUNCIONES.md#radio).

## FILTER · procesamiento y comparación

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/monitor_filter.png">
  <img src="assets/monitor_filter.gif" alt="Arduscopio Q · FILTER con CH1 de demostración">
</picture>

[Ver imagen estática](assets/monitor_filter.png).

Compará CH1, CH2 o el audio de RADIO con su versión filtrada. El **Ecualizador**
ofrece seis faders de −12 a +12 dB, con frecuencias adaptadas a la fuente.
También podés elegir un filtro de corte o un preset para atenuar el zumbido de
50 o 60 Hz. Para escuchar el audio filtrado en A0, elegí **RADIO** como fuente
de Filtro y **FILTER** como entrada de Generador Radio.

[Controles y detalles de FILTER](docs/GUIA_FUNCIONES.md#filter).

## Cómo trabajan juntas las tres partes

- **Monitor en la computadora.** Dibuja las señales y permite analizarlas, grabarlas o configurar una salida.
- **Scope en el microcontrolador del UNO Q.** Temporizadores y DMA sostienen la adquisición de A2 y A3 y la generación por A0.
- **Relay en Linux, dentro del UNO Q.** Lleva las muestras al monitor y devuelve al microcontrolador los controles y bloques de audio.

Conectá las masas y llevá la señal que querés observar a A2/CH1; A3/CH2 sirve
como segundo canal. A0 es la salida del generador. Las entradas y la salida
comparten el rango nominal de 0 a 3,3 V.

[Cómo empezar](#empezar) · [Arquitectura y flujo de datos](docs/ARQUITECTURA.md) ·
[Detalles del monitor](docs/MONITOR_TECNICO.md) · [Cableado del UNO Q](docs/UNO_Q_TECNICO.md) ·
[Enlace de datos](docs/TRANSPORTE_TECNICO.md).

## Empezar

### Cómo instalar

Cloná el repositorio y entrá en su carpeta:

```sh
git clone https://github.com/fmgarciadiaz/SerialPythonMonitor.git
cd SerialPythonMonitor
```

Arduscopio Q usa Python 3.13. Si ya tenés tu entorno de Python 3.13 activado,
desde la raíz del repositorio ejecutá:

```sh
python -m pip install -r requirements.txt
python -m monitor.v21 --gui
```

Si necesitás crear el entorno con Conda:

```sh
conda env create -f monitor/v21/environment.yml
conda activate Python_3_13_DataScience
python -m monitor.v21 --gui
```

**Demo** permite recorrer la interfaz sin conectar una placa.

Para instalar el monitor en tu entorno de Python 3.13, también podés ejecutar
`python -m pip install .` y abrirlo con `arduscopio-q`. El paquete incluye
el ZIP del UNO Q. Si abrís el monitor desde el repositorio, las capturas y los
diagnósticos se guardan en el proyecto. El paquete instalado usa la carpeta de
datos del usuario. Podés elegir otra ubicación con `ARDUSCOPIO_DATA_DIR`.

#### Primera instalación en el UNO Q

1. Usá el [ZIP emparejado de esta edición](scope-v21-install.zip), incluido junto
   a este README. Contiene Scope y su relay. El perfil de Scope usa Arduino
   Zephyr 1.1.0.
2. Conectá el UNO Q por USB, con App Lab ya configurado y sin apps ni
   adquisiciones activas.
3. En Arduscopio Q, pulsá **Preparar Q**. El monitor verifica el paquete, importa
   Scope, carga el firmware en el microcontrolador y configura el relay en su
   contenedor de Linux.
4. Cuando termine la preparación, pulsá **Conectar** para empezar a adquirir.

El flujo de primera instalación se probó con el paquete anterior, en un Q con
App Lab configurado y sin Scope instalado. El paquete actual se verificó en una
migración. Sigue pendiente la prueba de primera instalación en un Q de fábrica.
Las tasas más altas siguen en evaluación experimental.
[Guía de conexión y preparación](monitor/v21/README.md) ·
[Versiones y respaldos](docs/VERSIONES.md).

Si el flujo se detiene y ya no permite conectar, consultá
[cómo restablecer la pareja actual](monitor/v21/README.md).

## Carpetas

| Carpeta | Contenido |
|---|---|
| [monitor](monitor/README.md) | Aplicación Python y receptor del PC |
| [arduino](arduino/README.md) | Sketch MCU, app MPU y relay de cada pareja |
| [transport](transport/README.md) | Herramientas y contratos de transporte compartidos |
| tools | Instalación, compilación y administración del Q |
| [docs](docs/README.md) | Guías técnicas e historia |
| [diagnosticos](diagnosticos/README.md) | Ensayos, informes y resultados físicos |
| [capturas](capturas/README.md) | Grabaciones e inventario de limpieza |
| audios | Archivos de audio para reproducción |
| [respaldos](respaldos/README.md) | Copias de fuentes y aplicaciones del Q |
| experimentos | Variantes aisladas y evidencia de desarrollo |

Las fuentes históricas se conservan en las carpetas `historico` de cada módulo.
Los entornos locales y cachés no forman parte de las fuentes.

## Documentación y validación

[Índice técnico](docs/README.md) · [Plan de trabajo](Plan%20de%20trabajo.md) ·
[Continuación](%23%20Continuar%20desde%20donde%20quedaste.md) ·
[Validación y límites](docs/VALIDACION_CIERRE.md) · [Ensayos WAV](docs/WAV_TASAS.md) ·
[Revisión de lanzamiento](docs/V21_REVISION_LANZAMIENTO.md).

## Versiones y documentación

[Versiones, respaldos pareados y fuentes archivadas](docs/VERSIONES.md) ·
[Documentación técnica](docs/README.md) · [Historia del proyecto](docs/HISTORIA.md) ·
[Plan de trabajo](Plan%20de%20trabajo.md).
