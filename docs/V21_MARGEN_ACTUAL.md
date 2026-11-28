# V21: margen del recorrido combinado

## Estado verificado el 21/11/2026

- ADC8 a 2,222 MS/s: RADIO real 710 kHz con A0 a 20 y 40 kHz mostró reproducción y apagado confirmados en ensayos cortos.
- ADC8 a 2,388 MS/s: RADIO sola pasó 12 s de GUI, con pico 7/32 y margen medio de envío 3,28%. No es holgura suficiente.
- Al añadir A0/20 kHz, el margen de envío pasó a negativo y la cola llegó a 32/32. Ampliar cola sólo absorbe ráfagas; no corrige el balance sostenido.
- Tono generado en MPU y RADIO real son pruebas distintas. No intercambiar sus resultados.

## Mejoras incorporadas en el monitor

1. Decimación: una concatenación incluye directamente el padding de alineación, evitando copiar nuevamente todo el bloque con `np.pad`. Comparación exacta de salida y estado, factores 4/8, mezclador activo/inactivo, tamaños variables y vacío. Microbenchmark con el Python habitual: mediana de siete corridas de 500 bloques de 8.191 muestras, factor8 con mezcla: 128,78 ms anterior y 118,55 ms actual (7,94% menos en ese caso). No equivale a 7,94% del pipeline completo ni a margen MCU.
2. Empaquetado WAV: conversión uint16 sin copia cuando el tipo ya es correcto; CRC sobre vista del paquete, sin copiar sus primeros 988 bytes. Prueba de bytes idénticos con tipos nativos, big-endian y vistas no contiguas; límites de muestras conservados. Ahorro físico aún no medido.

## Candidato descartado

Relay privado: envío TCP de dos tramas ya validadas en una llamada y consulta de nuevos clientes cada 32 lotes sólo ADC8/67 ticks. Pasó pruebas locales de parciales, orden y capacidad y compiló ARM64. Tono MPU a40 kHz cerró con pico32/32, 3.840 muestras reproducidas. No se incorpora. Firmware original intacto; relay original restaurado y control de10,026 s, 401.408 muestras, dropped/fatal cero. Staging remoto eliminado. Informe compacto `diagnosticos/resultados_v21/mpu40_relay_margin.json`.

## Orden de trabajo siguiente

1. Medir las dos mejoras del host en el recorrido RADIO real, manteniendo adquisición, banda, GUI y tasa DAC constantes. Comparar tiempos DSP, preparación, entrega PCM y contadores nativos; no adjudicar mejora por un único pico bajo.
2. Priorizar el servicio de audio MPU/relay y sus esperas antes de más cola o nuevas tasas. Mantener las validaciones y el contrato de ACK. Las variantes previas de empaquetado PCM12, CRC, copia MCU y cola40 no resolvieron40 kHz.
3. Dibujo: medir coste y cadencia aparte. Mantener reducción incremental y cursores sobre datos completos; no trasladar el límite gráfico al receptor ni omitir muestras de adquisición.
4. Sólo extender a otras resoluciones o tasas cuando pase el recorrido combinado. Mantener V20 e históricos intactos y comprobar recuperación V21 tras fallos.

Control físico tras optimizaciones del host: RADIO real710 kHz, banda8 kHz, ADC8/2,222222 MS/s y A0/40 kHz, 6.020 s PLAYING y 240960 muestras reproducidas; sin errores, apagado confirmado. No se mide aquí una ganancia de margen nativo ni FPS comparados. Informe `real_radio40_host_optimized.json`.

## Combinación privada completa

Se combinaron los ahorros del host, firmware de cola RF40, relay TCP por lote más accept cada32 lotes sólo ADC8/67ticks, y pacing PCM con burst2 e intervalo0,9×480/FS (algo de capacidad de recuperación sobre consumo nominal). No se modifica el recibo ni la política normal: identidad exacta privada, fuentes/binaros originales respaldados y restauración automática.

RADIO real710 kHz, banda8 kHz, ADC8/2,388059 MS/s, salida20 kHz: completó6,087 s PLAYING,121.440 muestras DAC reproducidas y apagado confirmado, sin errores. Cola pico21/40. Preparación: margen4,53%,pico4. La fase wire `starting` (incluye reproducción según ACK GUI, clasificación wire no diferenciada) tuvo margen0,015% y pico21; no usar el margen global4,96% como margen de audio. Ventana no expuesta: FPS visibles no validados. Es una mejora de resultado corta respecto al fallo previo, no prueba sostenida ni atribución causal entre componentes. Informes `combined_radio20.json` y `.wire.json`.

Primer ensayo del conjunto a40 kHz: el monitor privado todavía usaba el límite32 del perfil habitual y abortó al observar pico33, aunque la pareja privada tiene40slots. Es una prueba interrumpida por comprobador desparejado, no evidencia de desbordamiento40. Confirmó113.760 muestras DAC antes del error. Se restauró la pareja habitual y pasó10,029s/401.408muestras sin dropped/fatal. Se corrige sólo la fábrica privada del decodificador, vinculada a hashes exactos; acepta hasta40 y rechaza41 sin modificar catálogo ni guardas públicas. Prueba local de esos límites pasó. Informe original `combined_radio40.json` conservado; repetición con nombre distinto.

Repetición40 kHz con límite privado40 correcto: RADIO real confirmó41.760 muestras reproducidas (1,044 s) y después cerró el flujo con pico40/40. Margen por fase durante `playing` −4,79%, preparación+3,89%, sin audio+8,15%. El margen global+5,56% mezcla fases y no es aceptación de audio. No completó6s. La combinación no resuelve40 kHz; conservar el resultado20k como candidato corto sin promover todavía su pareja. Informe `combined_radio40_queue_bound.json` y `.wire.json`.

Restauración final de la repetición40k confirmada:10,030s,401.408muestras, dropped/fatal0, continuidad verdadera. Se retiró el staging remoto. La pareja habitual y su recibo no se modificaron.

Repetición20k del conjunto:12,047 s PLAYING,241.440 muestras DAC, apagado confirmado y sin errores. Pico10/40; margen del grupo wire `starting` (incluye audio20k con el observador antiguo) +0,443%. Ventana no expuesta: no valida FPS. Recuperación posterior10,025s/401.408muestras, dropped/fatal0, staging retirado. Son dos pases cortos (6 y12s); no calificación prolongada. Informe `combined_radio20_repeat12.json`. El observador diagnóstico se corrige después para reconocer PLAYING tanto20 como40k sin cambiar protocolo.

