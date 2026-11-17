# Eficiencia RADIO y V(t)

## Cambios del monitor

- V(t) denso: reducción antes de copiar al pintor y mapear coordenadas. Conserva
  extremos, orden y vecinos de borde por columna. NaN, discontinuidades y zoom
  detallado conservan la ruta completa. No agrega modo ni cartel Envelope.
  El snapshot original sigue disponible para cursores/mediciones. Una copia
  completa todavía existe para preservar su inmutabilidad.
- Prueba local de dos millones de puntos de cuadrada, ancho 1000 px: preparación
  y pintado de 536,4 a 48,1 ms, de 2.000.000 a unos 3.000 puntos enviados al pintor.
  No es una medición de FPS visibles; las ventanas mayores siguen teniendo coste
  de recorrido y captura de datos.
- Desempaquetado: offsets uint32 cacheados y acotados para numérico ADC8, fórmula
  directa de bytes ADC12. Se mantienen rutas anteriores para ADC10/14/16 sin
  mejora medible. Local ADC8 CH1: 14,29→11,39 µs/trama; ADC12: 32,16→21,08.
- IPC: collect sondea colas como máximo una vez por milisegundo durante ráfagas;
  primer sondeo inmediato, atención en primer collect posterior al umbral.
  Se fuerza drenaje antes de evaluar el mismo límite RF. Tick exterior, ACK,
  cancelación, validación y límites no se cambian. Microbenchmark local con
  colas vacías: 56,60→17,35 µs/trama; no garantiza latencia de planificación de1ms.
- Resampler alternativo upfirdn: equivalente numéricamente, pero más lento en
  bloques pequeños. No integrado; prototipo sólo en experiments/v20/audio_polyphase.

## Evidencia ADC8

- 2,388059 MS/s RF120s: PASS,286.568.848muestras, margen2,374%,cola10/16,
  slack2788ticks. Informe adc8_2388_long_20261107, restauración verificada.
- RADIO/A0 40k a esa tasa: FAIL,cola16/16,dropped1,fatal0, margen observado−3,15%.
  Informe adc8_2388_radio_20261107, restauración verificada.
