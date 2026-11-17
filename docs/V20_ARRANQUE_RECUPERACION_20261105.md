# Arranque y recuperación V20 · 5/11/2026

## Fallo observado

La sesión del usuario registró «El Q cerró el flujo» a ADC14/40 kS/s dual, sin RADIO/A0, con dropped/fatal en cero. Linux, Scope V20 y relay seguían activos. El relay informó `PC disconnected or too slow; close session (sent=576)`: terminó esa conexión después de un envío TCP parcial; no se trató de un reinicio u OOM del Q.

Se observó `receiver_lifecycle.py` con el flag macOS `dataless`, y su lectura tardó varios segundos. Ese módulo se importaba después de abrir TCP. También se tomó una muestra de un intento posterior bloqueado en `read()` de `arduino/v20/oscilloscope/sketch/batch2_ownership.h`, durante la comprobación de identidad previa a la conexión. Los archivos de V20 habían sido retirados a iCloud; no se asumió que el Q estaba colgado por la sola demora del monitor.

## Cambios

- Importar el ciclo de recuperación y sus dependencias antes de abrir el socket.
- Crear/materializar el registro de sesión antes del flujo TCP. El estado inicial es `awaiting_baseline`, sin afirmar captura ni restauración. La captura real reutiliza ese archivo y mantiene la escritura del baseline antes de aplicar cambios al dispositivo.
- Comprobar si recibo, fuentes y pruebas necesarias para la identidad están sólo en iCloud antes de leer su contenido. En macOS se solicita la descarga con Foundation y se espera hasta 10 s por grupo; si no termina, se devuelve un mensaje específico para volver a Conectar o elegir «Mantener descargado» en Finder. No se reinicia el Q ni se rebajan hashes/contratos.
- El progreso muestra «Preparando receptor y registro de recuperación» antes de abrir la conexión.

La protección detecta archivos marcados como cloud-only; no es un límite universal para cualquier bloqueo del sistema de archivos. Conviene mantener descargada la carpeta del proyecto. El relay instalado todavía cierra la sesión ante un envío TCP parcial; esta revisión no cambia su binario ni afirma corregida esa política de transporte.

## Validación

Dos conexiones normales consecutivas pasaron a ADC14/40 kS/s dual: 10 s de adquisición y 10 s de restauración por sesión, misma identidad, sin dropped/fatal. La primera lectura de los fuentes previa al ensayo estuvo demorada por la nube; después de materializar V20, la llegada a adquisición tomó 4–5 s en ambos intentos.

«Restablecer» recargó la misma pareja, dejó ADC14/40 kS/s dual, generador OFF/WAV IDLE, y pasó su comprobación de 10 s. Se conserva un informe separado del intento anterior, sin sobrescribirlo.

Pruebas focalizadas: descarga residente/satisfactoria/agotada/fallida, ausencia de comandos macOS en otras plataformas, error de journal antes de abrir conexión, reutilización de journal y regresiones del receptor. Un primer grupo tuvo dos errores del entorno de prueba: cola simulada sin `cancel_join_thread` y fixture histórica fría con timeout. Se corrigió la cola simulada y se repitió el grupo del receptor después de materializar sus fixtures; 18/18 PASS.

Evidencia: `diagnosticos/resultados_v20/recovery_reconnect_20261105/`,
`diagnosticos/resultados_autoload_v20/restablecer_reconnect_20261105.json` y
`diagnosticos/resultados_v20/recovery_post_reset_20261105/`.

## Margen pendiente

Seguimiento: [relay TCP privado y ensayo con restauración](../experiments/v20/tcp_partial_fastpath/README.md).
La repetición pasó integridad a 40 kS/s y 2 MS/s, pero a 2 MS/s conserva sólo
7,60 % de margen RF: no se promovió el candidato ni ninguna tasa.

Primero se verifica que Restablecer → Conectar → Desconectar → Conectar funcione. Los últimos 20 s a 2 MS/s con RADIO/A0 pasaron integridad, pero tuvieron sólo 0,488 % de margen medio y cola pico 10/16. No ampliar tasas ni interpretar una recuperación correcta como holgura de adquisición.

## Reconexión posterior a Restablecer

La prueba posterior también pasó dos conexiones consecutivas, cada una con 10 s de adquisición y restauraciones de 10,036 y 10,018 s, sin dropped/fatal, identidad final igual. En total se verificaron cuatro conexiones normales y una recarga explícita de la misma pareja. Esto no acredita todavía tolerancia a cualquier pausa del sistema ni estabilidad prolongada a 2 MHz.

## Disponibilidad local observada en Finder

La carpeta del proyecto ya tenía «Keep Downloaded» marcado; no se cambió esa preferencia. Finder mostraba todavía una descarga de iCloud en curso (aproximadamente 2,48 de 3,08 GB y 36.173 elementos en la cola general). Varias subcarpetas figuraban aún «In iCloud». Esa observación no demuestra que toda la cola pertenezca al proyecto. La protección de V20 no acelera ni cancela esa descarga externa.

Se descartó una prueba de redirigir el caché de bytecode: obligaba a leer otro fuente frío y no acreditó mejora de arranque. El intérprete, el entorno y la ubicación habitual de caché se conservan. Un grupo adicional de pruebas de migración se canceló mientras importaba bytecode de fixtures V19 desde la nube; no se contabiliza como pase. Los 19 tests de descarga/journal/recovery, 18 del receptor y 4 de UI/retry sí pasaron.