Candidato siguiente: PCM12 sin pérdida,640muestras/bloque y22bloques DAC (352ms de reserva a40k, frente a360ms de30×480), agregado al mismo conjunto queue40/relay/pacing. Reduce comandos nominales de83,33 a62,5 por segundo. No implica que reduzca25% el tiempo total. Se valida encoder/decoder para1..640muestras, padding, límites y restauración del binding; C++ con ASan/UBSan prueba unpack y límites. Es formato privado, no negociado ni incorporado al protocolo normal.

PCM12 agregado al conjunto, RADIO real710kHz/banda8kHz, ADC8/2,388059MS/s y A0/40kHz: completó6,071s PLAYING y243.200muestras, sin errores y con apagado confirmado. Pico26/40. Margen medio durante `playing` −0,213%, frente a−4,79% de la variante640-no/480muestras anterior en su corrida corta fallida. Son corridas distintas: mejora del resultado observada, no atribución exacta ni estabilidad prolongada. Durante PLAYING se enviaron377CHUNK (aprox62,1/s), coherente con640muestras por bloque. Hubo11QUERY en esa fase. Margen global4,64% mezcla fases y no es margen de audio. Ventana no expuesta: no calificaFPS. El formato nuevo sigue siendo privado y no reemplaza el recibo normal. Informes `combined_pcm12_radio40.json` y `.wire.json`; fuente reproducible en `experiments/v21/combined_pcm12/` y binding host en `experiments/v21/pcm12/host.py`.

Recuperación posterior a PCM12 confirmada:10,023s,401.408muestras, dropped/fatal0 y continuidad verdadera. Fuentes/binarios habituales restaurados, staging privado retirado. Se eliminaron2,85MB de ELF/map temporales de esta compilación, conservandoBIN/relay y fuentes. Nueve pruebas focalizadas pasaron.

PCM12+conjunto repetido sin cambios,40kHz:12,031s PLAYING,484.480muestras reproducidas, sin errores y apagado confirmado. Durante audio: margen+0,354%,pico24/40,slack mínimo2363ticks. Los pases6 y12s no califican estabilidad prolongada ni holgura amplia; margen de audio varía alrededor de cero. Ventana no expuesta: FPS no calificados. Informe `combined_pcm12_radio40_repeat12.json` y `.wire.json`.

Siguiente variante acumulativa: cálculo directo del descriptor DAC activo en vez de recorrer22descriptores en cada supervisión. Conserva neutral, límites de dirección, alineación y correspondencia CSAR+bytes restantes con longitud viva del descriptor. Geometría privada22×640 con static_assert; prueba C++/ASan/UBSan compara todos los bytes de dirección cercanos al rango con11longitudes restantes y4patrones de descriptores, y exige como máximo una lectura de longitud. No lleva demodulación al MCU. Fuente `experiments/v21/combined_pcm12_index/`; no promovida sin ensayo físico.

PCM12+conjunto+índice directo DMA:6,144s PLAYING,246.400muestras reproducidas, sin errores y apagado confirmado. Margen durante audio+0,021%, pico23/40, slack mínimo2840ticks. No hay ventaja clara frente a variación de PCM12 sin índice (−0,213% y+0,354%); no sustituir la referencia ni atribuir ganancia a este pase. Variante conservada para comparaciones acumulativas. Informe `combined_pcm12_index_radio40.json` y `.wire.json`. Compiló con94856bytes de variables globales reportados por herramienta (SRAM3 reservada se controla aparte); no inferir estabilidad por RAM libre.

Restauración final tras índice DMA confirmada10,021s/401.408muestras, dropped/fatal0 y continuidad verdadera. Staging remoto retirado; artefactos ELF/map temporales retirados, se conservan fuentes/BIN/relay pequeños. Seis pruebas focalizadas pasaron. Pareja habitual V21 y recibo conservados.

Consulta banda12kHz y salida20kHz: BANDA es ancho RF total, aprox±6kHz, no sample rate. El filtro de audio del demodulador usa0,44×BANDA (5.280Hz para12kHz). El remuestreador corta a0,45×FS mínima (9kHz al salir20kHz). Comparación local de tonos1.000/4.000/5.300Hz a la tasa intermedia de ADC8/67ticks: diferencia RMS20vs40kHz −0,0003/−0,0002/−0,0002dB, respectivamente; esto verifica el remuestreador, no precisión analógica ni respuesta RF completa. Se mantiene selección manual20/40; el umbral automático10kHz es conservador.

Integración solicitada por usuario: pareja V21 híbrida instalada con firmware c345da959fb23d0ada62e05be7aae3a46c222bbf27643e6b43571e09d07834c7 y relay9a05a8cd09f2c267a1dde79925fedd83652a49a56c9870c0e64ca84c470520e0, recibo/fuentes verificados, control seguro10,025s/401.408muestras sin dropped/fatal. Conserva480muestras/marcador0 para WAV/Synth y añade640/marcador1 para RADIO según capacidad22slots. Respaldo pareado anterior712KiB en `respaldos/parejas/v21_pre_conjunto_pcm12_20261121`.

El22/11 el primer intento no adquirió porque el relay estaba detenido; el log registraba previamente ADC10 de alta tasa con un nodo perdido (no corresponde a la prueba de banda12k). Restablecer Q de la pareja nueva pasó. Repetición normal integrada a ADC8/2,388MS/s, RADIO710kHz, banda12kHz y salida20kHz:6,107s,122.240muestras DAC, sin errores y apagado confirmado. Margen durante audio1,572%,cola4/40. Informe `integrated_radio20_band12_retry.json`. No califica estabilidad prolongada ni audio analógico.

Control integrado normal del22/11: primer recorrido RADIO40kHz/banda12kHz completó17,193s y688.000muestras, cola13/40,margen de audio+0,190%; WAV progresó y confirmóStop. El comprobador obsoleto cancelaba autoarranque deSynth con un segundo toggle; su espera agotada no acredita fallo del protocolo híbrido. Se corrigió además el plazo de faseRADIO para no cerrarla antes delPlay. Repetición `integrated_all_audio_confirm.json`: todas las aserciones pasaron, RADIO7,202s/288.640muestras,margen+0,163%,pico12/40; WAV ySynth1voz confirmaronPlay/progreso/Stop, apagado final confirmado. Synth sostuvo5s y101.280muestrasDAC. Son pruebas cortas, sin medición analógica ni calificaciónFPS.

Pruebas locales finales: 71 tests en 20 módulos, todos pasaron con el self-test aislado. La corrida monolítica previa terminó con fallo de procesoQt al compartir fixtures; se aísla cada módulo sin cambiar el recorridoGUI normal. MonitorV21 no importa versiones anteriores ni código de experiments en ejecución. Fuentes/recibo/manifest y documentación actualizados; landing conservó imágenes y presentación. Se retiraron2,86MB de ELF/map temporales, staging de instalación retirado; se conservan BIN/relay y respaldo pareado.


