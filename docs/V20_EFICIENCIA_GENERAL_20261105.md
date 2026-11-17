# Eficiencia general V20 · 5/11/2026

## Cambios incorporados

- Mediciones: interpolar sólo los vecinos de cada cruce, sin construir un eje temporal auxiliar completo. Con señal de 2 kHz, los resultados antes/después fueron iguales. En una ventana de 4 M muestras, mediana 2,44→0,54 ms y máximo de memoria temporal medido con tracemalloc 8,02→1,00 MB. Es un coste aislado, no FPS.
- Audio: respetar el límite de actualización de mediciones antes de copiar las ventanas de RADIO y sus tiempos. El audio y las muestras continúan procesándose sin esa limitación visual.
- FFT: conservar por panel las coordenadas logarítmicas de los bins mientras siga siendo el mismo array de frecuencias. Caché acotada e invalidación al cambiar fuente o vaciar panel; conservado el arreglo de repintado de F pico.
- Heatmap: guardar los espectros históricos en float32, la misma precisión que ya tenía el raster final. Conservados los píxeles en las pruebas; almacenamiento máximo de espectros 128→64 MiB por panel con FFT65536 y 512 filas. El raster y otros datos consumen memoria adicional.
- V(t): presupuesto de coste medido para vistas RF de detalle reducido por encima de 40 kS/s. Reserva tiempo para otras tareas; excluye RADIO, FILTER, WAV, Synth, SINGLE y raster. Arranque y detalle completo mantienen las guardas conservadoras.

## FPS: comparación gráfica sintética

Ventana Qt nativa, historias continuas sintéticas, cuatro segmentos A/B/B/A por caso; todas las observaciones expuestas. El eje conserva su caché en ambos casos para aislar cadencia.

| Caso | Actual anterior | Candidata |
|---|---|---|
| 40 kS/s, 80.000 muestras | 27,30 / 26,66 FPS | 26,30 / 26,63 FPS |
| 2 MS/s, 4 M muestras | 16,86 / 16,77 FPS | 20,95 / 21,31 FPS |

La mejora de aproximadamente 26 % corresponde al segundo caso; no hay mejora acreditada en el primero. Esta comparación no incluye ADC, transporte ni DSP físico.

## Arranque de audio y margen

Dos intentos de RADIO/A0 a 1,86 MHz se detuvieron antes del primer audio por buffer completo, aunque ADC y restauración pasaron. Se reprodujo por separado una carrera: un reintento PCM podía llegar al publicarse la respuesta anterior, antes de liberar su clave pendiente, y ser descartado para siempre. La clave ahora se libera antes de publicar y el finally no elimina la reserva de un reintento nuevo. Un único executor sigue serializando la producción. La prueba determinista falló antes y pasó después.

El mismo escenario pasó después de corregir el orden: RADIO/A0 aproximadamente 20 s, ventana expuesta 6/6 observaciones, margen medio de envío reproduciendo 12,19 % a 1,86 MHz; cola pico 4, por lo que no cumple holgura estricta completa. A 2 MHz pasó el ensayo corto con 0,488 % de margen medio, insuficiente. Ambos restauraron el Q con identidad verificada y 10 s sin pérdidas. No se alteraron firmware, relay, integridad, límites ni tasas públicas. La carrera corregida no demuestra resueltos todos los arranques o cortes.

## Siguientes candidatos, sin incorporar

El [relay TCP privado](../experiments/v20/tcp_partial_fastpath/README.md) pasó
RADIO/A0 a 2 MHz durante 27,328 s con interfaz nativa y restauración verificada.
Su margen de 0,547 % y cola pico 11/16 no acreditan mejora frente al control
original (0,488 %, 10/16). No se incorporó; la holgura de salida sigue pendiente.

Heatmap aún puede duplicar FFT para dos paneles con la misma fuente y reconstruye su raster completo. RADIO conserva temporales en validación de continuidad y remuestreo. Cambiar esas rutas requiere comparar bloques, bordes, gaps y wrap, además del audio; no se reescribieron por intuición. Para mejorar margen a 2 MHz hace falta estudiar servicio MCU/relay bajo audio, no elevar FPS ni ocultar pérdidas.

[Evidencia acotada](../diagnosticos/resultados_v20/efficiency_20261105/). Las comparaciones de frecuencia y FPS, los fallos previos y los controles posteriores se conservan separados.

## Comprobación física V(t)

Dos sesiones normales de 10 s: ADC14/40 kS/s dual con ventana de 9000 muestras, mediana observada 62,14 FPS; ADC8/2 MS/s CH1 con ventana de 4 M muestras, mediana 21,02 FPS. Todas las observaciones durante adquisición estuvieron expuestas. Los primeros tres intervalos de la sesión alta fueron 10,8–12 FPS mientras arrancaba/llenaba; después 20–22 FPS. No confundir las repintadas durante desconexión con adquisición activa. Ambas sesiones restauraron 10 s sin dropped/fatal y la misma identidad.

Una ejecución de todos los tests Qt juntos terminó con SIGSEGV sin traceback Python. Se verifican grupos separados; la causa de esa caída conjunta no está cerrada ni se atribuye a estos cambios por esa única observación.

Se protegió también la entrada de dibujo: no prepara curvas con ventana oculta o en cierre, y no llama isExposed sobre un objeto que no sea QWindow. SINGLE conserva la ruta de captura oculta. La regresión de cursores se repitió sin el traceback de handle inesperado. Esto no prueba por sí solo la causa del SIGSEGV conjunto.

## Cierre de pruebas

La última ejecución conjunta, después de la guarda de ciclo de vida, pasó **46 tests** en 19,29 s, con faulthandler y sin traceback. Incluye reintento PCM, interpolación, memoria heatmap/píxeles, caché FFT, cadencia/guardas, cursores, señales cuadradas, medidores y Pulso. La caída inicial permanece registrada como incidencia, sin atribución causal definitiva. Q quedó restaurado y libre; tasas y binarios intactos.
