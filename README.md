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

**Arduscopio Q** transforma un Arduino UNO Q y una computadora en un
**osciloscopio digital de hasta 2,5 millones de muestras por segundo (MS/s)**
en CH1 a 8 bits, con un generador de señales y herramientas de análisis. Podés
ver cómo cambia el voltaje de un circuito, identificar sus frecuencias con la
FFT, seguirlas en el tiempo con un mapa de calor y medir con Bode cómo responde
el circuito a distintas frecuencias.

La salida **A0** permite generar ondas, pulsos y barridos para probar circuitos.
También podés grabar las entradas en WAV, reproducir archivos WAV por A0 o
tocar el sintetizador integrado desde el teclado en pantalla o un controlador
MIDI.

La velocidad de captura también permite usarlo como **sintonizador digital AM**.
Con una antena conectada a **CH1 (A2)**, el monitor puede escanear la banda,
detectar emisoras y sintonizar la que elijas. El demodulador extrae el audio de
la señal AM para que puedas analizarlo, filtrarlo y escucharlo en la computadora
o enviarlo a A0.

## Cómo funciona

```mermaid
flowchart LR
    subgraph INPUT["Fuentes de señal"]
        direction TB
        CIR["⎍ Circuito bajo prueba"]
        ANT["📡 Antena AM"]
        LINE["♫ Audio de línea"]
    end

    subgraph Q["Arduino UNO Q"]
        direction LR
        A2["A2 · CH1<br/>0–3,3 V"]
        A3["A3 · CH2<br/>0–3,3 V"]
        MCU["Microcontrolador STM32<br/>ADC + temporizador + DMA"]
        CPU["Procesador Linux<br/>Relay en contenedor"]
        A0["A0 · DAC<br/>0–3,3 V nominales"]
        A2 --> MCU
        A3 --> MCU
        MCU -->|SPI + READY| CPU
        MCU --> A0
    end

    CIR --> A2
    CIR --> A3
    ANT --> A2
    LINE --> A2
    LINE --> A3
    CPU -->|"Cable USB · TCP vía ADB"| PC["▣ Computadora<br/>Monitor Python · Arduscopio Q"]
    A0 -->|"Señal y GND · entrada ≥ 5 kΩ"| SPK["🔊 Parlante activo<br/>Entrada de línea"]

    classDef source fill:#172c36,stroke:#428c97,color:#e4f5f5
    classDef pin fill:#193d3b,stroke:#55a899,color:#e4f5f5
    classDef engine fill:#20354e,stroke:#638cc0,color:#edf5ff
    classDef monitor fill:#293453,stroke:#8393ce,color:#edf5ff
    class CIR,ANT,LINE source
    class A2,A3,A0 pin
    class MCU,CPU engine
    class PC,SPK monitor
```

**Una entrada:** conectá la señal a **A2 (CH1)** y seleccioná un perfil **CH1**.
Para radio AM, conectá la antena a esa misma entrada.

**Dos entradas:** conectá la primera señal a **A2 (CH1)** y la segunda a
**A3 (CH2)**. Seleccioná un perfil **dual**. Usá **GND** como referencia común.

| Resolución | Una entrada (CH1) | Dos entradas (por canal) |
| --- | ---: | ---: |
| 8 bits | 2.500.000 S/s | 632.411 S/s |
| 10 bits | 1.428.571 S/s | 519.480 S/s |
| 12 bits | 1.176.470 S/s | 437.158 S/s |
| 14 bits | 1.025.641 S/s | 363.636 S/s |
| 16 bits | 150.943 S/s | 76.226 S/s |

Tasas máximas del catálogo SPI en muestras por segundo. [Perfiles y condiciones de uso](docs/CONFIGURACION_ADQUISICION.md).

| Pin | Tensión respecto de GND | Conexión |
| --- | --- | --- |
| **A2 y A3 · entradas ADC** | **0 a 3,3 V**, incluidos los picos | Acondicioná el audio de línea para mantenerlo dentro del rango. |
| **A0 · salida DAC** | **0 a 3,3 V nominales** | Entrada de línea del parlante activo, acoplada en CA y de **5 kΩ o más**. |