## Agrupación de audio del monitor · 22/11

Se incorpora `BufferedAudioResampler` sólo a RADIO: reúne aproximadamente 4 ms de entrada de banda base (más el paquete que completa el umbral) antes del remuestreo. La continuidad RF se verifica por paquete, como antes. Bloques grandes usan de inmediato el camino anterior. El filtro sinc, el corte0,44 × BANDA y la rejilla de salida permanecen iguales. El tiempo publicado se obtiene del contador de muestras, no del momento de llegada. Los bloques sin audio se publican como ausencia, evitando trabajo de nivel/medidor vacío. La entrada pendiente se copia y queda acotada; `flush()` procesa lo reunido sin inventar muestras futuras. La publicación de audio añade hasta unos 4 ms más un paquete; el look-ahead del filtro existente es adicional.

Comparación local con Python habitual, mediana de 7 corridas:1.000 bloques de27 muestras a74.626,9→40.000Hz:52,765→7,753ms (85,3% menos en remuestreo). Bloques109 a298.507→40.000Hz:51,560→8,603ms (83,3%). Para bloques grandes de tasa baja, diferencia dentro de variación (se conserva camino inmediato). Comparación del procesadorDSP completo con500 paquetes RF de872 muestras aADC8/2,388MS/s, banda12kHz y audio40kHz:227,619→195,430ms (14,14% menos). No equivale a esa ganancia de margen MCU ni FPS reales.

Pruebas: salida concatenada idéntica, rejilla/estado al drenar, tamaños variables/vacíos, propiedad de entrada pendiente y marcas temporales del procesador. Pasaron74 pruebas en 21 módulos aislados. Dos alternativas se conservan privadas sin incorporarse: decimación FIR adicional resultó más lenta, y el reemplazo directo por upfirdn no aportó mejora para los paquetes pequeños reales.

RADIO real integrada, ADC8/2,388MS/s,710kHz,banda12kHz,A0/40kHz:6,076 s,243.840 muestras DAC,sin errores y apagado confirmado. Margen durante audio+0,192%,pico9/40; sigue sin holgura sostenida. Informe `radio40_audio_batch4ms.json` y `.wire.json`. Firmware/relay siguen con los hashes de la pareja integrada; cambio exclusivo del monitor. Ventana no expuesta: no califica FPS visibles.


## Respuestas WAV por palabras · 22/11

Se ensayó e incorporó una generación de respuestas WAV con escrituras little-endian por palabras mediante memcpy (sin asumir alineación ni aliasing). Se escribe cada byte del paquete y se conserva el CRC completo. Referencia anterior congelada en `tests/v21/fixtures/wav_reply_reference.h`; prueba ASan/UBSan compara 20.000 respuestas en cuatro alineaciones y búferes prellenados. No cambia decodificador, formatos PCM, ACK, validaciones ni reloj.

Candidato privado sobre el conjunto integrado y agrupación4ms: RADIO real710kHz, ADC8/2,388MS/s, banda12kHz, A0/40kHz pasó6,057s/242.560muestras, apagado confirmado, margen de audio+0,506%,pico6/40. Preparación agrupada por lote previo WAV+RF:145,35→99,10µs frente a la corrida anterior; RF+RF permaneció~76µs. Son corridas distintas y contadores del lote anterior, no tiempos individuales de encode aislado. La mejora es coherente con la región modificada, no una garantía de margen. Restauración privada10,029s/401.408muestras sin dropped/fatal, staging retirado.

Respaldo antes de incorporar en `respaldos/parejas/v21_pre_reply_encoder_20261122` (720KiB). Instalador ahora exige respaldo que coincida con la identidad y los dos binarios actuales y reporte nuevo. Pareja incorporada: firmware `f209a4ef609c2e7e47b79583c70ea7bc2e17485cc19a2361c22b04721207e017`, mismo relay `9a05a8cd09f2c267a1dde79925fedd83652a49a56c9870c0e64ca84c470520e0`; recibo/fuentes verificados y perfil seguro10,027s sin pérdidas/fatal. Reporte `reply_words_install.json`.

Confirmación normal integrada:12,072s,483.840muestrasDAC, sin errores y apagado confirmado; margen durante audio+1,262%,pico4/40,slack mínimo2249ticks. No compara FPS visibles ni califica estabilidad prolongada. Informe `radio40_reply_words_integrated12.json` y `.wire.json`.

Siguiente cuello observado:725 finales de nodo RF seguidos de trama vacía durante audio, con753CHUNK y17QUERY. Revisar la interacción entre ACK y fin de nodo antes de aumentar tasas: puede desperdiciar medias transferencias. Un cambio de prefetch requerirá conservar explícitamente propiedad de cada nodo hasta EOT; no adelantar su liberación para ocultar ese coste.

### Prefetch privado de dos nodos · 22/11

`experiments/v21/node_prefetch/` conserva cada nodo hasta EOT validado en FIFO,
limita a dos reservas y drena antes de reconfigurar. Primer binario privado
`2761a8cf59d472740d8df09945c9ce328483688feaa6896ff76f9465621ebec9`
compiló (96100bytes de RAM dinámica). RADIO40k llegó a Play, pero el flujo cerró
tras62720muestras reproducidas observadas y cola39/40. No se incorpora.

Durante Play no hubo finalesRF+Idle (antes725 en12s), pero preparar RF+RF costó
162,65µs frente75,59µs del control. La hipótesis siguiente es el despertar del
empaquetador al devolver scratch dentro de la preparación: la variante
`--deferred-scratch` devuelve esos créditos una vez armado SPI y publicado READY,
para solapar el trabajo con la transferencia. No cambia cuándo se libera el
nodo ADC completo. Resultado corto:6,092s de RADIO40k,243840muestras
reproducidas,cola8/40,erroresvacíos y apagado confirmado. Preparación RF+RF
48,22µs y WAV+RF46,93µs. Persisten360 finalesRF+Idle durante Play
(~59/s, similar al control). Hipótesis: la espera exclusiva por EOT no despierta cuando
el productor publica otro nodo. Próximo: notificación conjunta de datos/
completados o aislar primero el beneficio de devolver scratch después de READY
sin cambiar el número de nodos ni el significado del contador. No incorporado.
Binario privado `6a49a92226355a75dd019094512c7d4f20b12c6aa1cb6f563122d788156e9e72`,
reporte `node_prefetch_deferred_radio40_short.json`.

