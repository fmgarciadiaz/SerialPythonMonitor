# Continuidad vigente · V21 integrada · 23/11/2026

V21 es la pareja experimental de trabajo, instalada con recibo propio y fuentes verificadas. V20 sigue intacta como respaldo; V17–V19 permanecen en histórico.

- 26/11 · ADC12/136 incorporado en la pareja V21 y visible como 1,18 MHz · CH1. Scan US 136/145/150 con retorno y reanudación A0 pasó (cola 6/16); verificación normal RADIO40 9,21 s, margen 11,33 %, cola 2/16 y apagado confirmado. Pareja y respaldo verificados. Detalle en docs/V21_MARGEN_ACTUAL.md.

- 26/11 · V21 instalada con [extreme] 8 bits/2,5 MS/s. Con antena activa, RADIO/A0 20 kHz sostuvo 60,10 s y 1.201.920 muestras (margen medio 3,18 %, cola pico 26/40). Scan US con RADIO/A0 completó tres perfiles, volvió a la tasa original y reanudó A0 (45 candidatos). También pasaron Scan US y reanudación con ADC10/112 y ADC14/156 a 40 kHz. El selector de RADIO deshabilita 40 kHz en [extreme]. Falta calificar holgura, FPS visibles y precisión con señal conocida. Detalle en docs/V21_MARGEN_ACTUAL.md.

- EXTREME8/64 prioridad: RADIO20 aislada pasó12,085s margen2,636%,picoacumulado30/40,sin errores; ensayos all-audio mezclaban en métrica playing también WAV/Synth. Q restaurado/perfil seguro, no califica holgura ni FPS; detalle docs/V21_MARGEN_ACTUAL.md.

- EXTREME8/64 prioridad productor, repetición limpia RADIO20/WAV/Synth pasó12,912s/258560muestras,margen3,014%,cola14/40; pase previo2,695%/cola28. Ventana oculta, no califica holgura ni estabilidad sostenida/analógica. Q restaurado y perfilseguro; código/binario privados, no incorporado. Ver docs/V21_MARGEN_ACTUAL.md.

- EXTREME8 2,5MS/s: diagnóstico encontró fatal reason1 sondeo excedió un período de nodo, cola12/40, dropped0. Prioridad productor mayor sólo64ticks: ensayo limpio RADIO20/WAV/Synth pasó12,873s margen2,69%,cola28/40; previo instrumentado12s pasó. Sin calificar estabilidad/FPS/analógico, privado; Q restaurado y seguro. Detalle docs/V21_MARGEN_ACTUAL.md.

- 26/11 corrección headroom: observador usa capacidad real (antes peak<4 incluso cola16). 10bit instalado 11,65%, pico5/16 cumple umbrales de esa corrida, con264/1542 nodos sobre presupuesto individual; no demuestra estabilidad sostenida. EXTREME8 RADIO20 privado:65ticks 2,462MS/s pasó6,012s margen4,28% cola8/40;64ticks 2,5MS/s cerró antes de audio,último pico10/40. Q restaurado/perfilseguro; binario `/private/tmp/v21_extreme8_20261126`, no incorporado.

- INCORPORADO26/11 high16 firmware2e088536 relay0a569058: tasas10/112 1,429MS/s y14/156 1,026MS/s, cola16, recepción normal RADIO40 pasó6s (margen11,65% cola5/16 y13,96% cola3/16), US10+A0 pasó; 82tests/25módulos, recibo/identidad verificados. Analogía pendiente: CH1 antena sin batería; 10 headroom_pass=false. Respaldo `respaldos/parejas/v21_pre_high16_20261126`; ver docs/V21_MARGEN_ACTUAL.md.

- 26/11 cola16+batch: RADIO/WAV/Synth confirmados ~13s ambos:10/112 margen13,27% cola9/16 (headroom_pass=false),14/156 margen13,78% cola4/16. SRAM/rebind prueba ASan PASS. Q restaurado/perfilseguro; CH1 antena sin batería, precisión analógica pendiente de señal conocida. Candidatos privados, ver docs/V21_MARGEN_ACTUAL.md.

- 26/11 candidatos cola16: Scan US+A0 pasó en14/156 con auxiliares160/170 y en10/112 con118/122 a700kHz; tres capturas, restauración y reanudación. Cada uno una hipótesis sin verificación de emisora. Intento10 a710 cruzaba Nyquist y fue inválido. Q restaurado/perfilseguro confirmado; candidatos siguen privados; falta precisión analógica y aceptación adicional.

- 26/11 cola16+TCP protegido candidato privado: RADIO40 10/112 pasó12,096s margen12,88% cola7/16; 14/156 pasó12,089s margen15,57% cola3/16. US14 con A0 aún cierra flujo en transición; no incorporar. Pareja V21 restaurada/perfilseguro confirmado. Ver docs/V21_MARGEN_ACTUAL.md y candidato `/private/tmp/v21_high_queue16_batch_20261126`.

- Confirmaciones privadas: ADC10/112 cerró tras471040muestras,cola4/4,margen9,05%: no promover. ADC14/156 pasó RADIO13,188s,margen11,59%,cola3/4 y WAV/Synth; falta precisión analógica/transiciones. Q restaurado y perfil seguro verificado; detalles docs/V21_MARGEN_ACTUAL.md.

