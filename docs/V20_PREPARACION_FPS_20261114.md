# V20: preparación GPU y cadencia visible — 14/11/2026

## Alcance

El resultado de preparación es una medición mixta simulada del tiempo de preparación de frames; no representa FPS reales. Los FPS de cadencia corresponden a `fps_visible_audio_median` del JSON. La confirmación real posterior se detalla al final; el pase gráfico/audio no acredita holgura de transporte ni mayores tasas.

## Preparación mixta simulada

| Paso | Mediana (ms) | p95 (ms) | Referencia exacta | Clock original sin cambios |
|---|---:|---:|---|---|
| before | 43.126 | 46.373 | — | — |
| owned | 43.697 | 47.163 | CH1 y RADIO | Sí |
| reduced | 35.613 | 39.141 | CH1 y RADIO | Sí |
| final | 22.186 | 26.406 | CH1 y RADIO | Sí |

Las ventanas independientes que ya devuelve `history.window` se congelan, tras una transferencia explícita de propiedad, para evitar volver a copiarlas. La normalización del clock se hace in-place en la copia, sin mutar la historia. La validación del clock se procesa por bloques de 65.536 muestras y omite ordenar índices que ya están ordenados. El estimador de frecuencia interpola sólo los dos extremos y cuenta todos los cruces.

## Comparación de cadencia

| Corrida | Mediana FPS visibles con audio | Exposición periódica | Errores GUI | Salida apagada confirmada |
|---|---:|---|---|---|
| Cadencia anterior (`gpu_prepare_legacy_cadence_20261114`) | 4.525 | No | Ninguno | Sí |
| Presupuesto 50% (`gpu_prepare_budget50_20261114`) | 4.622 | Sí | Ninguno | Sí |

La diferencia de 4.525 a 4.622 FPS no muestra una mejora clara. La primera corrida no cumple `periodic_exposure`; por eso no se presenta como pase global aunque el audio no haya tenido errores. El presupuesto de 50% queda disponible sólo mediante la opción privada `--gpu-frame-budget`; el valor predeterminado conserva la cadencia anterior.


## Primera comprobación real final

`gpu_prepare_final_live_20261114`:sin errores, exposición periódica y progresoGPU
durante audio confirmados, cuadro completo para cursores, salida apagada y
worker liberado. Mediana de publicacionesGPU nuevas durante audio visible:
7,92/s; preparación37,34ms. La referencia previa larga fue3,43/s y72,76ms.
Son corridas separadas; no se atribuye toda la diferencia a una operación aislada.
Se mantienen la cadencia conservadora y todos los límites de entrega.

Los tests numéricos/de snapshots pasan16 casos; la regresión Qt pasa15 casos
por separado. Una ejecución agrupada terminó con caída nativa antes de completar
la suite; no se repitió al ejecutar ambos grupos aislados. Se conserva esa
limitación, sin atribuirle una causa no probada.

Confirmación `gpu_prepare_confirm120_20261114` completada:127,28s de audio,
GPU activa y ventana visible durante reproducción. Sin errores, salida apagada
y worker liberado. Mediana8,25publicacionesGPU/s y29,01ms de preparación,
frente a3,43/s y72,76ms en la referencia previa. La cadencia conservadora sigue
predeterminada. El presupuesto50% no se incorporó como valor por defecto.

Duranteaudio282.810.528muestrasRF; margen5,54%,cola9/16,slack19364ticks.
No pasa holgura: este resultado no habilita tasas mayores. No cambian firmware,
relay, límites de entrega ni muestras de medición. GPU sigue opt-in experimental.