La restauración del primer ensayo fue verificada: pareja f209/9a05, perfil
seguro10,03s/401408muestras, sin pérdidas ni fatal. Reportes
`node_prefetch_radio40_short{,.wire,.trial}.json`. Campo108 del candidato mide
cadencia entre observaciones EOT; se suprimen sus márgenes derivados y la
aceptación de holgura. Tests locales no prueban estabilidad física ni FPS.

Regresión final:75tests en22módulos aislados pasaron. En la primera corrida el proceso del móduloQt de recorte terminó sin traceback; su repetición con faulthandler pasó y la corrida completa posterior también. No se atribuye a la generación de paquetes del MCU. Se conservaron fuentes, BIN/relay y respaldos pareados; se retiraron2,85MB de ELF/map privados y el staging remoto. El Q quedó con la pareja nueva y sin lector activo.

La segunda variante también restauró fuentes/binarios de f209/9a05 y pasó
perfilseguro10,03s/401408muestras sin pérdidas ni fatal. No quedan ensayos activos.

### Scratch después de READY, sin prefetch · 23/11

Variante privada `--scratch-only`: sólo cambia sketch.ino; conserva un nodo
retenido hasta EOT, adquisición y contador108 originales. Binario
`b3f90ec3244207f9dc942835fa008b2b2a8d082f345d608fd51181cf1518d9ac`.
Prueba RADIO40k a ADC8/2388059S/s:6,094s/244480muestras reproducidas, sin
errores y apagado confirmado. Margen medio6,344%,cola15/40. Preparación
RF+RF48,80µs y WAV+RF47,99µs. No pasa holgura ni certifica FPS visibles.

Control posterior sobre f209, mismos ajustes:6,003s/240640muestras, sin
errores y apagado confirmado; margen0,647%,cola8/40. Son ensayos cortos
secuenciales: mejora media+5,70puntos, pero el pico de cola fue peor en el
candidato; no afirmar estabilidad prolongada ni una mejora de todos los
extremos. Reportes `scratch_only_radio40_short_20261123{,.wire,.trial}.json`
y `scratch_only_control_radio40_20261123{,.wire}.json`.

Candidato restaurado y perfil seguro10,03s/401408muestras sin pérdidas ni
fatal. Sigue instalada f209/9a05. Próximo: validar WAV/Synth con esta ruta y
una confirmación corta antes de incorporarla; no implementar todavía dos nodos.

### Incorporación confirmada · 23/11

La variante mínima está incorporada: firmware
`b3f90ec3244207f9dc942835fa008b2b2a8d082f345d608fd51181cf1518d9ac`,
relay9a05 sin cambios. Sólo ADC8 CH1/67ticks difiere: devuelve scratch después
de READY, reteniendo un nodo completo hasta EOT y sin cambiar contador108.

Confirmación previa: RADIO40k13,259s/531200muestras,margenmedio6,488%,
cola22/40; WAV y Synth1voz avanzaron y apagaron correctamente. Todas las
aserciones pasaron. No califica estabilidad prolongada, holgura ni FPS visibles.
77pruebas/23módulos validados: se corrigió la expectativa de igualdad con V20
para sketch.ino y se repitieron ese módulo y el contrato (6pruebas PASS).

Respaldo completo f209/9a05 en `respaldos/parejas/v21_pre_scratch_ready_20261123`
(720KiB). Instalación transaccional, perfilseguro10s, hashes y fuentes verificadas;
recibo actualizado para Preparar/Restablecer y conexión normal. Evidencia:
`scratch_only_audio_confirm_20261123{,.wire,.trial}.json`,
`scratch_ready_validation_20261123.json`, `scratch_ready_install_20261123.json`.
No se incorporó el prefetch de dos nodos ni se ampliaron otras tasas.

Control normal posterior a instalación: RADIO40k6,081s/243200muestras,
margen6,724%,cola3/40,erroresvacíos,apagado confirmado y workerliberado.
Reporte `scratch_ready_integrated_radio40_20261123{,.wire}.json`.

Prueba23/11 ADC8/66ticks (2,424MS/s), RADIO40k: flujo cerrado, 9600 muestras reproducidas, cola40/40, margen medio durante audio −4,15%; no califica. El ajuste scratch incorporado y el batching relay se aplican sólo a67ticks, por lo que este ensayo no prueba esos ajustes a66. Q restablecido en perfil seguro con pareja vigente; informes `adc8_2424_radio40_20261123{,.wire}.json` y `adc8_2424_recovery_20261123.json`.

23/11 candidato privado ADC8/66ticks con scratch tras READY y batching/accept relay: RADIO40k6,064s/242560muestras sin errores, apagado confirmado, margenmedio5,609%, picoacumulado20/40; headroom_pass=false, sin calificar estabilidad prolongada. Firmware82738092 relay841adfb3. Pareja anterior restaurada, perfilseguro10,03s/401408muestras sin pérdidas/fatal. Reportes `rate2424_optimized_radio40_20261123{,.wire,.trial}.json`. Candidato no incorporado; falta confirmación y compatibilidad.

23/11 incorporada pareja ADC8/66: firmware827380921c9e5ba1d2c82a646f2b67b6d0f664b46ef38289b6ee517e5fd765f4, relay841adfb3f57bf5b22f1cf6d8a68e6369bc0b37aaa085fdb51928f4f81b7a9f6e. Confirmación privada RADIO13,148s/526080muestras, margen5,54%,cola3/40; WAV y Synth pasaron. Prueba normal instalada6,095s/243840muestras, margen4,62%,cola15/40, sin errores y apagado confirmado. No califica holgura sostenida ni FPS visibles. Respaldo `respaldos/parejas/v21_pre_2424_20261123`; reportes `rate2424_optimized_confirm_20261123.json`, `rate2424_install_20261123.json`, `rate2424_integrated_radio40_20261123.json`.

23/11 US a2,424: auxiliares de2MHz incorporados en monitor, prueba localPASS; ensayo físico cerró flujo durante Scan y no completó restauración desde GUI; Q recuperado y perfil seguro verificado (`us_2424_recovery_20261123.json`). No considerar US validado. Línea base ADC10/118ticks RADIO40k:6,079s/243200muestras, margen10,68%,cola2/4, sin errores; `adc10_radio40_baseline_20261123{,.wire}.json`. La liberación scratch ADC8 no se extrapola a formatos con buffers pipelined; requiere diseño y prueba separados. ADC12/14 pendientes.