- Perfiles privados nuevos 10/112 1,429MS/s y14/156 1,026MS/s: RADIO40 ~6s pasó; margen8,87% cola2/4 y11,96% cola3/4 respectivamente. Pareja restaurada/perfil seguro verificado; no incorporados, FPS y precisión analógica pendientes. Binarios privados en `/private/tmp/v21_new_high_20261123`.

- ADC12/140 con scratch/EOT privado cerró flujo a88960muestras y cola4/4, pese a margenmedio22,73%; Q restaurado. Candidatos confirmados siguen10/116 y12/142. Para tasas más altas crear perfiles pareados; investigar picos/cola antes de asumir que promedio es holgura.

- Candidato privado a31c5b8: scratch separado de EOT para ADC10/116 y12/142. Confirmación RADIO40/WAV/Synth pasó:10 13,179s margen24,93% cola2/4;12 13,185s margen24,69% cola3/4. Pareja instalada restaurada y perfil seguro verificado. Falta probar transiciones/recuperación y equivalencia antes de incorporar; binario en /private/tmp/v21_high_split_20261123.

- Adaptación alta resolución: modelo privado de scratch/EOT en `experiments/v21/node_prefetch/pipelined_contract.h`, prueba ASan/UBSan PASS. Aún no conectado ni probado físicamente; requiere separar créditos y drenar nodos antes de reconfigurar para ensayar10/116 y12/142.

- Pruebas altas RADIO40: ADC10/116 cerró flujo antes de audio; ADC12/144 pasó6,007s/margen12,37%/cola3/4; ADC12/142 cerró tras76160muestras,cola4/4. Q recuperado. Perfiles privados en `tools/v21_high_bits_probe.py`; no incorporados. ADC14 mayor a1MHz requiere nueva pareja.

- Relay batch privado 10/12/14: pruebas RADIO40 pasaron ~6s; márgenes10,60/13,31/12,25% vs10,68/13,35/12,10 base, cola2/4/4 vs2/2/2. Sin ventaja clara; no incorporado. Pareja restaurada y control seguro10s en cada ensayo. Siguiente estudiar optimización pipelined preservando EOT o tasas superiores con perfil privado.

- US2424: auxiliares80/86 WORD sustituyen100/114; Scan real pasó tres capturas, restauración y prueba con A0. 37 hipótesis, sin confirmar emisoras individualmente. Referencias RADIO40 de10/118:10,68%,12/145:13,35%,14/160:12,10%, colas2/4, ~6s sin errores. Pendiente candidato relay batch aislado para10/12/14, respetando EOT de frame_sent.

- US23/11: perfiles auxiliares para ADC8/66 y67 añadidos (iguales a2MHz), test localPASS; Scan físico2424 cerró flujo, Q recuperado. No validado. ADC10/118 RADIO40 referencia6,079s,margen10,68%,cola2/4, sin errores. ADC12/14 y mejoras específicas pendientes; pipeline tiene propiedad distinta de ADC8.

- Incorporado23/11 ADC8/66 2,424MS/s: firmware82738092 relay841adfb3, recibo verificado; confirmación RADIO13,15s,margen5,54%,cola3/40, WAV/Synth pasaron; prueba normal6,095s,margen4,62%,cola15/40. No califica holgura sostenida. Respaldo `respaldos/parejas/v21_pre_2424_20261123`, detalles en docs/V21_MARGEN_ACTUAL.md.

- ADC8/66 candidato privado con optimizaciones conjuntas: RADIO40k pasó6,064s/242560muestras, margen5,609%, pico20/40, sin errores; no califica holgura. Pareja instalada restaurada y perfil seguro10s sin pérdidas. Falta confirmar e incorporar si corresponde; ver `rate2424_optimized_radio40_20261123`.

- 23/11: ADC8/66ticks 2,424MS/s con RADIO40 cerró flujo,9600muestras,cola40/40,margen−4,15%. Optimización scratch y batching relay vigentes sólo para67ticks; no extrapolar. Q restablecido en perfil seguro, informe `adc8_2424_recovery_20261123.json`. Siguiente: candidato privado66 con ambas optimizaciones, comparar y validar antes de incorporar.

- INCORPORADO23/11: scratch tras SPI READY, sólo ADC8 CH1/67ticks. Firmware b3f90ec3244207f9dc942835fa008b2b2a8d082f345d608fd51181cf1518d9ac; relay9a05 sin cambios. Conserva un nodo, protocolo y contador originales. Confirmación RADIO13,26s/531200muestras,margen6,49%,cola22/40; WAV/Synth/Stop pasaron. 77tests/23módulos resueltos (expectativa antigua de clon corregida y repetida). Control normal instalado6,081s/243200muestras,margen6,724%,cola3/40,sin errores,apagado confirmado. Instalación+perfilseguro10s+recibo completos; respaldo `respaldos/parejas/v21_pre_scratch_ready_20261123`. No afirmar estabilidad prolongada ni FPS. Ver `scratch_ready_install_20261123.json` y docs/V21_MARGEN_ACTUAL.md.

- Avance23/11: `--scratch-only` privado pasó RADIO40k6,094s:244480muestras,margen6,344%,cola15/40. Control f209 posterior6,003s:margen0,647%,cola8/40. Mejora media+5,70puntos con contador original, sin prueba de holgura/extremos. Resultado previo a incorporación: b3f90ec3 confirmado después con WAV/Synth y promovido; ver estado superior. Fuentes/runner en experiments/v21/node_prefetch; binario+metadata pequeños en /private/tmp/v21_scratch_only_20261123.

