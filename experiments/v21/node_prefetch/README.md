# Anticipación de dos nodos RF — prototipo privado

Objetivo: aprovechar la media transferencia que queda vacía al intercalar una
respuesta de audio y el último paquete RF de un nodo. La observación previa fue
725 finales RF seguidos de Idle durante 753 CHUNK y 17 QUERY de audio.

`node_leases.h` modela propiedad y cadencia. `stage.py` lo conecta exclusivamente
al candidato privado, sin modificar las fuentes de producción. La prueba explora
reservas, completados y barreras hasta profundidad20,
incluyendo FIFO, errores físicos, identificadores incorrectos, vueltas de índice
y contador de ciclos. Pasó con ASan/UBSan; no prueba concurrencia real ni margen.

## Contrato del candidato

1. Separar el cursor de reserva de adquisición del cursor de liberación. Reservar
   como máximo dos nodos; devolver empty_slots sólo tras EOT validado en FIFO.
2. Decidir una reserva adicional bajo output_lock y comprobar settings.pending y
   output_switch.pending. No esperar full_slots mientras haya nodos retenidos:
   consumir completados o drenar primero. Nunca esperar un crédito antes de
   publicar el último paquete que lo producirá.
3. Publicar desde el dueño SPI registros {node_index, eot_cycles}, en orden de
   las dos mitades y sólo tras validación física. No medir el instante en que el
   worker consume el registro. Saturación o identidad incorrecta exige fail-stop.
4. Drenar nodos y paquetes antes de APPLIED, storage.bind o reset de semáforos.
   Una petición posterior a la autorización drena el nodo ya comprometido.
5. Limitar el primer candidato a ADC8 CH1/67ticks. Otras rutas quedan iguales.
   La cadencia EOT no equivale al tiempo anterior take→release: el reporte privado
   debe excluir aceptación de margen hasta establecer una comparación válida.
6. Compilar/cargar por ensayo privado con identidad exacta y restauración
   automática. Comparar Idle, integridad RF, audio, cola y apagado con la pareja
   actual. No incorporar antes de esa evidencia física.

`build.py --output /private/tmp/...` compila sin cargar y verifica que la pareja
instalada siga intacta. `run.py --build /private/tmp/... --output reporte.json`
carga sólo ese binario y sus fuentes exactas mediante un trabajo con plazo y
restauración automática. El reporte deshabilita aceptación de margen porque el
campo108 cambia de significado. No usar este resultado para promover una tasa.

La primera compilación pasó:96100bytes de RAM dinámica (36%). Evidencia física
y decisión de incorporación se documentan en `docs/V21_MARGEN_ACTUAL.md`.

La variante `--deferred-scratch` pasó6,09s de RADIO40k con cola8/40 y
apagado confirmado, pero mantiene~59 finalesRF+Idle/s. No incorporada.

Incorporado23/11: `scratch_only_candidate` (sin prefetch). Los transformadores
conservan anclajes de f209 y fallan si se reaplican sobre b3f ya integrado; las
pruebas usan su referencia fija. No restagear sobre producción sin adaptar y
validar primero el nuevo punto de partida.

## Variante dual

`build.py --dual-rates --output /private/tmp/v21-dual` prepara el sketch y
relay temporales. En los perfiles duales seleccionados de 8 a 14 bits, el
firmware usa una cola de 16 slots con almacenamiento dual y el relay aplica
SPI a 38 MHz y espera rápida de READY. Se conserva la validación de ambos
canales y el empaquetado dual. El sondeo de 16 bits conserva 4 slots y su
política anterior para aislar el límite de adquisición.

`run.py --build /private/tmp/v21-dual --bits 8 --rate 800000 --output /private/tmp/v21-dual-8.json`
ejecuta V(t) con CH1 y CH2, registra los contadores del flujo y verifica
la restauración. Las tasas candidatas sólo se habilitan dentro del proceso
de prueba. [Escalera y criterios](../../../docs/V21_MARGEN_ACTUAL.md#siguiente-campaña-dual-por-resolución).

Usá `--dual-screen` en lugar de `--bits` y `--rate` para probar 10, 12,
14 y 16 bits en secuencia con una sola carga y restauración. El runner
detiene la campaña si falla el flujo o queda un receptor activo.

`--dual-upper` prueba los escalones superiores de 10, 12 y 14 bits. Para
diagnosticar un cierre de 16 bits, compilá con `--dual-rates --dual-fault`
y ejecutá el caso de 76.555 S/s por canal. El informe conserva el código
de la etapa en los 8 bits bajos de `acquisition_fault.reason`. Los bits
`0x100`, `0x200`, `0x400` y `0x800` identifican fallos del DMA de marcas de
tiempo, DMA de muestras, desbordamiento del ADC y sobrecaptura del
temporizador, respectivamente. `0x3003` incorpora el primer intervalo irregular
en `timestamp_gap` y los bytes fuente que quedaban en cada DMA al seleccionar
el nodo. El índice 0 corresponde a la frontera entre nodos. Para comparar
el avance en pares, dividí los bytes del ADC por 8 y los de marcas por 4.

`--dual-adc16` compara 2099 y 2090 ticks con el mismo firmware de diagnóstico
y una sola restauración. La trama fatal incluye hasta 64 sondeos de los
punteros destino en `dma_polls`, espaciados al menos 2 ms. Las dos
posiciones destino usan 4 bytes por par y vuelven a cero al dar la vuelta
en sus respectivos anillos.

`--dual-adc16-ladder` recorre de 2098 a 2090 ticks y se detiene en el primer
fallo de flujo. Estos perfiles privados conservan el reloj ADC, los tiempos
de muestreo y el sobremuestreo ×16.

`--dual-a0` prueba los escalones superiores de 8, 10, 12 y 14 bits con
V(t) en CH1 y CH2 y RADIO enviando audio a A0. Para el sondeo a 40 kHz,
usá `--frequency-khz 180 --audio-rate 40000 --hold-seconds 12`.
El ensayo comprueba la reproducción confirmada por el Q y su detención.