23/11 US ADC8/66: auxiliares80/86 WORD (2,000/1,860 MS/s) completaron tres capturas y restauraron FS original;37 hipótesis RF, no confirmación individual de emisoras. Pasó también Scan con A0 y reanudación (`us_2424_word_aux_20261123.json`, `us_2424_word_a0_20261123.json`). Referencias RADIO40: ADC10/118 6,079s/margen10,68%/cola2 de4; ADC12/145 6,058s/13,35%/2 de4; ADC14/160 6,069s/12,10%/2 de4. Sin errores, apagados confirmados. Ensayos cortos no califican estabilidad sostenida. Pendiente candidato relay batch aislado y revisión de propiedad pipelined para 10/12/14.

23/11 relay privado batch en 10/118,12/145 y14/160, RADIO40 ~6s cada uno: todos pasaron audio/Stop; margen base→batch 10:10,68→10,60%,12:13,35→13,31%,14:12,10→12,25%. Pico cola respectivamente2→2,2→4,2→4. Sin ventaja clara y colas peores en12/14; no incorporado. Ventanas no expuestas; FPS no evaluados. Cada ensayo restauró pareja82738092/841adfb3 y pasó perfil seguro10s sin pérdidas. Informes `relay_batch{10,12,14}_radio40_20261123{,.wire,.trial}.json`. Firmware sin cambios.

23/11 pruebas privadas a tasas mayores con RADIO40: ADC10/116 1,379310MS/s cerró flujo antes de audio, cola4/4; ADC12/144 1,111111MS/s pasó6,007s/240640muestras, margen12,37%,cola3/4; ADC12/142 1,126760MS/s cerró flujo tras76160muestras, cola4/4, margenobservado9,96% sin validar. Q recuperado perfil seguro tras ambos cierres; no promover. En14 no hay perfil de menos de160ticks en firmware actual; requiere pareja candidata. `tools/v21_high_bits_probe.py` añade perfiles sólo al proceso y verifica fuentes de pareja. Informes `adc10_116_radio40_20261123`, `adc12_144_radio40_20261123`, `adc12_142_radio40_20261123` y recoveries asociados.

23/11 adaptación pipelined: modelo privado `experiments/v21/node_prefetch/pipelined_contract.h` separa disponibilidad del scratch tras copia de la propiedad del nodo hasta EOT exitoso. Prueba local ASan/UBSan cubre tres buffers, reutilización, drenaje y fallo físico. No conectado al firmware ni validado en Q; próximo implementar créditos separados y barrera de configuración antes de probar 10/116 y12/142.

23/11 candidato privado a31c5b8 (relay841adfb3) separa scratch reutilizable y nodo retenido hasta EOT para ADC10/116 y ADC12/142; SPI físico sin cambio. RADIO40, WAV y Synth pasaron confirmaciones:10bits 13,179s/527360muestras,margen24,93%,cola2/4;12bits 13,185s/527360muestras,margen24,69%,cola3/4. Primera corrida~6s ambas pasó. Pareja82738092/841adfb3 restaurada después de cada prueba, perfil seguro10s/401408muestras sin pérdidas/fatal. Aún privado: revisar regresión de cambios de perfil, recuperación y equivalencia antes de incorporar; no califica estabilidad prolongada ni FPS. Reportes `high_split{10,12}_confirm_20261123{,.wire,.trial}.json`.

23/11 ADC12/140 con adaptación scratch/EOT privada: RADIO40 cerró flujo tras88960muestras, cola4/4, margen medio22,73%; promedio no captura agotamiento de cola. Q restaurado y perfil seguro10s sin pérdidas. Candidato47149c5, informe `high_split12_140_radio40_20261123{,.wire,.trial}.json`; no incorporado. ADC10/116 y ADC12/142 permanecen candidatos previamente confirmados.

23/11 pareja privada perfiles nuevos: firmware8b0dd0e1, relayfde535f1; ADC10/112 (1,428571MS/s) RADIO40 pasó6,099s/244480muestras, margen8,87%,cola2/4,headroom_pass=false; ADC14/156 (1,025641MS/s) pasó6,096s/243840muestras,margen11,96%,cola3/4,headroom_pass=true. Ventana14 oculta, FPS no evaluados; sin validación analógica ni sostenida. Cada ensayo restauró pareja82738092/841adfb3 y perfil seguro10s sin pérdidas/fatal. Nuevos perfiles son privados, no incorporados. Reportes `new_high10_112_radio40_20261123{,.wire,.trial}.json`, `new_high14_156_radio40_20261123{,.wire,.trial}.json`.

23/11 confirmaciones perfiles nuevos: ADC10/112 RADIO40 cerró tras471040muestras y cola4/4, margenmedio9,05%; no incorporar. ADC14/156 pasó13,188s/527360muestras,margen11,59%,cola3/4, WAV/Synth/Stop pasaron; falta validar precisión analógica y transiciones antes de promover. Ambas pruebas restauraron pareja vigente y perfil seguro10s sin pérdidas. `new_high10_112_confirm_20261123{,.wire,.trial}.json`, `new_high14_156_confirm_20261123{,.wire,.trial}.json`.

26/11 candidato privado cola16 para ADC10/112 y14/156 + batching TCP en ambos: RADIO40 pasó10bit12,096s/483840muestras, margen12,88%,cola7/16; 14bit12,089s/483840muestras,margen15,57%,cola3/16. Primer candidato cola16 sin batching cerró con último pico2/16 y relay informó send=-1; errno no registrado, causa exacta no confirmada. Scan US14 con A0 volvió a cerrar flujo; no promover hasta resolver transiciones. Cada ensayo restauró pareja82738092/841adfb3 y perfil seguro10s sin pérdidas. Reportes `queue16_batch_high{10,14}_20261126{,.wire,.trial}.json`, `queue16_batch_high14_us_20261126{,.wire,.trial}.json`. Fuentes privadas `experiments/v21/node_prefetch/queue16_high_stage.py`.

26/11: US candidato 14/156 con auxiliares nativos160/170 completó capturas, restauración y transición A0, una hipótesis; margenmezclado14,18% y pico4 (mezcla fases/perfiles, no califica holgura). Primer intento10/112 US a710kHz no inició RADIO por banda cruzando Nyquist; reporte inválido para Scan, plazo privado venció y Q restaurado. Repetido a700kHz con auxiliares118/122: capturó tres perfiles, restauró y reanudó A0 sin errores, una hipótesis; no confirma identidad de emisora. Ambos ensayos restauraron pareja vigente y controlseguro10s sin pérdidas. `queue16_high14_us_native_20261126{,.wire,.trial}.json`, `queue16_high10_us_700_20261126{,.wire,.trial}.json`. Candidatos privados; falta precisión analógica y confirmación más amplia.