[Hoja de especificaciones del Arduino UNO Q](https://docs.arduino.cc/resources/datasheets/ABX00162-datasheet.pdf) ·
[Hoja de especificaciones del STM32U585, características del DAC](https://www.st.com/resource/en/datasheet/stm32u585ai.pdf#page=256).

1. **El microcontrolador toma las muestras.** El sketch `.ino` de Scope se
   compila con Arduino para UNO Q sobre Zephyr 1.1.0. Un temporizador dispara
   el ADC que digitaliza **CH1 (A2)** y **CH2 (A3)** según el perfil elegido.
   El DMA copia las muestras a memoria sin que el micro tenga que moverlas
   una por una. Desde allí se envían en bloques por SPI al procesador Linux
   del propio UNO Q.
2. **El relay las lleva a la computadora.** Corre en un contenedor en el Linux
   de la placa. Usa la señal READY del microcontrolador para sincronizar el
   intercambio por SPI, comprueba los bloques y envía los datos por TCP.
   El monitor accede a esa conexión a través del cable USB mediante ADB.
3. **El monitor Python muestra y analiza.** Recibe las muestras para dibujar
   las formas de onda, calcular espectros o demodular radio AM. El enlace
   también funciona en sentido inverso. Por ahí viajan los cambios de
   configuración y los bloques de audio que el DAC del microcontrolador
   convierte en señal analógica en **A0**.

[Arquitectura del sistema](docs/ARQUITECTURA.md) ·
[Guía de funciones](docs/GUIA_FUNCIONES.md).

Las capturas y animaciones de abajo muestran señales de demostración.

## V(t) · osciloscopio

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/monitor_vt.png">
  <img src="assets/monitor_vt.gif" alt="Arduscopio Q · V(t), señal cuadrada y respuesta RC simulada">
</picture>

[Ver imagen estática](assets/monitor_vt.png).

Conectá la entrada de un circuito y observá su voltaje a lo largo del tiempo. Escalas, posición, trigger y captura SINGLE ayudan a detenerte en la forma de onda que querés estudiar.

El selector llega a **2,50 MS/s en CH1 a 8 bits**. A esa tasa, Generador Radio usa A0 a 20 kHz. Los límites en dual y con más bits dependen del perfil.
[Tasas y alcance de las pruebas](docs/CONFIGURACION_ADQUISICION.md).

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

Conectá una antena a **CH1 (A2)** a través de su etapa de entrada y usá
**Scan** para buscar emisoras AM. En **FFT → Radio**, activá **Recortar radios**
para ver las emisoras detectadas y sus bandas laterales lado a lado. Hacé clic
en una de ellas para sintonizarla.

Al dar **Play** en el panel **RADIO**, el monitor demodula la emisora sintonizada
y recupera su audio. **Generador → Radio** lo envía por **A0**, directamente
desde RADIO o después de procesarlo con FILTER. Las barras LED muestran el
nivel de cada banda de audio, de graves a agudos.

[Cómo armar y conectar una antena AM](docs/ANTENA_AM.md) ·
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
python monitor/v21/app.py
```

Si necesitás crear el entorno con Conda:

```sh
conda env create -f monitor/v21/environment.yml
conda activate Python_3_13_DataScience
python monitor/v21/app.py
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

Probamos el paquete actual en un Q con App Lab configurado, retirando primero
Scope y su relay con respaldo. Preparar Q volvió a instalar la pareja y verificó
la adquisición. Sigue pendiente la prueba en un Q con imagen de fábrica.
[Guía de conexión y preparación](monitor/v21/README.md).

Si el flujo se detiene y ya no permite conectar, consultá
[cómo restablecer la pareja actual](monitor/v21/README.md).

## Documentación

| Buscás | Abrí |
|---|---|
| Cómo usar cada panel | [Guía de funciones](docs/GUIA_FUNCIONES.md) |
| Cómo trabaja el monitor | [Monitor](monitor/README.md) · [Procesamiento y dibujo](docs/MONITOR_TECNICO.md) |
| Qué se carga en el UNO Q | [Scope y relay](arduino/README.md) · [Cableado y memoria](docs/UNO_Q_TECNICO.md) |
| Cómo viajan los datos | [Arquitectura](docs/ARQUITECTURA.md) · [Transporte](docs/TRANSPORTE_TECNICO.md) |
| Cuáles son las tasas y qué se probó | [Perfiles de adquisición](docs/CONFIGURACION_ADQUISICION.md) · [Revisión de lanzamiento](docs/V21_REVISION_LANZAMIENTO.md) |
| Dónde está cada componente | [Mapa del proyecto](docs/ORGANIZACION.md) · [Índice técnico](docs/README.md) |

[Histórico de versiones y respaldos](docs/historico/README.md).
