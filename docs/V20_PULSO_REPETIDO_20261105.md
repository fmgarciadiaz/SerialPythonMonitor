# Pulso repetido · mitigación host, 5/11/2026

El botón envía una solicitud nueva por clic; el Q confirma IDs distintos.
Ensayo físico ADC14/40 kS/s dual, A0 observado en CH2, niveles DAC400/3200:

| Ruta | Ancho solicitado | Pulsos observados |
|---|---|---|
| Temporizador µs | 1000 µs | 4/10 |
| Temporizador µs | 10000 µs | 2/10 |
| Supervisor ms | 10 ms | 20/20 (dos corridas) |
| Supervisor ms | 1 ms | 10/10 |

No se atribuye una causa de registros DAC concreta sin ensayo adicional. El
fallo de la ruta µs queda abierto. Se añadió una mitigación host: sólo anchos
exactamente múltiplos de 1000 µs se envían como milisegundos, sin redondear el
valor solicitado. La temporización usa el supervisor y tiene resolución más
gruesa; estas corridas verificaron presencia, no precisión del ancho ni jitter.
Otros anchos mantienen la ruta µs con advertencia en el tooltip. El estado
muestra ancho y ruta de temporización en lugar de una frecuencia irrelevante.

Prueba Qt offline: cinco clics producen cinco solicitudes; unidades de 100,
1000, 1250, 10000 y 65535 µs conservadas correctamente. PASS.
Las tres sesiones físicas restauraron el perfil y verificaron 10 s continuos,
cero dropped/fatal e identidad V20 igual. Firmware y relay no modificados.

Resultados pequeños en `diagnosticos/resultados_v20/pulse_repeat_20261105/`,
`pulse_repeat_compare_20261105/` y `pulse_ms_1_20261105/`.
