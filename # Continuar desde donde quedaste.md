# Continuidad vigente · V21

V20 continúa como pareja estable del Q. Se clonaron `monitor/v21/` y `arduino/v21/` para desarrollo; V17–V19 están en `monitor/historico/` y `arduino/historico/`, sin copias fuera del histórico. La GUI V21 abrió en prueba offscreen y `python -m monitor.v21 --self-test` pasó 53 pruebas locales (modo offscreen); firmware y relay V21 coinciden byte a byte con V20 en sketch y fuentes del relay. V21 aún no está compilada, instalada ni validada físicamente; sus operaciones sobre el Q están bloqueadas y no hay recibo V21. Pendiente: implementar y ensayar bootstrap independiente con preservación verificable de V20, preparar su propio recibo y ejecutar pruebas físicas antes de habilitar conexión. El último candidato 2,424 MHz completó RF pero falló preparando RADIO; ver `docs/V20_ADC8_2500_20261114.md`.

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