- Limpieza23/11: eliminados27,1MB locales (logs/JSONL/pstats/binarios/tar de diagnósticos y cachés regenerables) y192,3MB del Q (292cachés/trabajos sin montaje activo). Se conservan reportesJSON, fuentes/tests, referencias musicales, imágenes, respaldos pareados y appsAppLab. Cache de relaysQ quedó792KiB; identidad/fuentesV21 verificadas antes/después. Continúa pendiente aislar scratchpostREADY o notificar productor+EOT; no se instaló el prototipo de dos nodos.

- Prefetch22/11: candidato privado de dos nodos en `experiments/v21/node_prefetch/`, pruebas PASS con ASan/UBSan. Primer ensayo40k eliminó RF+Idle durante Play pero falló: cola39/40, cierre tras~2s de audio; preparación RF+RF76→163µs. Restauración de pareja f209 confirmada, perfil seguro10s/401.408muestras sin pérdidas/fatal. No incorporado. Variante `--deferred-scratch` pasó6,09s/243840muestras40k,cola8/40,apagado confirmado; preparaciónRF+RF48µs. Persiste~59RF+Idle/s. Ambos ensayos restaurados y perfilseguro10s sin pérdidas. Siguiente: aislar devoluciónscratchpostREADY sinprefetch o despertar conjunto productor/EOT. Estado/evidencia en `docs/V21_MARGEN_ACTUAL.md`. Contador108 privado es cadencia EOT, no margen comparable.

- Incorporados: cola40 en perfiles SPI40 (4 en los demás), TCP por lote y accept acotado para ADC8/67ticks, O(1) para identificar bloque DAC, ahorros host y pacing burst2. RADIO usa PCM12 sin pérdida640×22; firmware híbrido conserva480/marcador0 para WAV/Synth. Monitor selecciona formato por sesión según capacidad anunciada. No necesita fábricas/flags privados.
- Pareja actual: firmware `2e088536da5349e1b72bce5462496857dd684b97b634e6f516ed08b8078e000f`, relay `0a569058899317162c3bc4167b70c15c7ce0ea63b7e565ad5712c48871bdc14d`. Respaldo anterior en `respaldos/parejas/v21_pre_conjunto_pcm12_20261121` (712KiB). Instalación transaccional `tools/install_integrated_v21.py`, reporte `integrated_install.json`.
- Recarga/Restablecer de la pareja integrada pasó (`integrated_recovery.json`). El relay se había detenido tras ADC10 de alta tasa registrado antes de los controles nuevos; no confundirlo con RADIO12k. No hay ensayo activo.
- RADIO real710kHz con ADC8/2,388MS/s: banda12kHz y audio20kHz pasó6,107s,122.240muestras,pico4/40,margen de audio1,57%. Audio40kHz pasó17,193s,688.000muestras,pico13/40,margen0,19% en el primer control de compatibilidad. Control completo corregido posterior: RADIO40k/WAV/Synth1voz pasó todas las aserciones y apagado. Sigue faltando holgura/estabilidad prolongada y FPS visibles (ventanas no expuestas).
- Comprobadores corregidos: no dar segundo clic que cancele autoarranque Synth y no terminar faseRADIO antes del Play. El self-test aísla módulos Qt en procesos independientes para evitar interferencia entre fixtures. Consulta detalles/cifras en `docs/V21_MARGEN_ACTUAL.md`.
- BANDA12kHz es ancho RF total (±6kHz), no sample rate. Su audio filtrado llega~5,28kHz: salida20kHz alcanza sin bajar la adquisición RF. El selector automático40kHz desde banda10kHz sigue conservador; selección manual20kHz disponible. Próximo trabajo: mejorar margen durante audio40k, validar bandas amplias y luego otras resoluciones/tasas. No usar Astra.
- Mejora host22/11: RADIO agrupa sólo remuestreo de audio en~4ms; conserva filtro/rejilla/muestras procesadas y validaciónRF por paquete. Microbench remuestreo−83–85%, procesadorDSP completo−14,14% local. RADIO real40k pasó6,076s,243.840muestras,pico9/40,margen+0,192%;74tests/21módulos pasaron. Sigue faltando margen sostenido y FPS visibles. Ver `docs/V21_MARGEN_ACTUAL.md`.
- Respuestas WAV por palabras incorporadas22/11: bytes/CRC idénticos contra referencia congelada (20.000casos,4alineaciones,ASan/UBSan). LotesWAV+RF~145→99µs en ensayos independientes. Confirmación normal40k pasó12,072s/483.840muestras,pico4/40,margen de audio+1,262%; no estabilidad prolongada. Respaldo inmediato `respaldos/parejas/v21_pre_reply_encoder_20261122`, reporte `reply_words_install.json`. Próximo: estudiar tramas vacías al intercalarACK y terminar nodo sin anticipar liberación de propiedad.

---

# Estado vigente — preparación y FPS, 14/11

- GPU opt-in sigue `python monitor/v20/app.py --gpu-experimental`; CPU default.
- Optimización de preparación:43,13→22,19ms en pruebaaislada, datosCH1/RADIO
  idénticos y relojhistoriaintacto. SnapshotGPU transfiereventanascopiadas
  explícitamente ycongela; no congelarringviews ni entradasarbitrarias.
