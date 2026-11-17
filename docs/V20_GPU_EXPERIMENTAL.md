# Arranque GPU experimental

Usar el entorno Python habitual del proyecto:

```sh
python monitor/v20/app.py
```

V20 intenta usar GPU por defecto. Para elegir CPU explícitamente, ejecutar
`python monitor/v20/app.py --cpu`. Si no hay contextoGL válido vuelve a CPU.
El argumento anterior `--gpu-experimental` sigue siendo aceptado. No cambia firmware, relay ni
tasas disponibles. El código está autocontenido en monitor/v20/gpu_scene.py;
los experimentos importan ese mismo módulo, sin dependencias nuevas.

La opción inicia V(t) en Rápido y detalle Completo. El selector de detalle
ajusta la reducción del dibujo sin abandonar GPU. Sólo reduce geometría de
presentación; cursores y medidas conservan las muestras originales. FFT,
heatmap y Bode siguen en sus vistas habituales. Si se elige otro estilo o
no hay contexto GL válido, vuelve al viewport CPU. Para reactivar GPU
hay que reiniciar con el argumento: no se alternan backends indefinidamente.

## Actualización de preparación y FPS

Tras reducir copias y cálculos repetidos, la nueva confirmación120s con el Q
alcanzó8,25cuadrosGPU nuevos/s y29,01ms de preparación, frente a3,43/s y72,76ms
anteriores. Audio y cierre pasaron, manteniendo cadencia conservadora y límites.
Detalles y comparación: [preparación/FPS](V20_PREPARACION_FPS_20261114.md).

## Validación inicial del14/11

- Simulación de ruido40k:62,49FPS tras evitar drawPath en el arranque.
- Escena simulada2M con grilla/cursores: aproximadamente34–40FPS frente
  a14FPSCPU; dos canales21FPS frente a10FPS. Son comparaciones aisladas.
- Zoom y colocación con ratón conservan la misma muestra y lectura. Cambiar
  vistas restaura el banco de cursores; Intenso/Suave regresan aCPU.
- GPU+Q+RADIO/A040k, ADC8/2,222MS/s, ventana1s, detalle100%: pase corto y
  confirmación120s, con ventana visible yGPU avanzando durante todo el audio.
- Corrida larga:127,22s dePLAYING registrados,5.086.560muestras DAC,
  282.608.224muestrasRF duranteaudio, sin errores del driver; apagado confirmado
  y workerliberado. Cero capturas de pausasGUI superiores a700ms.
- En esa carga completa la cadencia mediana de nuevas publicacionesGPU fue
  3,43/s. No confundir los40–60FPS simulados con FPS de toda la cadena real.
- Margen de envío5,34%,cola7/16,slack20050ticks: no pasa holgura. Este pase no
  habilita2,388MS/s ni sustituye la validación de mayores tasas.

Evidencia: diagnosticos/resultados_v20/gpu_live_confirm120_20261114/;
`gpu_assertions.json` exige exposición, progreso yGPU activa durante audio,
además de las comprobaciones de integridad, cuadro completo y cierre del driver.
Once pruebas focalizadas pasan tras integrar el módulo; arranque normalCPU y
arranque por argumentoGPU comprobados sin conexión. La escena integrada pasó
de nuevo zoom, cambio de vistas y retornoCPU sin errores.

## Correcciones necesarias

1. El umbral inicial de100k dejaba cuadros pequeños en PlotCurveItem/drawPath.
   Una muestra nativa con ruido ubicó el coste en QOpenGL2PaintEngineEx::stroke.
   El renderer experimental usa segmentos desde los primeros cuadros.
2. Una traza de audio corta ya no obliga a devolver toda la escena densa aCPU.
3. La resta de timestamps absolutos introduce unos femtosegundos de redondeo.
   SóloGPU permite1ps de tolerancia en coordenadas temporales; pruebas con
   discontinuidades de1ns, una muestra y huecos grandes siguen rechazándolas.
4. El lanzador de pruebas reintenta el cierre final sólo cuando worker, hilo y
   preparación del Q ya se liberaron; no termina una restauración en curso.

Los ensayos fallidos anteriores se conservan y no se reinterpretan como pases.
La opción sigue experimental: no hay equivalencia de toda la escena píxel por
píxel ni validación en otras GPUs/plataformas o ante una caída nativa del driver.
Detalles anteriores en V20_GPU_ESCENA_20261113.md.
