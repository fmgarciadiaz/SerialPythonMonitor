# Validación y copia PCM · experimento incorporado

**Incorporado en V20 por autorización del usuario el 6/11.**
[Instalación, alcance y pareja activa](../../../docs/V20_PCM_COPY_20261106.md).
Las decisiones de no promover que aparecen abajo describen las etapas previas
a esa autorización; no el estado actual del Q.

Surgió del desglose CHUNK: validación 27,38 µs y copia 18,44 µs,
medias acumuladas con priming e interrupciones incluidas. No son porcentajes
de CPU ni deben sumarse a mediciones anidadas.

`stage.py` prepara una copia privada del firmware original: valida dos códigos
de 12 bits por palabra cuando el origen está alineado y copia mediante
`memcpy`. Para otros casos mantiene la decodificación explícita. Valida el
chunk completo antes de copiar; no cambia locks, propiedad DMA, caché,
descriptores, orden de publicación, protocolo ni relay.

Validación local: ASan/UBSan, 1.975.944 comparaciones contra el bucle original,
alineaciones 0–7, los 65.536 valores en ambas posiciones y longitudes 0–480.
Copia exacta y canarios de destino intactos. Dos pruebas de preparación
comprueban el alcance de los cambios y rechazan fuentes con anclas distintas.

Compilar con `tools/build_wav_current_v20.py --variant chunk-copy`; exige que
el control reproduzca el BIN instalado antes de compilar el candidato.
Después usar `tools/trial_wav_current_v20.py --radio-after-rf` con ese informe:
RF de control y 2 MHz, RADIO/A0 y restauración exacta en una transacción.
Las métricas ordinarias de margen siguen habilitadas para este candidato.

Compilación completada: control BIN idéntico al instalado. Candidato SHA256
`9aac41f552dea1bd754f927acc83ddae075b8071a3169cc337a616cb65e191bc`;
flash 126.652 bytes, RAM 94.736 bytes. Build:
`diagnosticos/resultados_v20/wav_chunk_copy_build_20261106/report.json`.

Ensayo físico completado:
`diagnosticos/resultados_v20/wav_chunk_copy_trial_20261106/report.json`.
RF ADC14/40k durante 10 s y ADC8/2M durante 20 s pasaron integridad.
RADIO/A0 a 40k pasó 27,324 s; 7/7 observaciones periódicas con ventana expuesta.
Margen medio PLAYING 1,505 %, pico de cola 9/16, slack mínimo 53.029 ticks.
El control original largo anterior dio 1,289 % y 10/16; las duraciones son
distintas, por lo que esta diferencia todavía no demuestra mejora sostenida.
Sigue sin pasar el criterio de holgura. No promovido: necesita confirmación larga.

Pareja original restaurada: 10,025 s, 401.408 muestras, dropped/fatal cero,
snapshot e identidad verificados. App temporal, stage y red propios retirados.
JSONL de progreso eliminado sólo tras verificar todas sus filas en `gui.json`.
Las pruebas locales no demuestran estabilidad física ni FPS visibles.

## Confirmación larga del 6/11

`diagnosticos/resultados_v20/wav_chunk_copy_long_20261106/report.json`:
RF e integridad de RADIO/A0 PASS; 127,345 s y 254.601.328 muestras PLAYING.
Margen medio 1,363 %, pico9/16, slack mínimo49.609 ticks. 26/27 observaciones
periódicas con ventana expuesta: no presentar como ensayo completamente visible.
Frente al control original largo1,289 %/10, la ganancia de margen es sólo0,074
puntos porcentuales; la corrida corta sobrestimó la diferencia. No se promueve
ni se habilitan tasas nuevas; no alcanza holgura.

Restauración exacta10,025 s,401.408 muestras, dropped/fatal0; pendingfalse.
App, stage y red propios retirados; 409.677 bytes de progreso duplicado eliminados
tras comprobar cada fila en `gui.json`. El arnés admite ahora hold20/120 s,
verifica la duración solicitada y acota el ensayo largo a300 s desde READY.
