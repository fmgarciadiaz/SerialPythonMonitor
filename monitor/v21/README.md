# Arduscopio Q · V21

Pareja instalada: Scope V21 (`scope-v21-main-1`) y relay `serialmonitor-usb-stream-v21`. Ejecutar `python -m monitor.v21 --gui` con Python 3.13.

El 16/11 se verificaron dos ciclos de conexión, adquisición ADC14 dual a 40 kS/s y desconexión. Informe: `diagnosticos/resultados_v21/normal_reconnect_20261116/report.json`. Esto no califica todavía todos los modos ni tasas. Preparar y Restablecer Q recargan la misma pareja V21 instalada, verifican identidad y fuentes, y comprueban diez segundos de adquisición en perfil seguro. No actualizan el firmware a fuentes nuevas sin validación. La prueba física de recuperación está en `diagnosticos/resultados_v21/recovery_20261116.json`.


## Organización del monitor

- `app.py` integra la ventana principal.
- `radio/` reúne recepción AM, sintonía, escaneo, DSP, medidores y salida a A0.
- `synth/` reúne instrumentos, generación de audio, MIDI y calibración del piano.
- `analysis/` reúne FFT, vistas espectrales y mediciones Bode.
- `scope/` reúne visualización temporal, cursores, trigger y render CPU/GPU.
- `ui/` reúne controles Qt compartidos, formato y acceso a iconos.
- `audio/` reúne la reproducción WAV, el medidor y utilidades de audio comunes.
- `dsp/` reúne filtros, presets y procesamiento continuo por lotes.
- `io/` reúne descubrimiento de puertos, conexión, transporte y ciclo de vida del receptor.
- `receiver/` reúne el protocolo, el catálogo de tasas y su evidencia.
- `q_support/` reúne identidad, acceso exclusivo y gestión del UNO Q.

## Pruebas locales

Desde la raíz del repositorio, con las dependencias de V21 instaladas:

```sh
python -m monitor.v21 --self-test
```

El comando ejecuta cada módulo de pruebas en un proceso separado, con PySide6
y Qt en modo offscreen por defecto. Así se aíslan los objetos Qt de cada módulo,
especialmente en entornos donde también está instalado PyQt6. Las pruebas
pueden usar TCP local y no requieren conectar el UNO Q.

## Conjunto experimental integrado

V21 incorpora cola SRAM3 de 40 slots para los perfiles SPI40, envío TCP por lote,
consulta acotada de conexiones adicionales y búsqueda directa del bloque DAC.
RADIO usa bloques PCM12 sin pérdida de 640 muestras con una cola DAC de 22
bloques; WAV y Synth mantienen bloques de 480 muestras en contenedores de 16 bits.
El estado del firmware anuncia la geometría 22×640 y el receptor selecciona el
formato por sesión. Se conservan CRC, límites, ACK y validación de propiedad DMA.

La salida RADIO permite 20/40 kHz; al cambiar la banda RF elige 20 kHz para 6/8 kHz
y 40 kHz desde 10 kHz. Sigue siendo experimental: los pases cortos a 2,388 MS/s no
califican estabilidad prolongada ni FPS visibles. Detalles y evidencia en
[el estado de margen](../../docs/V21_MARGEN_ACTUAL.md).

El monitor agrupa el remuestreo de RADIO en ventanas de unos 4 ms para reducir trabajo por paquete pequeño, manteniendo la validación RF y las marcas temporales por muestra. Esto añade una latencia de publicación acotada; el filtro y la tasa seleccionada se conservan.

Las respuestas del DAC se generan con escrituras por palabras, conservando los 992 bytes y el CRC. La equivalencia queda cubierta por una referencia fija y pruebas con buffers desalineados. Los contadores y resultados actualizados están en la documentación de margen.

El23/11 se incorporó en la pareja del Q el solapamiento de empaquetado RF y SPI
para ADC8 CH1/67ticks. RADIO40k, WAV y Synth pasaron confirmaciones cortas;
el margen medio de RADIO fue6,49%, sin calificar holgura sostenida. Preparar y
Restablecer usan el nuevo recibo; no se requieren flags privados.

Las optimizaciones de empaquetado SPI y lotes del relay también se aplican a
ADC8 CH1/66ticks (2,424MS/s). Se validaron pruebas cortas RADIO/WAV/Synth;
la holgura sostenida sigue pendiente. Ver docs/V21_MARGEN_ACTUAL.md.

V21 incorpora experimentalmente ADC10 CH1 a1,429MS/s y ADC14 CH1 a1,026MS/s,
con cola16 y relay por lotes. Ensayos cortos de RADIO, WAV, Synth y Scan US
pasaron; la precisión analógica y la estabilidad sostenida siguen pendientes.


El perfil ADC8 CH1 de 65 ticks (2,462 MS/s) se reconoce en el protocolo para
diagnósticos internos. Queda fuera del selector de tasas.

## Generador y Synth: alcance actual

La rampa DMA de A0 está instalada. En CH2 se midieron 9,40 ms de subida y
9,93 ms de bajada entre los umbrales del 10 % y el 90 %. La componente de
2 kHz se redujo 35–37 dB en la medición. Queda pendiente la prueba de escucha.

Synth admite hasta 20 voces a 40 kHz y 25 a 20 kHz. El Piano Virtual se probó
en ventanas de 30 s; esto no demuestra estabilidad sostenida. La reserva inicial
de 8 bloques a 40 kHz corresponde únicamente al piano puro.
