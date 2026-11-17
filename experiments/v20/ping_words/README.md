# PING: comprobación por grupos de cuatro palabras

**Incorporado en V20 el6/11/2026.** [Pareja activa y verificación](../../../docs/V20_PING_20261106.md).
El texto de no incorporación al final corresponde a la etapa previa.

Experimento aislado sobre la pareja V20 con copia PCM incorporada. Cada
transferencia física lleva al menos un PING interno y el MCU comprueba su
cabecera, CRC y patrón completo. La ruta original recorre243 palabras.
El candidato agrupa60 grupos de cuatro comparaciones y deja tres finales;
para direcciones no alineadas conserva el recorrido original.

No cambia formato, CRC, secuencia, permisos, colas, prioridades ni reloj.
`stage.py` modifica sólo el bucle del patrón en `benchmark_protocol.h` y agrega
`ping_words.h`. No escribe fuentes de producto.

La primera hipótesis, declarar únicamente alineación, fue descartada: las
opciones reales ya permiten lecturas de palabra. Forzar
`-mno-unaligned-access` mostraría un beneficio que no representa el Q.
La segunda hipótesis reduce iteraciones/saltos, pero aumenta código:
proxy ARM50→192 bytes. Eso no demuestra menor tiempo en MCU.

## Verificaciones locales

`python -m experiments.v20.ping_words.test_local`: genera copias temporales del
protocolo original y candidato, compila con ASan/UBSan y compara506.912 casos.
Incluye ocho alineaciones, cuatro secuencias, cada bit de cada byte y corrupción
con CRC recalculado, para verificar también el rechazo del patrón. Temporal borrado.

`check.cpp` permite inspeccionar el bucle con compilador ARM. Resultado compacto
en `arm_proxy.json` y `arm_proxy_disassembly.txt`; no se conservan objetos.
El compilador local difiere del instalado en Q; se requiere build/control exacto.

## Ensayo físico

Preparación: `tools/build_wav_current_v20.py --variant ping-words`.
Exige primero un BIN de control idéntico a V20 instalada. Ensayo:
`tools/trial_wav_current_v20.py --radio-after-rf`, con RF de control y2M,
RADIO/A0 y restauración exacta de V20 PCM. No se incorpora automáticamente.

Build actual: `diagnosticos/resultados_v20/ping_words_build_20261106_r2/report.json`.
El primer build abortó antes de operar Q porque el monitor estaba abierto.
El usuario cerró el monitor antes del segundo intento.

## Build y ensayo corto

Build de Q PASS: control idéntico al firmware PCM9aac. Candidato
`144563d2d5085dfaf2a78a882801e13bd09f9160181c1697180291e8b5297515`,
flash126.660 bytes, RAM94.832 bytes. No se presume que el tamaño proxy sea el
tamaño final del firmware. Stage de compilación retirado.

`diagnosticos/resultados_v20/ping_words_trial_20261106/report.json`: RF y
RADIO/A0 PASS;27,334 s,54.704.048 muestras PLAYING, margen5,091 %,cola7/16.
Siete de siete observaciones periódicas expuestas. El coste de check de lotes
RF+RF observados en PLAYING bajó de67,95 a61,81 µs (medias en ensayos de distinta
duración); prepare154,99 µs. No atribuir toda la variación de margen a esa media.

Restauración exacta V20 PCM10,031 s/401.408 muestras/dropped0/fatal0.
App/stage/red propios retirados;76.649 bytes de progreso duplicado eliminados
tras cotejar todas las filas en gui.json. Confirmación larga en curso en
`diagnosticos/resultados_v20/ping_words_long_20261106/report.json`.

## Confirmación larga completada

`diagnosticos/resultados_v20/ping_words_long_20261106/report.json`:
RF e integridad de RADIO/A0 PASS;127,352 s PLAYING,254.611.792 muestras.
Margen4,498 %,cola6/16,slack48.547 ticks;27/27 observaciones periódicas expuestas.
Control PCM largo anterior1,363 %/cola9. Comprobación RF+RF en PLAYING61,44 µs;
preparación154,53 µs. La ganancia de margen es3,135 puntos porcentuales;
no sumar ni inferir causalidad exacta a partir de tiempos anidados.
Sigue sin alcanzar el criterio de margen10 %.

V20 PCM9aac restaurada exactamente:10,022 s,401.408 muestras,dropped/fatal0;
pendingfalse. App, stage y red propios retirados. Progreso duplicado414.187
bytes eliminado tras cotejar filas con gui.json. Candidato aún no incorporado;
la instalación debe encadenar el nuevo recibo con el de PCM, preservando
ambos ensayos y la prueba original. No basta con sustituir el SHA del firmware.