26/11 cola16+batch, confirmaciones RADIO/WAV/Synth: ADC10/112 a700kHz13,181s/527360 muestras, margen13,27%,cola9/16,headroom_pass=false; ADC14/156 13,200s/528000muestras,margen13,78%,cola4/16, sin errores. Q restaurado y perfilseguro10s sin pérdidas tras cada ensayo. Geometría SRAM16 y rebind cubiertos por `tests/v21/test_queue16_high_candidate.py` con ASan/UBSan. CH1 antena sin batería: precisión analógica no evaluada; pendientes prueba con señal conocida, robustez sostenida e integración pareada. Informes `queue16_high10_all_audio_20261126{,.wire,.trial}.json`, `queue16_high14_all_audio_20261126{,.wire,.trial}.json`.

26/11 incorporada pareja experimental high16: firmware2e088536da5349e1b72bce5462496857dd684b97b634e6f516ed08b8078e000f, relay0a569058899317162c3bc4167b70c15c7ce0ea63b7e565ad5712c48871bdc14d. Perfil ADC10/112 1,428571MS/s y ADC14/156 1,025641MS/s, cola16, scratch separado y TCP por lote. 82 pruebas/25 módulos PASS, instalación transaccional y perfil seguro verificados. Validación normal RADIO40:10bit6,005s/240000muestras,margen11,65%,cola5/16,headroom_pass=false;14bit6,083s/243840muestras,margen13,96%,cola3/16. US10 normal+A0 tres capturas/restauración/reanudación PASS,7 hipótesis sin identificación confirmada. Confirmaciones privadas RADIO/WAV/Synth y US14 previas PASS. CH1 antena sin batería: precisión analógica y pruebas sostenidas pendientes. Respaldo `respaldos/parejas/v21_pre_high16_20261126`; reportes `high16_install_20261126.json`, `high16_installed{10,14}_20261126{,.wire}.json`, `high16_installed10_us_20261126.json`.

26/11 corrección verificador: headroom_pass anterior usaba peak<4 incluso en cola16/40. Ahora usa capacidad declarada, conserva margen>=10%, slack>0 y exige slot libre; esto es criterio de corrida, no validación sostenida. En high16_installed10:11,65%, pico5/16, slack positivo cumplen esos umbrales;264/1542 nodos superaron presupuesto individual, absorbidos sin pérdidas en ensayo corto. No se reescriben reportes históricos.

Perfil privado extreme8 con RADIO20: ADC8/65=2,461538MS/s pasó6,012s/120320muestras, margen4,28%,cola8/40; no cumple objetivo6% ni el umbral actual10%. ADC8/64=2,5MS/s cerró flujo antes del audio; cola pico10/40 en últimas tramas, no afirmar causa. Ambas pruebas restauraron pareja2e088536/0a569058 y controlseguro10s sin pérdidas. Reportes `extreme8_{65,64}_radio20_20261126{,.wire,.trial}.json`. Fuentes privadas `experiments/v21/node_prefetch/extreme8_stage.py`; no incorporado.

26/11 EXTREME8:65ticks RADIO20 confirmación12,805s/257280muestras, margen4,53%, cola16/40; WAV/Synth pasaron. 64ticks primera falla tramaCRC válida dropped0 fatal1 cola10/40. Diagnóstico separado: corrida6,078s pasó; repetición falló con reason1 (lapso entre sondeos >= período nodo), dropped0,fatal1,cola11/40; diagnóstico altera tiempos. Priorizar productor sólo64ticks permitió12,002s instrumentados y12,873s sin instrumentación (RADIO20/WAV/Synth), último margen2,69%,cola28/40; ventanas ocultas. No califica holgura ni estabilidad, sin validación analógica. Pareja vigente restaurada y perfil seguro10s sin pérdidas después de cada prueba. Informes `extreme8_65_confirm_20261126`, `extreme8_64_reason_repeat_20261126`, `extreme8_64_priority_20261126`, `extreme8_64_priority_clean_20261126`. Código privado en experiments/v21/node_prefetch/extreme8_stage.py; binario `/private/tmp/v21_extreme8_priority_clean_20261126`.

26/11 repetición sin instrumentación, ADC8/64 con prioridad del productor y RADIO20/WAV/Synth:12,912s/258560muestras, margenmedio3,014%,cola14/40; sin errores, Stop confirmado; ventana oculta, FPS no evaluados. Primer pase12,873s/margen2,695%/cola28/40. Ambos sin criterio de margen10%; estabilidad prolongada/precisión analógica pendientes. Q restaurado y perfilseguro10s/401408 muestras sin pérdidas. Informe `extreme8_64_priority_clean_repeat_20261126{,.wire,.trial}.json`. Preparación RF+RF ~49µs, comprobación ~51µs y WAV+RF ~49/52µs, similares a 65ticks; no implica causalidad. Candidato extremo sigue privado.

26/11 EXTREME8/64 prioridad productor, RADIO20 aislada:12,085s/241920muestras, margenmedio2,636%, picoacumulado30/40, sin errores y apagado confirmado; ventana no expuesta. Control seguro10,026s/401408muestras sin pérdidas tras restauración. Informe `extreme8_64_priority_radio_only_20261126{,.wire,.trial}.json`. En ensayos all-audio previos radio_playing mezcla también WAV/Synth, no atribuir ese promedio exclusivamente a RADIO. Medias RF+RF preparación~49µs comprobación~51µs en64 y65, sin mostrar por sí solas causa del margen. Sin validación sostenida ni analógica.

## Confirmación con antena activa · 26/11

| Perfil CH1 | RADIO/A0 | Resultado |
| --- | --- | --- |
| 8 bits · 2,5 MS/s [extreme] | 20 kHz | 60,10 s, 1.201.920 muestras reproducidas, margen medio 3,18 %, cola pico 26/40. |
| 8 bits · 2,5 MS/s [extreme] | 20 kHz | Scan US completó tres perfiles, restauró la tasa original y reanudó A0. 45 candidatos. |
| 10 bits · 1,429 MS/s | 40 kHz | Scan US completó tres perfiles, restauró la tasa original y reanudó A0. 25 candidatos. |
| 14 bits · 1,026 MS/s | 40 kHz | Scan US completó tres perfiles, restauró la tasa original y reanudó A0. 20 candidatos. |

Los cuatro informes registran cero errores de aplicación y apagado confirmado. Los candidatos del escaneo son hipótesis. La ventana no estuvo expuesta y falta una referencia analógica conocida para medir precisión. La cola de 26/40 y el margen de 3,18 % dejan pendiente la calificación de holgura de [extreme]. En ese perfil el selector de RADIO deshabilita 40 kHz desde la selección y, al salir, espera la confirmación de la nueva tasa antes de habilitarla.