- Real GPU+RADIO/A040k a2,222MS/s,1sCompleto:8,25nuevosFPS y29,01mspreparación
  (antes3,43/72,76). gpu_prepare_confirm120_20261114 PASS127,28s,exposed/GPU
  sostenidos,apagado+workerconfirmados. Margen5,54%,q9/16:noholgura.
- La cadencia50%noaportógananciaclara(4,52vs4,62);sóloprivada--gpu-frame-budget.
  DefaultGPUconservacadenciaanterior,guardpendingGUI>=2ylímitesoriginales.
- Terra implementó helper/test display_snapshot; Luna doc factual; Solintegró
  yoperóQ. SinAstra. Doc:docs/V20_PREPARACION_FPS_20261114.md.
- Pendiente:entregaGUIsiguesaltandocuadros;noasumir60FPSrealesnillegadaa2,388.
  Firmware/relay siguenaceptadossinmodificaciones.

---

# Estado vigente — V20, 14/11

- Incremental incorporada solo V(t) GPU CH1 sin trigger/audio, detalle completo,
  ventana >=2 s y solapamiento >=75 %. Con RADIO/WAV/Synth usa ruta anterior:
  incremental con RADIO/A0 excedió presupuesto GUI a los 27 s; con protección
  completó 120 s, restauración 10 s sin pérdidas, margen 5,34 %, cola 9/16.
- Una transición con incremental perdió un nodo; comparación sin incremental y
  repetición con incremental pasaron. Causa no demostrada. Q V20 restaurado,
  identidad comprobada y sin recuperación pendiente.
- Scan y recorte usan el ancho seleccionado en RADIO (15 kHz verificado con Q);
  F señal >=100 kHz usa un decimal. Insignia EXPERIMENTAL retirada del selector
  y estado; la evidencia de margen permanece en la ayuda y documentación.
- Sondeo privado 10 bits/102 ticks: 1.568.627 S/s durante 20,015 s sin pérdidas,
  margen 13,17 %, cola 2/4. Al pasar a 12/132 no llegaron muestras; prueba
  aislada falló antes en control 14/40k. V20 restaurado, ninguna tasa promovida.
- Pendientes: investigar cierres del Q y atraso GUI, validar incremental/audio
  sin fallback, repetir 12/132 aislado con hipótesis nueva, ensayar tasas largas
  y carga completa. Modo envolvente V(t) pedido para después de esas tareas.

- Q recuperado/verificado y último ensayo terminado con apagado confirmado.
- V20 intenta GPU por defecto; `python monitor/v20/app.py --cpu` fuerza CPU.
  Arranque normal GPU confirmado visible y contexto válido sin Q; fallback CPU
  comprobado offscreen. FPS y rendimiento con adquisición siguen pendientes.
- Módulo autónomo monitor/v20/gpu_scene.py; inicia Rápido/Completo y vuelve a
  CPU si se cambia estilo/detalle o falta contexto.
- GPU+RADIO/A040k a2,222MS/s pasó corto y120s visibles, conGPU avanzando siempre;
  gpu_live_confirm120_20261114: errores[],shutdowntrue,workerliberado,stacks0bytes.
  Cadencia real3,43publicaciones/s en carga completa; no prometer40FPS reales.
- Margen5,34%,q7/16: no holgura.2,388siguependiente. Firmware/relay intactos.
- Once tests focalizadosPASS y arranquesCPU/GPU comprobados. Escena integrada:
  zoom/cursor/vistas/fallbackPASS. Manual: docs/V20_GPU_EXPERIMENTAL.md.
- Se eliminaron8progressJSONL duplicados (1.043.502bytes); filas verificadas
  contra gui.json y comprobanteSHA retenido. No borrar BIN/recibos pareados.
- Próximo: medir extracción de historia/entregaGUI y comparar cadena realCPU/GPU
  con idéntica carga; no atribuir los FPS simulados al uso con adquisición.

---

# Continuidad · Arduscopio Q V20 · 7/11/2026

Trabajar en monitor/v20 y arduino/v20. V17/V18/V19 intactas. No Astra; Sol único
coordinador y dueño del Q; Terra para código acotado. Python habitual:
`/Users/fmgarciadiaz/opt/anaconda3/envs/Python_3_13_DataScience/bin/python`.
README raíz es landing con imágenes/badges; estado técnico en docs.

## Pareja actual y tasa incorporada

Q1060031107, app scope-v20-20261031-225916-main-1,
relay serialmonitor-usb-stream-v20.
- FW6b5adf49fef44d7c51a66ec27a29b8230c3f279dbfcef242011c993e6525d92c.
- Relay8da69a848a36b3f318740818cfacbcbfbc8f194952e0f7d58880371621dc7c10.
- Registro monitor/v20/q_support/working_pair.json: cadena PCM→PING→rate-22
  con fuentes/binarios/informes exactos. No modificar sólo SHA ni borrar pruebas.
- Selector:2,22 MHz·CH1·EXPERIMENTAL, únicamente8bits,72ticks/3488muestras/cola16.
  Mantiene tasas previas y arranque40k. Fs configurada160MHz/72=2.222.222,222 S/s.

## Evidencia y límites

`diagnosticos/resultados_v20/rate22_long_20261107/report.json`:
RF+RADIO/A0 40k PASS,127,242s,282.758.208 muestras PLAYING, margen5,302%,
cola8/16,slack19.683ticks,27/27 observaciones expuestas. No cumple10%/cola<8.
No calificar estable/ENOB ni extrapolar a Scan US, WAV50k o Synth a esta tasa.