- SPI42 solicitado: RF20sPASS,margen3,03%; RADIO/A0FAIL,cola16/16,margen−1,84%.
  Informe adc8_2388_spi42_radio_20261107; restauración verificada. No se midió
  SCK físico; la frecuencia solicitada no demuestra la seleccionada por Linux.
  No incorporado. El datasheet ST DS13086 tabla150 tiene condiciones eléctricas
  específicas para slave/full-duplex; no extrapolar un máximo de modo master.
  [Fuente primaria](https://www.st.com/resource/en/datasheet/stm32u585vi.pdf#page=302).
- Corrección de diagnóstico2,424242: previous_seq es anterior al lote completo,
  no prueba salto de secuencia. Trama CRCcorrecto, fatalMCU1,dropped0,q5/16.

## Candidato de planificación del productor

El productor usa espera de1ms; nodo8/67 dura1,4606ms. Nuevo staging
`experiments/v20/adc8_poll250/stage.py`: solicita K_USEC(250) sólo ADC8 CH1,
3488muestras,66/67ticks. Demás perfiles conservan la espera. No se modifican
prioridades, guardasDMA/timestamps, colas ni condiciones de fallo. La espera real
depende de la resolución del kernel y debe observarse físicamente.

Variant higher-rates-poll250, emparejada con relay SPI habitual y perfiles higher-rates.
Build ADC8_poll250_20261112 primero canceló sin mutar Q porque relay estaba
parado. Restablecer Q restauró y verificó la pareja aceptada (informe
resume_recovery_20261112). Build de continuación: adc8_poll250_build_20261112_r2.
No promover hasta RF+RADIO/A0 e identidad/restauración verificadas.

ADC10/1,538MS/s RADIO/A0 también se detuvo, pero sin cierre de adquisición; hubo
bufferhost alto y ACK tardíos. El motivo exacto no quedó en la primera captura.
La herramienta ahora registra el texto de estado del generador para distinguir
causas. No calificar ese candidato por sus pruebas RF solamente.

## Sondeo 250 µs: resultado

`adc8_poll250_radio_20261112`: RF20sPASS, margen2,024%,q6/16,slack mínimo115.824
ticks (frente a2788ticks en RF120s previo). RADIO/A0FAIL durante preparación,
dropped1,fatal0,q16/16. Restauración y limpieza verificadas. La mejora de
latencia del productor no resolvió el caudal total. No promover esta pareja.

## Validación y empaquetado ADC8 conjuntos

Nuevo staging `experiments/v20/packed8_queue/stage.py`, variant higher-rates-pack8:
conserva el sondeo250 y sólo para8bits/CH1/66–67ticks guarda bytes ya empaquetados
en la cola. La memoria asignada de la cola no cambia. Todos los timestamps y
valores ADC se validan; el transmisor copia los bytes al payload sin volver a
convertir uint16→uint8. Nodo y DMA conservan la propiedad hasta fin de transmisión.

Helper privado equivalente para todos los65.536valores ADC, errores interiores,
wrap, tamaños/alineaciones y canarios; ASan/UBSanPASS. Microbenchmark host es
indicativo y no demuestra ahorro MCU. El control de compilación se reproduce
exactamente; build candidato `adc8_packed_queue_build_20261112` en curso.

## Cola empaquetada y diagnóstico del relay

`adc8_packed_queue_radio_20261112`: RF20sPASS, margen1,601%,q3/16,
slack108689ticks. RADIO/A0FAIL durante preparación; restaurado y limpio. No
presentar el ahorro local de empaquetado como una mejora física demostrada.

El relay instrumentado midió en RF: READY/setup130,644µs, ioctlSPI483,961µs,
verificación7,026µs, vuelta completa730,865µs; 27.396lotes. Restan~109µs fuera de
esas fases, incluyendo generación dePING y TCP. Informe adc8_transport_timing_20261112.
La consulta posterior de relojes arrancó un contenedor y coincidió con overrun
antes deGUI: esa corrida no valida audio. Se retiró la consulta automática; la
restauración pasó. Fuente del controlador leída120MHz, no SCK físico medido.

## Relay eficiente privado

`higher-rates-pack8-efficient` conserva el mismo firmware de cola empaquetada:
- PING construido en grupos de4bytes; mismos992bytes y CRC. Comparación completa
  para65.536secuencias,10.000aleatorias y extremos/wrap.
- ADC8/67 envía el lote físico ya verificado en una llamadaTCP, sin esperar otro
  lote. Ruta normal no copia a la cola; parciales/EAGAIN conservan el resto con
  el mismo límite64tramas. Otros perfiles retienen envío anterior.
- Pruebas C11/ASan/UBSan: parciales,ringwrap,capacidad,errores y mezcla de APIs;
  no se cambia validación, orden ni política de cierre por backlog agotado.

Build adc8_efficient_relay_20261112, controles exactosPASS. Ensayo
adc8_efficient_radio_20261112 falló durante RF; restauración confirmada. No promover.

## Aislamiento de transporte, 12/11

El microbenchmark ARM64 de PING descartó la construcción por palabras:
original 3,805 µs/trama frente a 5,006 µs. La equivalencia de bytes no implica
una mejora de rendimiento; el prototipo permanece privado.

Se probó después sólo el envío TCP por lote, con firmware de adquisición
original y PING original (`adc8_batch_radio_20261112`). RADIO/A0 volvió a
cerrar el flujo; no se acepta el candidato de 2,388 MS/s. El informe principal
confirma `restored=true`, `pending=false`. La parada de audio no confirmada en
la GUI es distinta de la restauración posterior verificada por el coordinador.

Siguiente control: RADIO/A0 a 2,222 MS/s sobre la pareja ya instalada, sin
recompilar ni cargar los candidatos anteriores. El antiguo constructor de
2,222 MS/s rechaza correctamente regenerar un perfil que ya está incorporado;
esa cancelación ocurrió antes de adquirir la placa.

Control instalado `rate22_installed_regression_20261112`: 2,222 MS/s,
RADIO/A0 40 kHz y consulta de 80 ms. Falló por UNDERRUN (estado4, razón2),
no completó 20 s de audio. Apagado confirmado y worker liberado. Durante audio:
margen7,65%, cola9/16, 651 nodos sobre presupuesto. No demuestra regresión de
la política normal: se repite con 40 ms manteniendo lo demás constante.

La repetición a40ms pasó20s y120s (`rate22_installed_poll40_20261112` y
`rate22_installed_poll40_long_20261112`): RADIO/A0, parada y cierre
sin errores. En120s se observaron283.262.224muestras RF durante audio,
margen4,685%,cola11/16,slack20595ticks. Audio sostenido no equivale a holgura:
`headroom_pass=false`. La ventana no estuvo expuesta toda la corrida, por lo
que no se califica FPS visible sostenido. Se incorpora consulta40ms sólo para
ADC8/2.222.222, RADIO40k y fuenteRADIO; demás perfiles mantienen su política.

Corrección de alcance: los checks WAV/Synth de ese driver se omitían al no
solicitar esos escenarios. No cuentan como pruebas independientes de WAV o Synth.

## Candidato 2,388 MS/s con consulta40ms

`adc8_batch_poll40_radio_20261112`: RF20s pasó; el proceso GUI cayó con
código-11 antes de generar informe. No es evidencia sobre audio. Se activó
PYTHONFAULTHANDLER sólo en el hijo del ensayo y se repitió una vez.

`adc8_batch_poll40_trace_20261112`: RADIO llegó a PLAYING, pero cerró el flujo
antes de20s. Durante PLAYING:240.672muestrasRF, margen−3,771%,cola16/16,
slack8643ticks. La cadencia40ms no basta para este candidato; no promover ni
atribuir el fallo sólo al dibujo o a la demodulación. Ambas corridas terminaron
conrestored=true,pending=false. La segunda no repitió el fallo nativo inicial.
