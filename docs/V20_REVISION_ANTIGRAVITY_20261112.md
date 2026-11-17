# Revisión de las propuestas de Antigravity

Contraste de `reporteparacodex.md` con V20, 12/11/2026. Revisión de transporte
delimitada por Terra; integración y pruebas por el coordinador. Sin operar el Q.

| Idea | Situación y decisión |
| --- | --- |
| Una transferencia SPI por nodo | No compatible directamente. SPI16 permite1023 palabras por transferencia;1984bytes ya consumen992. Cuatro tramas de992bytes por nodo requieren1984palabras, por encima del límite. SRAM libre no amplía TSIZE. |
| Dos descriptores en un ioctl | No basta: READY debe renovarse y el MCU debe detener/rearmar SPI y DMA entre intercambios. Requiere diseño y validación de handshake. |
| Cola ADC8 empaquetada | Ya ensayada en privado; RF pasó pero RADIO/A0 falló. No consolidar como solución demostrada. |
| Afinidad del relay | Ya existe CPU2 y gobernador performance, con comprobación y restauración, en cpu_runtime.h. Afinidad no garantiza exclusividad del núcleo. |
| OpenGL global | No acelerar automáticamente temporal_raster: su ruta produce QImage con QPainter en otro proceso. Tampoco elimina el coste de preparación NumPy. No cambiar globalmente sin ensayo de compatibilidad y rendimiento. |
| Temporizador16ms | Ya existe render_timer con PreciseTimer y cadencia adaptada al coste. No es VSync ni garantiza60FPS; duplicarlo añadiría trabajo. |
| np.frombuffer | Ya se usa en native_unpack.py. Evitar nuevas copias puede ayudar, pero hay que conservar propiedad de buffers y las instantáneas inmutables de cursores. |

## Límites de las estimaciones

ADC8/3488 en word_transport usa872muestras por trama: cuatro tramas SCP y dos
intercambios físicos ideales. No confundirlo con la rama native general.
Los730,865µs instrumentados son una media de RF en una variante concreta;
duplicarlos no demuestra un balance idéntico bajo audio. READY incluye espera
de preparación del MCU: no atribuir130µs a un coste fijo del syscall.
Las ganancias de18%,60FPS o ausencia de futuros desbordes son hipótesis,
no resultados. El pase de audio a2,222MS/s mantiene headroom_pass=false.

Referencias del código: sketch/spi16_geometry.h, sketch/sketch.ino
(word_transport, preparación/EOT), relay/batch2_relay.h,
relay/unoq_config_stream.c, relay/cpu_runtime.h, monitor/v20/app.py
(_refresh_render_cadence) y temporal_raster.py. Las rutas sketch/relay están
bajo arduino/v20/oscilloscope y arduino/v20 respectivamente.

## Cambio incorporado

La comprobación de reloj uniforme de reduce_dense_trace usa el mínimo/máximo
de los incrementos en vez de materializar resta, absoluto y comparación para
todo el vector. Conserva validación de finitud, tolerancia y fallback por huecos;
no modifica muestras de cursores ni medidas. Con2millones de incrementos,
mediana local de15repeticiones:5,391ms antes frente a1,082ms después sólo en
esta comprobación. No es una medición de FPS ni del render completo.

Próximo paso de transporte: medir fases bajo RADIO sin cargas auxiliares sobre
el Q y diseñar desde ese resultado. No sustituir la pareja aceptada por una
geometría incompatible ni repetir las combinaciones que ya fallaron.