Instalación rate22_installed_20261107: commit remoto confirmado,10s/401.408 muestras
sin pérdidas. Hubo carrera PID al terminar; marcador se conservó y se reconcilió
con estado final/fuentes/binarios y otros10s correctos. Se corrigió wait(): relee
recibo terminal al morir PID; sin recibo sigue incierto. Dos regresiones PASS.
No pending. Temporal Q retirado. Pareja nueva queda activa.

Conexión normal `normal_rate.json`:22.223.792 muestras en10,007s a2,222MS/s,
restauración del perfil previo verificada.107 pruebas focalizadas PASS. Selector
Qt/tasa exacta/audio habilitado sólo con geometría experimental exacta PASS.
[Documentación principal](docs/V20_222MSPS_20261107.md).

## Cambios incorporados

- Copia alineada de992bytes CPU→scratch SPI. Liberación después de copiar;
  fallback para punteros no alineados;4.096 casos ASan/UBSan exactos.
- Empaquetado de4muestras ADC8 por palabra. Fallback para tipos/alineaciones;
 262.784 casos ASan/UBSan, rango uint16 completo. Otros bits sin cambio.
- Se conservan PING por grupos y copia/validación PCM previos.
- RADIO/A0 a40k usa consultas80ms para tuplas experimentales8/80 y8/72 exactas.
- Bandas RADIO17/20 corregidas: sugerencias borraban opciones después de5.
  RADIO_BANDWIDTHS compartido; UI y demodulación simulada1kHz PASS.
- Dial: débiles primero/fuertes al frente según dBFS; sintonizada naranja final.

## Respaldos y herramientas

`paired_backup` del informe de instalación contiene FW/relay/registro/fuentes/
caché completo y catálogo anterior reconstruido sin72ticks. Conservar respaldos
padres: el recibo encadena sus working_pair.json y activaciones inmutables.
No borrar biblioteca AppLab ni usar docker prune. Diagnósticos~39MB, sin tramas RF
crudas; JSONL duplicado retirado tras cotejar en gui.json. Informes referenciados
por recibos y BIN de builds se preservan.

Builds privados: tools/build_wav_current_v20.py, tools/build_rate22_relay_v20.py.
Trial de pareja: tools/trial_rate22_v20.py; restauración durable antes de promover.
Instalador: tools/install_wav_copy_v20.py (también parejas FW+relay rate-22).
No compilar en Q mientras se mide adquisición. Un dueño; no matar uploader.
No usar probes antiguos que restauran V19. Los builds anteriores ya no validan
contra el recibo activo; no reaplicarlos. Tests reconstruyen entradas históricas
en memoria, nunca revierten el árbol de producto.

## Próximo trabajo

Mejorar margen sostenido y validar otras cargas a2,222MS/s antes de ampliar
su calificación: WAV20/40/50, Synth y Scan US. No repetir controles sin hipótesis.
Perfilado privado completo perturbó audio(dropped1); versión1/16 pasó y señaló
copia~45µs. Frame-copy a2M dio14,79% en corrida corta; PING solo4,50% larga.
Copia sola a2,222 pasóRF y desbordó conA0; añadir packing permitió127sPASS.
No aumentar cola para disimular deriva sostenida. No publicar tasas vecinas
sólo porque exista margen teórico.

## Tanda superior privada terminada

Ver docs/V20_HIGHER_RATES_20261107.md. Pareja instalada y catálogo SIN CAMBIOS.
-8/67=2,388MS/s RF20s PASS, margen2,922%,q4/16; audio/largo pendientes.
-8/66=2,424MS/s FAIL fatalMCU1 CRCcorrecto,dropped0,q5/16; restaurado.
 previous_seq era anterior al LOTE: NO demuestra salto secuencia.
-10/112=1,428571 RF20s PASS21,80%,q2/4.
-12/136=1,176470 RF20s PASS16,63%,q2/4.
-14/152=1,052631 RF20s PASS18,98%,q2/4.
Builds higher_rates_build_20261107 y higher_rates_relay_20261107 source-bound
contra recibo activo; fuentes de producto no modificadas. Wrapper:
tools/trial_higher_rates_v20.py --bits B --ticks T --extra-case B:T opcional.
Perfiles privados DEBEN llevar optimized_transport=True para puente seguro
entre tasas altas. Antes falló12 al omitirlo; con puente pasó.
Dos esperas ready se perdieron (restauración OK). Traza nueva registra tiempo
monotónico y reloj; 5sQ=5,18sMacinclADB. MacActivity permite reposo; usar
/usr/bin/caffeinate -i PY tools/trial_higher_rates_v20.py ... durante campaña.
Hipótesis suspensión local, no afirmarla como causa demostrada. Launcher Popen
separado deADB y conteo múltiplescasos corregido.
Informes finales: higher_multibit_awake_20261107 y higher12_14_upper_20261107.
Ambos ok/restored true,pendingfalse; app/stage/network privados retirados.
Siguiente: ensayos largos y RADIO/A0; no promover aún.

## Objetivo margen ~15%: RF60s completado

