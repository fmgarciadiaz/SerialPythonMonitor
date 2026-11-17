# Desglose privado de CHUNK · V20

Instrumentación aislada sobre las fuentes originales, sin el candidato de
índice DMA descartado. No se incorpora a producción ni sirve para calificar
margen, FPS o tasas. Los ticks observados pueden incluir interrupciones.

Mide decode de CHUNK/QUERY, poll invocado por submit, validación de muestras,
publish, copia PCM, limpieza de caché, descriptor y submit completo. Mantiene
CRC, validación de valores, colas, orden de las dos mitades y propiedad DMA.
No imprime dentro del audio ni instrumenta el poll del temporizador ISR.

Los contadores se actualizan sólo desde el hilo de comandos SPI. Se congela
una instantánea por segundo y se distribuye, con etiqueta privada `0xd7`, en los
campos 108/112 de las tramas nativas kind20. No se agregan tramas ni bytes de transporte;
esas posiciones dejan de representar métricas de envío y no se usan para
calificar rendimiento. El colector verifica CRC, secuencia, pérdidas y geometría,
y acepta sólo instantáneas completas identificadas por época/generación.

`clock_pair` informa el coste básico de leer el reloj dos veces; `clock_hz`
publica la frecuencia real del contador de Zephyr. No se descuenta esa cifra
automáticamente: no mide todo el coste adicional de instrumentar. Los tiempos
son acumulados, incluyen preparación de audio inicial y sus categorías se
solapan; no deben sumarse como si fueran etapas independientes.

Pruebas locales: reloj circular, sumas de 64 bits, calibración, congelamiento,
fragmentos incompletos/inconsistentes, CRC/secuencia/dropped y anclas exactas.
C++17/ASan/UBSan pasó. El grupo Python de instrumentación y recuperación pasó
55 tests. Los binarios de prueba se compilan fuera del repositorio y se retiran.

Build corregido `diagnosticos/resultados_v20/wav_chunk_profile_build_20261106_r2/report.json`:
control BIN idéntico al original y candidato
`da6d8b73fd457cc645a6158674576805f61627a2f3f0adec6f18f025d447d5bf`.
Flash 128.504 bytes; RAM 96.544 bytes (36 %). Stage remoto eliminado tras
verificar transferencias. Artefactos conservados: BIN, hashes y logs pequeños.

Ensayo físico: `diagnosticos/resultados_v20/wav_chunk_profile_trial_20261106_r2/report.json`.
Se ejecutan RF40k/10s, RF2M/20s y después GUI RADIO710k/A0-40k/20s en una sola
activación privada; límite remoto desde ready de 180 s y GUI acotada. App,
firmware, binding y fuentes son privados y exactos; nunca se modifica el recibo
normal. Restauración original y snapshot10s se verifican antes de limpiar.

## Resultado

La primera variante kind21 cerró el flujo al pasar a 2 MHz; RF40k pasó y la
restauración original pasó 10,026 s. Se encontró que el relay original acepta
native kind20 y rechaza kind21. Esa variante no se incorporó. La corrección usa
kind20 con etiquetas privadas sólo en los dos campos de tiempos, sin alterar
el relay. El observador ordinario de margen está desactivado en la GUI privada;
los datos no se presentan como tiempos de envío ni como medidas de pila.

La repetición pasó RF40k/10s, RF2M/20s y RADIO/A0 durante 27,323 s, con ventana
expuesta 13/13 observaciones. Se recibieron 110.051 tramas de perfil y 95.299.136
muestras en esa conexión, con 16 instantáneas completas retenidas. Reloj
publicado: 160 MHz. Sin errores de audio ni de integridad. Medias acumuladas
instrumentadas de la última instantánea (incluyen el cebado inicial):

| Etapa | Casos | Media µs |
|---|---:|---:|
| Decode CHUNK | 2.306 | 11,69 |
| Decode QUERY | 249 | 68,53 |
| Poll dentro de submit CHUNK | 2.306 | 1,94 |
| Validación de muestras | 2.306 | 27,38 |
| Publicación total | 2.306 | 21,91 |
| Copia PCM, incluida en publicación | 2.306 | 18,44 |
| Limpieza caché, incluida en publicación | 2.306 | 0,63 |
| Descriptor, incluido en publicación | 2.306 | 0,99 |
| Submit CHUNK completo | 2.306 | 53,74 |
| Par de lecturas de reloj | 1.000 | 0,394 |

No sumar filas anidadas ni restar sin más la calibración. La validación y la
copia dominan dentro de submit; la búsqueda DMA y la caché no fueron el coste
principal en este ensayo. QUERY tiene un decode costoso, pero hay muchos menos
QUERY que CHUNK. El próximo candidato debe optimizar validación/copia sin
publicar muestras inválidas ni cambiar propiedad DMA; esto no promete una
mejora equivalente del margen global.

Restauración final: misma pareja y snapshot original, 10,029 s, 401.408 muestras,
dropped/fatal cero. Apps, contenedores, stages y redes vacías propias retirados.
Se conserva evidencia pequeña y se eliminó progreso duplicado tras verificarlo
contra gui.json. Último grupo local: 56 tests PASS. No se cambió producción.
