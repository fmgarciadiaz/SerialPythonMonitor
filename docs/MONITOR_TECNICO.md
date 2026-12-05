# Monitor V21 · funcionamiento técnico

[Guía de funciones](GUIA_FUNCIONES.md) · [Arquitectura](ARQUITECTURA.md)

La ventana de PySide6 se integra en [app.py](../monitor/v21/app.py).
El receptor corre en otro proceso. Separa la entrada continua del ciclo de
eventos, agrupa datos y confirma configuraciones antes de publicarlas.
[Receptor y transporte](../monitor/v21/receiver/README.md).

| Módulo | Responsabilidad |
|---|---|
| [scope](../monitor/v21/scope/) | Historial temporal, trigger, cursores, reducción y dibujo |
| [analysis](../monitor/v21/analysis/) | FFT, Heatmap y medición Bode |
| [radio](../monitor/v21/radio/) | Sintonía, escaneo, demodulación AM y salida de audio |
| [dsp](../monitor/v21/dsp/) | Procesamiento por lotes, filtros y ecualizador |
| [audio](../monitor/v21/audio/) y [synth](../monitor/v21/synth/) | WAV, MIDI, síntesis y preparación de bloques |
| [ui](../monitor/v21/ui/) | Widgets Qt, iconos y formato de números |
| [io](../monitor/v21/io/) y [q_support](../monitor/v21/q_support/) | Sesión, identidad, paquete y recuperación |

En las ventanas temporales densas, el dibujo conserva los extremos por tramo
y reutiliza reducción calculada cuando la ventana se desplaza. Los cursores y
la grabación pueden usar los datos de resolución completa disponibles. El
renderizador puede usar CPU o GPU según la configuración y la plataforma.

En RADIO, el filtro de canal y la decimación reducen el ancho de banda antes de
extraer la envolvente AM. El audio se remuestrea a la tasa seleccionada. El
reductor adaptativo es opcional. El ecualizador de Filtro actúa sobre CH1, CH2 o
el audio demodulado. El medidor LED muestra el contenido espectral de audio.

**Demo** genera localmente una señal cuadrada en CH1 y una respuesta RC en CH2.
Sirve para recorrer la interfaz sin abrir una conexión al UNO Q.