Variant higher-rates15, builds margin15_build_20261107 y margin15_relay_20261107,
control exacto PASS. NO modifica higher-rates anterior ni producto/catálogo.
Candidatos seleccionados CH1 cola4,60s completos sin pérdidas/fatal:
-10/104=1,538461MS/s,15,842%,q2/4,92.307.696muestras.
-12/134=1,194029MS/s,15,248%,q2/4,71.642.304muestras.
-14/148=1,081081MS/s,15,891%,q2/4,64.864.896muestras.
10/12: casos completos de margin15_confirm60_20261107, informe GLOBAL FAIL
por corte durante14 («Q cerró flujo», relay PCdisconnected/tooslow); restaurado.
14confirmadoaislado: margin15_adc14_confirm60_20261107 ok/restoredtrue,pendingfalse.
Supervisorventana72,002s reloj/mono, stopsolicitado; nodeadline. No causa
demostrada para cortecombinado. Tiempos porcaso y motivo stop/deadline añadidos
al arnés (59testsPASS). Apps/stages/redes retiradostrasrestauración.
14/144=1,111111MS/s20sPASS pero12,49%margen; descartado paraobjetivo15.
Usar caffeinate-i + perfiloptimized_transport + puente seguro en campañas.
Siguiente: RADIO/A0 y verificaciones combinadas; no promover aún.
Ver docs/V20_MARGIN15_20261107.md. V20 instalada sigue igual.

## RADIO/A0 privado y 8 bits

8/67 RF120sPASS en adc8_2388_long_20261107:286.568.848muestras,2,374%,q10/16,
slack2788ticks;restaurado/pendingfalse. Radio8/67 en curso adc8_2388_radio_20261107.
Arnés GUI ahora soporta higher-rates y higher-rates15 targetbits/ratevinculados
porSHA;guardas exactas y perfiles sólo porproceso. trial_higher_rates --radio
--hold-seconds20/120 haceRF20seguidoGUI/A040k. Capacidadmargen16para8 y4otros.
No compilar/operarQ hasta verresultado/restauración. SiguientesRADIO:10/104,
12/134,14/148 (higher-rates15). No promover aún.

## Retomado 12/11: eficiencia gráfica/radio y productor

Ver docs/V20_RADIO_RENDER_EFICIENCIA_20261112.md. Host cambios:
temporal_raster reduce antes sharedmem/map (sin Envelope); native_unpack sólo
8numérico/12másrápidos; collectTickGate1ms (outertick/ACK/límites intactos).
25 tests gráficos/numéricos y68 pruebas arnés/candidatos PASS. Prototipo upfirdn
MOVIDOa experiments, NO integrado. No Astra.
8/67RF120PASS; RADIO40kFAILq16,dropped1. SPI42solicitado tampocoresolvió,
restaurado. No probar48comoatajo; SCKrealno medido, límitesSTcondicionales.
ADC10RADIOFAILsinflujo cerrado (posiblebufferhost/ACK); noaceptarporRFsolo.
Qel12/11 relayestabadetenido: recovery resume_recovery_20261112 OK.
Buildnuevo adc8_poll250_build_20261112_r2 ENCURSO, variant higher-rates-poll250.
No operación Q hasta fincompilador. Staging250us sólo8/66,67; guardassin cambios.
Siguiente builderrelay misma variante (sinSPI42), RF20+RADIO40k20/120.
GUIbinding ahora incluye SHA de archivoshost para evitar mezclas en campaña.

## ADC8 paquete conjunto en curso 12/11

poll250 RF20PASS2,024%,q6,slack115824; A0FAILpreparación dropped1,q16,fatal0.
Restaurado/limpio (adc8_poll250_radio_20261112). No suficiente caudal.
Nuevoexperimento higher-rates-pack8: helper valida todosADC/timestamps yguarda
bytesenprimeramitadcola16bit existente; salidacopia bytes sinremezclar. Sólo8/66,67.
Fuenteprivate experiments/v20/packed8_queue/stage.py, helperASAN/UBSANPASS.
No cambiosfirmwareproductivo niotrasversiones; buildercontrolSHAexactoPASS.
Build adc8_packed_queue_build_20261112 ENCURSO (sesión23729), no mataruploader/compiler.
Siguiente builderrelayvariant higher-rates-pack8, RF20+RadioA0/40k20s.
HasheshostvinculadosenGUI; no modificarhostduranteensayo. OtrosbitsRadioaúnpendientes.

## Relay eficiente ADC8 en curso 12/11

packedqueueRF20PASS1,601%,q3,slack108689;RadioFAILpriming;restaurado.
Relaytimingraw27396lotes:READY130,644us,IO483,961us,verify7,026us,total730,865us.
ClockhelperDockercoincidiódrop1trasRFantesGUI;HOOKRETIRADO;norepetirDocker durante
adquisición. Clocksource120MHz NOpruebaSCK. Diagnóstico restaurado/limpio.
Nuevo relay higher-rates-pack8-efficient (FW9f612332... mismo packedqueue),
PINGgrupos4 idéntico, TCP1984 directo sólo8/67, backlog64 intacto/parcialesprobados.
Build adc8_efficient_relay_20261112 PASSsha152c1492ffc1ab71288410613d9bf76271a9d4bbc3366b6dc1e926b522ff7a83.
Ensayo adc8_efficient_radio_20261112 terminó con fallo RF; restauración confirmada.
Ver docs/V20_RADIO_RENDER_EFICIENCIA_20261112.md. OtrosbitsA0pendientes.

Ensayo adc8_batch_poll40_radio_20261112 activo, sesión62939.
Mismo firmware higher-rates+relay TCP batch; única diferencia: consulta40ms.