Evidencia en `diagnosticos/resultados_v21/antenna_extreme8_2500_radio60_20261126.json` y su informe `.wire.json`, y en `antenna_extreme8_2500_us_20261126.json`, `antenna_live10_us_20261126.json` y `antenna_live14_us_20261126.json` del mismo directorio.

## Escalones CH1 de 10 y 12 bits · 26/11

Pareja experimental aislada con cola de 16 nodos y batching TCP acotado. Se conserva el solapamiento de scratch y el plazo de liberación del nodo. Prueba local de geometría y rebind con ASan/UBSan aprobada.

| Perfil | RADIO/A0 a 40 kHz | Margen medio | Cola pico |
| --- | ---: | ---: | ---: |
| ADC10/110 · 1,455 MS/s | 6,00 s · 240.640 muestras | 9,38 % | 4/16 |
| ADC12/142 · 1,127 MS/s | 6,08 s · 243.200 muestras | 25,78 % | 2/16 |
| ADC12/140 · 1,143 MS/s | 12,11 s · 484.480 muestras | 24,53 % | 3/16 |

Los tres ensayos terminaron sin errores y con apagado de A0 confirmado. En cada caso se restauró la pareja integrada y se verificó adquisición continua a tasa segura durante 10 s, con cero pérdidas y cero errores fatales. ADC10/110 quedó bajo el umbral de margen del 10 %. ADC12/140 es el candidato preferido de 12 bits para validar transiciones y Scan US. Quedan pendientes FPS visibles y precisión analógica. Tasas todavía fuera del catálogo.

Binarios temporales en `/private/tmp/v21_faster_10_12_20261126` y reportes en `/private/tmp/v21_faster_results_20261126`. Para reconstruir la pareja aislada se usa `python -m experiments.v21.node_prefetch.build --faster-10-12 --output <directorio>`.

### Segundo escalón CH1 · 26/11

RADIO/A0 a 40 kHz, banda de 12 kHz, con la pareja experimental de cola 16. Los saltos se calculan respecto de ADC10/110 y ADC12/140.

| Perfil | Aumento | RADIO/A0 | Margen medio | Cola pico |
| --- | ---: | ---: | ---: | ---: |
| ADC10/108 · 1,481 MS/s | 1,85 % | 6,09 s · 243.840 muestras | 8,11 % | 2/16 |
| ADC12/132 · 1,212 MS/s | 6,06 % | 12,09 s · 483.840 muestras | 8,54 % | 2/16 |

Ambos ensayos terminaron sin errores registrados y confirmaron el apagado de A0. Ambos quedaron por debajo del criterio de margen medio del 10 %. En 12 bits hubo 53 nodos fuera del presupuesto de envío frente a 6 en ADC12/140, en ensayos de unos 12 s. Los perfiles siguen fuera del catálogo. El control tras cada restauración de la pareja instalada adquirió 401.408 muestras a tasa segura sin pérdidas ni errores fatales. La ventana no estuvo expuesta. Quedan pendientes Scan US, precisión analógica y estabilidad sostenida.

Prueba local ASan/UBSan aprobada. Binarios temporales en `/private/tmp/v21_faster_108_132_fixed_20261126` y reportes GUI, wire y restauración en `/private/tmp/v21_faster_108_132_results_20261126`.

### Incorporado · ADC12/136 a 1,176 MS/s · 26/11

El selector de 12 bits ofrece **1,18 MHz · CH1**, con cola de 16 nodos. El ensayo de la pareja experimental capturó tres perfiles de Scan US (136, 145 y 150 ticks), restauró la tasa original y reanudó RADIO/A0 a 40 kHz. Registró 21 hipótesis, 1.071.360 muestras DAC, margen medio de 12,69 % y cola pico de 6/16. La comprobación con el monitor normal y la pareja ya instalada sostuvo 9,21 s de RADIO/A0, 368.000 muestras, margen medio de 11,33 % y cola pico de 2/16. Apagado de A0 confirmado en ambos ensayos.

La pareja instalada quedó verificada por recibo y adquisición a tasa segura. Respaldo previo en `respaldos/parejas/v21_pre_adc12_136_20261126`. Evidencia en `diagnosticos/resultados_v21/adc12_136_us_20261126.json`, `adc12_136_installed_20261126.json` y sus informes wire, más `adc12_136_install_20261126.json`. Los otros candidatos de la compilación siguen fuera del selector. El margen se conserva como indicador de diagnóstico. Los ensayos fueron cortos, con la ventana sin exposición y sin referencia de precisión analógica.

### Reductor adaptativo de RADIO · 26/11

Prueba con antena en CH1, dial en 710 kHz, banda RF de 12 kHz, adquisición ADC8/2,424 MS/s y A0 a 40 kHz. Se activó y se volvió a desactivar el reductor durante la misma reproducción. El DSP entregó 159.012 muestras con el reductor activo. A0 confirmó 686.720 muestras en 17,17 s de reproducción total, sin errores registrados y con apagado confirmado. Margen medio 5,16 %, cola pico 18/40 para el recorrido completo. Los resultados no separan margen por estado del reductor ni miden ruido o calidad analógica. La ventana no estuvo expuesta. Informe temporal en `/private/tmp/v21_denoise_live_20261126`.

### Revisión de eficiencia del monitor · 26/11

El worker usa `RadioDSP` y la interfaz conserva sus historiales en `RadioTimeline`. Se eliminan cuatro reservas NumPy sin uso en el worker (6.400.000 bytes por instancia). Para relaciones enteras, el remuestreador usa una vista con paso fijo y una sola fila de coeficientes. La prueba local con bloques variables conservó exactamente las muestras y los contadores en relaciones enteras y fraccionarias. El audio de la cadena de 2,424 MS/s coincidió con la referencia, con el reductor adaptativo activado y desactivado. Seis pruebas de regresión focalizadas pasaron.

En el UNO Q, ADC8/2,424 MS/s con antena a 710 kHz, banda de 12 kHz y RADIO/A0 a 40 kHz sostuvo 9,18 s y 367.360 muestras DAC, sin errores registrados y con apagado confirmado. Cola pico 3/40 y margen medio 5,45 %. Ventana sin exposición. Firmware y relay sin cambios. El informe temporal está en `/private/tmp/v21_radio_efficiency_20261126`.

### V(t) visible con RADIO/A0 · 26/11

