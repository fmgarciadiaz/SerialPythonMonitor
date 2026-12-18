# Guía de funciones de V21

[Volver a la presentación](../README.md) · [Especificaciones y límites](CAPACIDADES.md) · [Índice técnico](README.md)

Esta guía explica los controles en términos de uso. Las imágenes de la landing
son demostraciones; consultá [revisión de lanzamiento](V21_REVISION_LANZAMIENTO.md) y los
informes enlazados en el índice técnico para conocer evidencia y condiciones.

## Retomar la configuración

Al cerrar normalmente se guardan la posición y el tamaño de la ventana,
los paneles elegidos y sus ajustes. Al abrir, el monitor recupera esa
configuración una vez. Si se cierra a la fuerza o se cuelga antes del próximo
cierre normal, el siguiente arranque usa los valores por defecto. Los
resultados de Scan y las muestras adquiridas quedan fuera del guardado.
El monitor abre desconectado y con la reproducción detenida.

<a id="vt"></a>

## V(t)

La vista temporal muestra voltaje frente a tiempo para CH1 y CH2. Ajustá la
escala y posición para encuadrar la señal; RUN actualiza la vista, STOP la
congela y SINGLE espera un evento. El trigger ayuda a que una forma repetitiva
quede estable. Las mediciones automáticas incluyen máximos, mínimos, pico a
pico, RMS, promedio y frecuencia estimada.

[Controles y adquisición](../monitor/v21/README.md) · [Cableado y entradas](UNO_Q_TECNICO.md)

<a id="fft"></a>

## FFT

La vista espectral ayuda a reconocer frecuencias presentes en una señal.
Spectre muestra amplitud, Power presenta potencia, Distort estima armónicos
y Transfer compara canales. Radio permite recortar alrededor de las emisoras
detectadas con el ancho de banda elegido. Tamaño de bloque, ventana y escala cambian la
lectura; la resolución depende de la frecuencia de muestreo y del tamaño FFT.

[Modos, unidades y límites](FFT_ANALISIS.md) · [Controles del monitor](MONITOR_TECNICO.md)

<a id="heatmap"></a>

## Heatmap

El heatmap apila espectros sucesivos: frecuencia ocupa un eje, tiempo el otro y
el color representa amplitud. Sirve para reconocer barridos, tonos persistentes
y transitorios. La duración visible depende de la configuración de historia.

[Análisis y controles](MONITOR_TECNICO.md)

<a id="bode"></a>

## Bode

Bode compara una señal de referencia X con una respuesta Y. Presenta ganancia y
fase según la frecuencia. Los modos Tonos, Pulso y Sweep/Chirp permiten medir
respuesta estable, transitorio o barrido; elegí las fuentes en el panel antes
de iniciar la captura. Una curva útil requiere señales con nivel suficiente.

[Descripción técnica y límites](MONITOR_TECNICO.md) · [Cableado de dos canales](UNO_Q_TECNICO.md)

<a id="generador"></a>

## Generador

El generador entrega señales en A0. Seleccioná seno, cuadrada, triángulo o
rampa; ajustá frecuencia, amplitud y offset dentro del rango del DAC. Sweep,
Chirp y Pulso sirven para explorar la respuesta del circuito. Los máximos
configurados y sus condiciones están en [capacidades](CAPACIDADES.md).

[Controles y formatos](../monitor/v21/README.md) · [Especificaciones](CAPACIDADES.md)

<a id="wav"></a>

## WAV

El monitor puede registrar CH1 y CH2 como audio estéreo y reproducir un archivo
por A0 en mono. Para reproducirlo, elegí L, R o Mix y ajustá amplitud y offset.
La reproducción usa el DAC del Q, no los parlantes de la computadora.

[Uso del monitor](../monitor/v21/README.md) · [Tasas y ensayos](WAV_TASAS.md)

<a id="synth"></a>

## Synth

Synth se arma al elegir el modo en el generador. Tocá el teclado en pantalla o
seleccioná una entrada MIDI para enviar audio por A0. Los presets incluyen
síntesis FM y modelos virtuales; los controles de timbre y envolvente
permiten modificar el sonido. La continuidad física depende de la configuración
de adquisición y transporte.

[Controles](../monitor/v21/README.md) · [Motor y modelos](SYNTH.md)

<a id="radio"></a>

## Radio

Radio procesa una entrada de CH1 para sintonizar y demodular AM. El panel ofrece
búsqueda de emisoras, sintonía y ganancia manual o automática. Generador Radio
puede enviar el audio demodulado a A0. Elegí RADIO o FILTER como fuente del
generador. Los 20 o 40 kHz de salida corresponden al audio demodulado. Con
2,50 MS/s de adquisición se usa A0 a 20 kHz.

[Uso y controles](../monitor/v21/README.md) · [Antena y recepción](MONITOR_TECNICO.md)

<a id="filter"></a>

## FILTER

FILTER procesa CH1, CH2 o el audio demodulado de RADIO. Elegí una fuente y activá
la traza FILTER para comparar la señal original con la procesada. **Ecualizador**
es el modo inicial. Sus seis bandas ajustan de −12 a +12 dB y se adaptan a la
frecuencia de muestreo de la fuente. Con todas en 0 dB, FILTER entrega la señal
sin cambios. Elegí un preset para configurar un filtro de corte o rechazo.
**OFF** desactiva el procesamiento.

En Generador Radio, **IN → FILTER** usa el audio filtrado si la fuente del
panel Filtro es **RADIO**. Las barras LED muestran el espectro del audio y los
seis faders del panel Filtro controlan su ecualización.

[Controles y fuente de entrada](../monitor/v21/README.md) · [Arquitectura del monitor](MONITOR_TECNICO.md)
