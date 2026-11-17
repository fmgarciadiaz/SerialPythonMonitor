# Diagnóstico privado de preparación SPI

Objetivo: localizar el ahorro necesario para intentar ADC8/CH1 a72 ticks
(160MHz/72=2,222222 MS/s). No añade perfiles ni modifica fuentes de producto.
Sobre la pareja PING+PCM separa: preparación total, espera de mutex, primera y
segunda mitad, consultas de respuestas, toma de muestras, copia de payload,
metadatos, CRC, trama vacía y desbloqueo.

Todos los contadores se actualizan exclusivamente desde el hilo SPI. No se
instrumenta el productor ADC ni se añaden locks. Se calibra el reloj al arrancar.
Los snapshots acumulados se congelan por segundo y se multiplexan en campos
108/112, conservando kind20 para el relay. Se retienen CRC, secuencia y control
de dropped/fatal. Esa sustitución invalida las métricas ordinarias de margen;
el observador de margen queda desactivado. Etapas anidadas se solapan; no sumar
sus tiempos ni restar automáticamente el coste de instrumentación. Incluyen ISR.

`stage.py` genera sólo sketch.ino y profile.h en memoria. Reutiliza el emisor
probado de wav_chunk_profile y su collector con nombres de etapas explícitos.
Pruebas locales: alcance acotado del parche, productor intacto, rechazo de
reaplicación y snapshots completos con reloj. Grupo focalizado26 tests PASS.

Build: `diagnosticos/resultados_v20/prepare_profile_build_20261106/report.json`.
Control idéntico a144563... (PING+PCM); candidato73c88657d16221954fdf3334c95665f30a09a63f2107e6604c24bb8ddaa47ede.
Ensayo en curso: `diagnosticos/resultados_v20/prepare_profile_trial_20261106/report.json`.
El arnés restablece la pareja PING+PCM al terminar; no se incorpora instrumentación.

## Primer ensayo: fallo de integridad, restaurado

El ensayo con instrumentación completa no pasó RADIO/A0: el relay rechazó
una trama con CRC correcto y dropped1; cola pico16. No atribuirlo a una mejora
ni usar sus métricas como aceptación. Hubo ocho snapshots parciales útiles:
preparación acumulada161,23 µs, copia/entrega46,96 µs por mitad; en el último
intervalo182,34 y59,13 µs, respectivamente. Copia/entrega incluye k_sem_give,
por lo que aún no identifica el coste de memcpy. Mutex<1 µs medio, metadatos
~1 µs, seal~12 µs. Incluyen fases de adquisición y audio y preempciones.

Pareja PING+PCM restaurada y verificada; app/stage/red propios retirados.
Revisión2: sólo copia de palabra, liberación del slot y preparación total;
registra uno de cada16 lotes y sólo ADC8/80ticks. Conserva snapshots y CRC.
No se publican márgenes con esos campos.26 pruebas focalizadas PASS.
Build `prepare_profile_build_20261106_r2` en curso; el build previo se conserva
como evidencia histórica, no como descripción de la instrumentación actual.

Revisión2 cerrada PASS: RF y RADIO/A0,27,251 s;16 snapshots completos.
Preparación162,57 µs,copia44,84 µs,liberación15,77 µs (medias acumuladas
muestreadas); último intervalo156,19/53,62/1,03 µs. El estado del productor y
las interrupciones influyen en la entrega. No hay margen calificable aquí.
V20 PING+PCM restaurada, snapshot y401.408 muestras verificadas sin pérdidas.
Siguiente candidato privado: copia alineada de la trama, sin alterar liberación.