ADC8 CH1 a 2,424 MS/s, RADIO sintonizada a 710 kHz, banda de 12 kHz y A0 a 40 kHz. Qt informó exposición en todos los registros entre los segundos 10 y 39. En ese intervalo V(t) mostró 24,45 cuadros/s con datos nuevos y 25,76 repintados/s. El Q cerró el flujo antes de los 60 s previstos. A0 había confirmado 1.237.120 muestras (30,93 s de audio). Margen medio durante reproducción 5,26 %, cola pico 20/40. El último dato de cola no confirma el motivo del cierre.

El primer control de tasa segura también encontró el flujo cerrado. Restablecer Q recuperó la misma pareja V21 y confirmó el perfil seguro. Resultados temporales en `/private/tmp/v21_visible_20261126`.

**Repetición y control.** A 2,424 MS/s el segundo intento cerró antes de iniciar A0. En ambos rechazos el relay guardó una trama con CRC correcto, `dropped=0` y `fatal=1`. Los picos de cola fueron 20/40 y 6/40. El campo fatal confirma el fallo de adquisición, pero el firmware instalado no codifica el motivo específico en esa trama. Los ensayos anteriores a 2,424 MS/s con RADIO/A0 habían pasado corridas cortas. Restablecer Q verificó 401.408 muestras continuas en el perfil seguro tras el segundo cierre.

Control visible a 2,388 MS/s con los mismos ajustes de RADIO/A0. Sostuvo 63,19 s y 2.526.720 muestras DAC, con apagado confirmado, 24,3 FPS de datos nuevos entre los segundos 10 y 65,6, margen 6,46 % y cola pico 22/40. La exposición se confirmó en todos los registros de ese intervalo. Evidencia temporal en `/private/tmp/v21_visible_20261126`.

**Comparación A/B del DSP del monitor.** Misma pareja instalada y corrida visible a ADC8/2,424 MS/s, RADIO 710 kHz, banda 12 kHz y A0 a 40 kHz. Se reprodujo la ruta anterior en una instancia temporal con los historiales del worker y el remuestreador anterior, seguida de la ruta actual. Ambas completaron la prueba y confirmaron apagado. DSP anterior: 63,19 s, 22,55 FPS con datos nuevos, margen medio 5,17 %, cola 23/40. DSP actual: 63,17 s, 23,71 FPS, margen 4,93 %, cola 29/40. Qt informó exposición en todos los registros de cada intervalo de medición. La relación del remuestreador fue 125/66, por lo que la optimización de paso entero no intervino. Una corrida por variante confirma funcionamiento durante un minuto y deja abierta la causa de los dos fallos anteriores. Informes `previous_dsp*` y `current_ab*` en `/private/tmp/v21_visible_20261126`.

**Diagnóstico de fallos de adquisición a 2,424 MS/s.** Se reutilizó el instrumentador privado con `--acquisition-diagnostic`, sin cambiar relay, catálogo ni pareja instalada. Distingue exceder un período entre sondeos, error de hardware, fallo de validación, pérdida de propiedad DMA, copia fuera de plazo y falta de tiempo antes de que DMA reutilice el búfer. Se verificó localmente el decodificador de fallos. En placa, dos corridas visibles con RADIO/A0 a 40 kHz (objetivos 60 s y 20 s) terminaron sin cierre y confirmaron apagado. La primera tuvo un error del recolector al leer stderr después del ensayo, corregido y verificado en la segunda. Ambas restauraron la pareja instalada y pasaron 10 s a tasa segura sin pérdidas. El fallo intermitente sigue sin motivo confirmado. Informes temporales en `/private/tmp/v21_2424_fatal_results_20261126`.

### Inventario de fases del remuestreador · 27/11

Se enumeraron las tasas seleccionables de V21, incluidas las visibles con «Mostrar todas las tasas», los anchos RF válidos, US encendido y apagado y las salidas RADIO de 20 y 40 kHz. A 2,50 MS/s se contó sólo la salida de 20 kHz. De 4.010 combinaciones válidas, 278 usan la ruta de paso entero y 3.732 usan coeficientes fraccionarios precalculados. Ninguna recalcula los coeficientes por bloque. El denominador máximo fue 3.333, dentro del límite de 4.096 de la tabla exacta. A 2,424 MS/s, banda RF de 12 kHz y salida de 40 kHz, la relación es 125/66. Se conserva el cálculo dinámico para entradas fuera de las combinaciones actuales. Quedan las copias de ventanas en la ruta fraccionaria como oportunidad distinta de optimización.

### Reserva de RADIO/A0 a 20 kHz · 27/11

Comparación visible a ADC8/2,50 MS/s con banda RF de 12 kHz, sintonía inicial de 710 kHz y un cambio a 711 kHz. Se cambió temporalmente el objetivo de llenado de 22 a 12 bloques PCM12 y se mantuvo el máximo de 22 para permitir que el receptor aumentara la reserva si hacía falta. Cada mediana usa cuatro registros periódicos durante reproducción.

| Objetivo | Audio continuo | Pendiente en DAC | Pendiente total host + DAC | Pico cola RF |
| --- | ---: | ---: | ---: | ---: |
| 22 bloques | 20,88 s | 672 ms | 1.082 ms | 23/40 |
| 12 bloques | 21,18 s | 352 ms | 807 ms | 18/40 |

Ambas corridas completaron la sintonía y confirmaron apagado, sin errores. El objetivo de 12 bloques no necesitó crecer en esta corrida. La reserva de audio bajó alrededor de 275 ms; esa diferencia es un estimador a partir de muestras pendientes y queda pendiente medir la latencia física. No alcanza para calificar estabilidad sostenida. Se conserva el ajuste de producción. Informes en `/private/tmp/v21_radio20_buffer_20261127`.

**Incorporación del objetivo inicial de 12 bloques.** Repetición visible del candidato a ADC8/2,50 MS/s con RADIO/A0 a 20 kHz y resintonía de 710 a 711 kHz. Sostuvo 63,20 s y 1.263.360 muestras DAC, sin errores y con apagado y cierre confirmados. Pico RF 31/40 y margen medio 2,77 %. En el primer intento se superó el minuto, pero la ventana de prueba quedó trabada al cerrar. La muestra de pila mostró Qt esperando dentro de `QObject.sender()`; se cambió el aviso de fin de hilo para entregar la identidad explícitamente al hilo GUI. La repetición verificó la salida normal. El objetivo inicial de 12 queda en el monitor para 20 kHz y puede crecer hasta 22. A 40 kHz el objetivo inicial sigue en 22. No se midió latencia analógica. Informe en `/private/tmp/v21_radio20_buffer_20261127/target12_60_retry.json`.
