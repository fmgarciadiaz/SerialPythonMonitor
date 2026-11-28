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