## Control de audio y cadencia, 12/11
- Sólo Sol operó el Q; Luna hizo inventario de informes, sin hardware.
- TCP por lote aislado a2,388MS/s falló RADIO; restauración verificada.
- Pareja instalada a2,222MS/s:80ms de consulta produjo UNDERRUN;40ms pasó20s
  y120s, RADIO/A0+WAV+Synth y apagado confirmado. Política incorporada sólo
  para8bits/2222222/RADIO40k/fuenteRADIO, sin cambios de firmware o relay.
- Margen4,685%,cola11/16: pasa reproducción pero no holgura.2,388 sigue pendiente.
- Evidencia: rate22_installed_poll40_long_20261112; detalle en
  docs/V20_RADIO_RENDER_EFICIENCIA_20261112.md. No afirmar FPS visible sostenido.

## Cierre consulta40ms en2,388MS/s,12/11
- Sesión62939 terminó:RF20PASS, GUIcayó-11;restored=true,pending=false.
- Repetición confaulthandler:adc8_batch_poll40_trace_20261112 terminó fallando
  duranteRADIO/A0:PLAYING240672RFsamples,margen-3,771%,cola16/16.
  restored=true,pending=false. No hubo nueva caída nativa inicial.
- La política40ms aceptada sigue sólo en2,222MS/s;2,388no promovida.
- Siguiente hipótesis: reducir coste de tráfico PCM/ACK del relay/MCU,
  o contrastar salida20k como diagnóstico privado explícito; no confundirlo
  con validación de40k. No repetir combinación ya fallida sin cambio concreto.

## Revisión Antigravity,12/11
- Revisado reporteparacodex.md; Terra hizo revisión SPI acotada sinQ.
- LoteSPI doble no es cambio directo:TSIZE1023palabras,READY/EOT y rearmado.
  AfinidadCPU2,timer16ms y frombuffer ya existen. OpenGL no acelera QImage.
- Incorporado menor uso de temporales en validación de reloj temporal_raster;
  microbenchmark parcial5,391→1,082ms/2Mmuestras. No afirmar FPS.
- Detalle:docs/V20_REVISION_ANTIGRAVITY_20261112.md; parejaQ sin cambios.

## Paso SPI/DMA,13/11
- Terra dejó spi_rearm/stage.py y tests antes de límite de cuota. Sol completó
  revisión: corrigió posición atributo optimize y agregó prueba C++ real de
  guardia.4testsPASS. Sin nuevosdelegados.
- Compilación higher-rates-rearm PASS:diagnosticos/resultados_v20/spi_rearm_build_20261113/report.json.
  Control idéntico al instalado; candidato4cf24da87e530c83f824d5113041364ae8987387b2ecf19bfa7f905c4234954d.
  Pareja instalada intacta, stagingremoto borrado. No ensayo físico aún.
- Siguiente: integrar binding variantehigher-rates-rearm conrelayhigher-rates
  sinotroscambios (reporteligadoalnuevoFW);RF20s→RADIO40k20s,restauraciónV20.
- Detalle:docs/V20_SPI_REARME_20261113.md. GPU después, noactivarglobalmente.

## Cierre rearmeDMA,13/11
- spi_rearm_radio_20261113 terminóFAIL conrestored=true,pending=false.
- RF20,027sPASS47.762.928samples,dropped0/fatal0,margen2,982%,q13/16,slack6187.
- RADIO/A0 cerróflujo durantepreparación,sinPLAYING. No promover.
- Relay0eb585a1 idénticohigher-rates: prueba aisló cambioFWrearmeDMA.
- Política pública y parejaQ intactas. Próximo paso: prototipoGPU fuera de
  placa con datos simulados y comparación visual/CPU/FPS; no activarOpenGLglobal.

## GPU aislada,13/11
- Nuevo experiments/v20/gpu_trace/probe.py, sinQ/productchanges/deps nuevas.
- CPU:62,59paintFPS/9,89ms;GPUconSwap0:62,48paintFPS/0,95ms;conSwap1:7,83FPS.
  ContextOpenGL2real,exposición100%(swap0),glFinishincluido. Datospreparadosfijos:
  no son FPS de app completa;preparación2Msamples29–38ms siguependiente.
- CalidadNOequivalente:GPUdensa más sólida,~64%pixelsidénticosincluyendofondo.
  Pen1/.5/0noresuelve. Nointegrarbackendhastaresolvercobertura y casoszoom/gaps.
- Ver docs/V20_GPU_PRUEBA_20261113.md;probes+PNGpequeñosgpu_probe_*.
- Próximo:corregirpixelcoverageGPUycompararcongeometríacambiante. Qintacto.

## GPU: alineación y cuadros nuevos,13/11
- Prototipogpu_trace/probe.py ampliado:dynamic,period,signalgap,alignpixels.
- Alineación centrodepíxelfísico resuelveapariencia enDPR2/line1/Escalón:
  PNG100%idénticosCPU/GPUpara densa2M,dynamic yNaNgap;áreahuecointacta.
- Dynamic2M/80cuadrosútiles:CPU41,32FPS/cuadro21,69ms;GPU60,21FPS/12,13ms.
  Exposed100%,GL2real,swap0. Reducción/preparaciónincluidas,nogeneracióndedatos.
- NOappintegrada,NOQusado. Faltaescenareal congrid/cursor/overlays yotrosstyles.
- Evidencia:gpu_aligned_comparison_20261113.json ygpu_dynamic_*;detalleGPUdoc.

