# Copia alineada de trama · candidato privado

El perfilado muestreado señaló~45µs por copia de992 bytes. Se copia la trama
CPU a scratch SPI mediante palabras alineadas en grupos de16 bytes; cualquier
puntero no alineado conserva memcpy. No altera productor, datos, protocolo,
CRC, reloj, colas ni orden de liberación. Origen y destino son disjuntos y la
trama de origen sigue inmutable hasta terminar la copia.

ASan/UBSan:4.096 casos byteexactos con alineaciones0–7 de origen/destino,
contenido aleatorio y canarios. La prueba de stage limita cambios a sketch.ino
y frame_copy.h y conserva productor/liberación. No se escribe el árbol de producto.

Build `diagnosticos/resultados_v20/frame_copy_build_20261106/report.json`:
control idéntico aPING+PCM; candidato
b708ff27cd953c64a4871620b8356fc73c104ff4816681a705293b048486dec1.
Trial `diagnosticos/resultados_v20/frame_copy_trial_20261106/report.json`:
RF y RADIO/A0 PASS,27,333 s,54.704.048 muestras PLAYING; margen14,791 %,
cola6/16,slack49.136 ticks. Reserva privada PASS (margen>=10 %,cola<8,slack>0),
pero sin promover ni extrapolar una corrida corta a estabilidad larga.
Preparación RF+RF observada73,15µs frente154,53µs del control largo PING;
check51,85µs. Son ensayos de distinta duración; no atribuir toda la variación
únicamente al coste del memcpy.

PING+PCM restaurada10,025 s/401.408 muestras/dropped0/fatal0. App/stage/red
propios retirados y progreso duplicado cotejado contra gui.json antes de borrar.
Próximo: candidato pareado72 ticks (2,222 MS/s) combinado con esta copia.

Incorporado con [la pareja de2,222MS/s](../../../docs/V20_222MSPS_20261107.md).
Las notas de candidato describen su etapa previa.
