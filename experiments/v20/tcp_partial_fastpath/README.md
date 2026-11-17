# Relay TCP: parciales y camino directo · candidato privado

No está instalado ni incorporado al recibo de trabajo. Usa la cola de 64 tramas y el mismo presupuesto de hasta dos llamadas send, incluyendo predrenado cuando está llena.

En vacío intenta enviar la trama sin copiarla. Si TCP acepta sólo parte, conserva el contenido y offset antes de devolver; EAGAIN/EINTR conservan la trama y terminan el turno. El llamador puede reutilizar su buffer. Si no hay capacidad después del drenado acotado, devuelve ENOBUFS; no descarta muestras en silencio. Fatal o send=0 se propagan. El C candidato usa la función para todos los perfiles; la producción actual sólo la usa cuando cpu está activo o hay backlog.

Validación 5/11: casos C11/Wall/Wextra/Werror con AddressSanitizer y UndefinedBehaviorSanitizer, parcial576, mutación del buffer de origen, límites, EAGAIN/EINTR, EPIPE/cero y FIFO. Contrapresión100.000 operaciones PASS. TCP local:3.651.552 bytes verificados; ARM64 en contenedor sin red externa/SPI/GPIO:4.351.904 bytes verificados. El compilador usa el UID propietario del stage y cap-drop ALL. El primer build falló por permisos del UID0 sin capacidades; se corrigió el UID, sin ampliar privilegios.

Microbenchmark con sink simulado: mediana18,19→1,51 ns por trama. No incluye send real, SPI, GPIO ni ADC; el ahorro es diminuto frente al presupuesto de adquisición y NO demuestra mejorar margen a2MHz.

Construcción aislada:

```sh
python tools/build_tcp_partial_v20.py --serial 1060031107 --output diagnosticos/resultados_v20/nuevo_build_tcp
```

El builder sólo crea un stage privado y compila; no sustituye contenedores ni fuentes activas. `report.json` conserva identidad antes/después, fuente candidata, hashes y comando. [Resultados](../../../diagnosticos/resultados_v20/tcp_partial_fastpath_20261105_r2/).

## Puerta pendiente: adquisición física

No usar los probes antiguos que restauran V19. Un ensayo nuevo debe preservar V20, snapshot de salida/ADC, CPU y binarios y usar binding privado exacto; el recibo habitual debe rechazar el relay candidato. ReceiverLifecycle no detiene ADC: parar el relay puede llenar cola16 y dejar dropped pegado. Activación y restauración necesitan recarga controlada del mismo firmware V20, con job remoto durable y reconciliación de cargas inciertas. No basta docker stop/start mientras ADC sigue corriendo.

Después: transporte40k con contrapresión, ADCsolo2M y recién entonces RADIO/A0 comparable. Exigir cero pérdidas/fatales, FIFO/CRC, restauración10s e identidad exacta. La corrección de TCP y la mejora de margen son criterios separados; ninguna promoción automática.

## Herramienta de ensayo acotado

`tools/trial_tcp_partial_v20.py` verifica el manifiesto privado antes de tocar Q,
captura el estado inicial y lanza un supervisor remoto con exclusión. Clona la
política del contenedor original cambiando sólo el binario. El recibo normal debe
rechazarlo. El plazo de 120 s empieza cuando el candidato está listo; nunca mata
una compilación/carga. Ante error vuelve a cargar la misma app V20, recupera el
relay original y verifica el snapshot durante 10 s. El gobernador CPU se restaura
mediante el montaje existente del contenedor original, con lectura posterior.
Una restauración incierta conserva el marcador y bloquea nuevas conexiones.

El primer ensayo físico del 5/11 abortó por un error de la herramienta al leer
metadatos de cola de un perfil no nativo. La pareja original y 10 s de adquisición
se recuperaron sin dropped/fatal; la devolución del gobernador tuvo un error de
permisos y no se considera validada. Ambos problemas de la herramienta tienen
regresiones offline; ese ensayo no acredita el candidato ni su margen.

Repetición corregida: `diagnosticos/resultados_v20/tcp_partial_trial_20261105_r2/`.
ADC14/40 kS/s durante 10 s y ADC8/2 MS/s durante 20 s pasaron integridad,
cantidad y duración, sin dropped/fatal. A 2 MS/s se validaron 40.000.384 muestras,
margen medio 7,60 % y cola pico 2/16: no cumple el criterio de margen del 10 %.
Es compatible con el control RF previo cercano al 7,5 %; no demuestra una mejora
de rendimiento ni valida RADIO/A0, dibujo visible o estabilidad prolongada.
El recibo normal rechazó el candidato; la pareja original, su snapshot durante
10 s y el gobernador CPU quedaron verificados, sin recuperación pendiente.
El relay candidato no se incorporó a producción. Pruebas offline focalizadas:
31 PASS entre recuperación y herramienta privada.

## RADIO/A0 con interfaz nativa

Ensayo `diagnosticos/resultados_v20/tcp_partial_radio_20261105/`: ADC8/2 MS/s,
RADIO a 710 kHz y A0/40 kS/s, sin Scan ni resintonización. Reprodujo durante
27,328 s; los controles de avance, parada, apagado y liberación del receptor
pasaron, sin errores GUI ni underrun registrado. WireMetrics validó 54.683.120
muestras durante PLAYING, sin rechazos por CRC/secuencia/dropped/fatal; no quedó
un fragmento pendiente. Las ocho observaciones durante reproducción estuvieron
expuestas. Esto verifica actividad y dibujo, no calidad eléctrica ni auditiva.

Margen medio 0,547 %, cola pico 11/16 y slack mínimo 49.280 ticks. No cumple la
reserva privada. El control original reciente dio 0,488 % y 10/16; estas corridas
no son un A/B que demuestre mejora. El candidato conserva su interés como manejo
de envíos parciales, pero no resuelve la holgura RADIO/A0 a 2 MHz y sigue sin
promover. La pareja original, el snapshot durante 10 s y el gobernador CPU se
verificaron restaurados, sin marcador pendiente. Pasaron 34 tests focalizados
con Python_3_13_DataScience. El siguiente estudio de margen debe aislar el coste
del servicio de A0/ACK frente al transporte RF; repetir este candidato sin una
hipótesis nueva no aportaría evidencia suficiente.