## GPU en escena real privada,13/11
- experiments/v20/gpu_scene/backend.py+probe.py:SerialMonitorWindowreal con
  viewportGL sóloenlauncher,SceneRasterexperimental yfallbackrendererCPU.
- Noapp.py/deps/Qcambiados. Renderdefault intacto.
- Corrigidosviewportregistradotarde(DisplayFpsKeyError) ycapturaGLvacía:
  viewportseinstalaantesdelregistro,PNGvía glReadPixelssinrepintarGL.
- Casoslong nominal10s:CPU13,88FPS(10,52s);GPU34,37FPS(9,66s),exposed100%.
  Amboscursoresválidosyrawframe2M;renderererrornull.4testsPASS.
- No equivalencia visualtotal:fonts/leyenda difieren,NO promovertodavía.
- Ver docs/V20_GPU_ESCENA_20261113.md. Próximo:calidadUI/zoom/cursor y
  recuperaciónviewportGLantesdevalidarconadquisición. NoQtocarenesteensayo.

## GPU: zoom, ratón y retornoCPU,13/11
- Leyenda corregida:benchmarkinicialomitía_update_curve_itemsigualenambasrutas.
- visual_r2CPU13,24FPS/GPU37,06FPS,exposed100%. Capturas99,07%igualnormal,
  98,89%zoom (escenaentera,noidénticapíxelporpíxel;restarasterización).
- QTestmovimientoyclicreal:Acursorfijo399902/2,35Vexactoenraw enambos;2Mraw.
- gpu_scene_recovery_20261113:GPU39,46FPS,retornoexplícitoQWidgetCPU PASS,
  contadorregistrado,cursorválido,trazaGPUoculta,fallback1,sinerrores.
- NO pérdidaGLreal/noQ. HelperrestoreCPUesone-shotprivado,noAPIparaciclar.
- Próximo:dual/styles/vistas→ensayoQparejaaceptada. AúnnodefaultGPU.

## Dual y primer GPU+Q,13/11
- Dualsimulado2Mporcanal:CPU10,21/GPU21,00FPS,exposed100%;cursoresCH1/CH2
  correctos. VistasFFT/heatmap/BodeocultanGPUyrestauranbancoalvolver.
  Intenso/SuavefallbackCPUconerrornull. Transiciones,nocalificacióntotalanálisis.
- install.py+probe_radio_poll --gpu-scene:opt-inprivadosinappdefaultchange.
- gpu_live_radio_20261113FAILatrasoGUIarranque; apagado confirmado.
  Corregidolanzador:detallepedidoantesdeconectar(antes50→100durantearranque).
- gpu_live_radio_r2_20261113:A0/RADIOholdPASS27,35s,shutdown+workerPASS,
  peroGLOBALFAILcursor_frame_full_resolution. Ventanaocultatras7s(4/14exposed).
  Sólo6GPUframes: NOFPSsostenidocalificado. Wireaudio5,51%margen,q9/16.
- Firmwarerelayintactos;sinlímitesampliados. Faltaexposiciónsosteniday
  resolver/medirarranque. No defaultGPU todavía. DocGPUescenaactualizado.

## Estado posterior a la interrupción,13/11
- gpu_live_visible y gpu_live_short_trace fallaron. El segundo dejó sesión
  cerrada pero GUI aguardando cierre; SIGTERM al manejador terminó con apagado
  confirmado. No fue una prueba de estabilidad GPU. Muestras nativas resumidas
  en native_sample_summary.json; los samples temporales grandes se retiraron.
- Ruido sintético40k reprodujo bloqueo en QPainter.drawPath/OpenGL.stroke.
  Se eliminó el umbral100k para la rutaGPU de segmentos: desdeprimeroscuadros.
  gpu_short_noise_after:62,49FPS. Sin cambios de backendnormal.
- gpu_live_segments_start:PASScorto; gpu_live_segments_long:audio120sPASS,
  ventana visible y cierreconfirmado, pero vuelveCPU duranteaudio. NO GPU
  sostenida validada por esos informes; scene_assertions ahora exigeprogreso
  GPU en todos los registros de audio, no sólo al principio.
- Se reprodujo redondeo del reloj absoluto como causa de fallback: tolerance
  opcional clock_roundoff, sóloGPU usa1e-6us(1ps); CPUdefaultsinvariación.
  Pasaron24tests fuera sandboxSHM y pruebaextra de aceptaciónGPU.
- gpu_live_clock_roundoff FAIL:Qsinmuestras>2s, apagadoSINconfirmar;
  GUI terminó porSIGTERM,workerliberado. No promoverGPU ni nuevas tasas.
- Recuperación explícita de parejaaceptada en curso:
  diagnosticos/resultados_v20/gpu_failure_recovery_20261113/report.json,
  sesión62356. Esperar final y verificar antes de otra operaciónQ.

## Recuperación confirmada tras interrupción,13/11
- gpu_failure_recovery_20261113/report.json: hardware_restored=true, errores=[],
  WAV IDLE, generadorOFF, perfilseguro14bits/40kdual. IdentidadFW6b5adf49...
  yrelay8da69a84... coincideparejaaceptada. Recuperación10,027s/401408muestras,
  dropped0/fatal0/continuous=true. Sesión62356finalizada.
- NO nueva corridaGPUhasta revisar fallo clock_roundoff. Backendnormalintacto.
