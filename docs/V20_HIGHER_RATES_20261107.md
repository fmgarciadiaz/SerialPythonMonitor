# Próxima tanda de tasas V20

Los perfiles públicos y la pareja instalada permanecen sin cambios. Las pruebas
usan perfiles privados y restauran la misma pareja V20, sin volver a V19.

## Escalones ya compilados: adquisición sin audio

Cada caso duró al menos 20 segundos, recibió la cantidad completa de muestras y
terminó sin pérdidas ni fallo fatal. Configuración previa restaurada e identidad
sin cambios. Esto no valida audio, dibujo visible ni comportamiento analógico.

| Bits | Tasa (MS/s) | Margen medio | Cola pico |
|---|---:|---:|---:|
| 10 | 1,379310 | 12,93% | 2/4 |
| 12 | 1,111111 | 13,16% | 2/4 |
| 12 | 1,126760 | 11,50% | 2/4 |
| 12 | 1,142857 | 9,79% | 2/4 |

Informes: `diagnosticos/resultados_v20/higher10_installed_20261107/report.json`
y `higher12_installed_20261107/report.json`. Cola 2/4 no cumple el criterio
estricto de pico inferior a media capacidad, aunque no hubo pérdidas.

## Pareja candidata aislada

`experiments/v20/higher_rates/profile.py` crea copias de las fuentes en memoria;
rechaza deriva de los encabezados emparejados y reaplicación. Mantiene todos los
perfiles anteriores. Único cambio de recorrido: usa el helper de copia alineada
existente en la rama pipelined de 10/12/14 bits; conserva liberación y orden.

| Bits | Ticks candidatos | Tasas (MS/s) |
|---|---|---|
| 8 | 67 / 66 | 2,388060 / 2,424242 |
| 10 | 114 / 112 | 1,403509 / 1,428571 |
| 12 | 138 / 136 | 1,159420 / 1,176471 |
| 14 | 156 / 152 | 1,025641 / 1,052632 |

Cola 16 para 8 bits, 4 para los otros formatos. Estos son candidatos, no tasas
aceptadas. Compilar control y candidato, verificar SHA y fuentes, luego probar
RF corto por separado antes de ensayos largos y RADIO/A0.

Herramientas: builders con `--variant higher-rates` y
`tools/trial_higher_rates_v20.py` con bits/ticks explícitos. El trial reutiliza
restauración remota durable, snapshot e identidad. Ningún catálogo se modifica.

## Primera pareja privada: resultados físicos

`higher8_67_20261107/report.json`: 8 bits, 2,388059 MS/s, 20 segundos completos
sin pérdidas; margen medio 2,922%, cola 4/16, slack mínimo 6.536 ticks. Restauración
verificada. No valida audio ni holgura; no incorporar como tasa estable.

`higher8_66_20261107/report.json`: 2,424242 MS/s falló: relay rechazó la segunda
mitad de un lote: CRC correcto, fatal MCU=1, dropped=0 y cola pico5/16.
La secuencia impresa era la anterior al lote entero: no prueba un salto de
secuencia entre tramas. Misma pareja original
restaurada, sin recuperación pendiente. No habilitar esta tasa.

`higher_multibit_awake_20261107/report.json`: tres casos de 20 segundos, tiempo y
cantidad completa de muestras, sin pérdidas; control inicial y restauración OK:

| Bits | Tasa (MS/s) | Margen medio | Cola pico |
|---|---:|---:|---:|
| 14 | 1,025641 | 21,90% | 2/4 |
| 12 | 1,159420 | 17,45% | 2/4 |
| 10 | 1,428571 | 21,80% | 2/4 |

La cola pico 2/4 sigue sin satisfacer el criterio estricto inferior a media
capacidad. Son pruebas RF cortas: RADIO/A0 y ensayos largos pendientes.

### Correcciones del arnés

Los perfiles privados deben llevar `optimized_transport=True`: habilita el
puente seguro por 14 bits/40 kS/s al cambiar entre configuraciones rápidas.
Una tanda anterior pasó 10 bits/1,403508 (margen 23,20%) pero se detuvo al cambiar
a 12 bits sin ese puente. No atribuir ese fallo al máximo físico de ADC12.

Dos activaciones agotaron la espera remota sin que el cliente observara ready;
restauración OK, cero candidatos medidos. Otra traza vio done a los 15,7 segundos
monotónicos locales aunque el supervisor tenía plazo de 180 segundos. Una
comparación posterior de 5 segundos coincidió entre Q y Mac (5,18 s incluido ADB).
No hay evidencia de un reloj Q permanentemente incorrecto. Se añadieron tiempos
de reloj/monotónico al registro de transiciones y `caffeinate -i` acotado al
ensayo; la tanda exitosa observó ready a 115,339 s monotónicos/115,333 s de reloj.
La protección NSProcessInfo previa permite reposo del sistema; suspensión local
es una hipótesis, no una causa probada.

El lanzamiento remoto usa Popen con sesión y stdio separados de ADB. Se corrigió
el conteo de resultados para varios casos, y el plazo privado se ajusta al
presupuesto solicitado. Nada de esto modifica el recorrido normal del monitor.

## Escalones superiores de 12 y 14 bits

`higher12_14_upper_20261107/report.json`: ambos casos pasaron 20 segundos,
cantidad completa e integridad, con control inicial y restauración verificados.

| Bits | Tasa (MS/s) | Margen medio | Cola pico |
|---|---:|---:|---:|
| 14 | 1,052631 | 18,98% | 2/4 |
| 12 | 1,176470 | 16,63% | 2/4 |

La pareja original V20 sigue instalada, sin marcador pendiente. Apps, redes y
stages privados de las sesiones se retiraron tras verificar restauración.
57 pruebas focalizadas locales pasan. El catálogo público continúa intacto.
Próximo paso: ensayos RF largos y RADIO/A0 en los candidatos prometedores;
2,424242 MS/s requiere nueva mejora antes de repetir.

## 8 bits: confirmación RF larga

`adc8_2388_long_20261107/report.json`: 2,388059 MS/s durante 120,073 segundos,
286.568.848 muestras completas sin pérdidas ni fallo fatal. Margen medio 2,374%,
cola pico 10/16 y slack mínimo 2.788 ticks. Control inicial y restauración OK;
apps/stages/red privada retirados. No cumple holgura y no certifica RADIO/A0.

Corrección de diagnóstico a 2,424242 MS/s: `previous_seq=17713` es el checker
anterior al lote físico de dos tramas; `half=2,seq=17715` por sí solo es coherente.
La trama rechazada marca fatal MCU=1 (offset60), dropped=0, epoch con bit fatal,
cola pico5/16. No atribuirlo a pérdida de secuencia ni agotamiento de cola. El
MCU conserva guardas de DMA/timestamps/polling; falta distinguir cuál falló.

## Nuevo sondeo 10/12 bits · 14/11

En `higher_10_12_screen_20261114`, 10 bits/102 ticks (1.568.627 S/s)
completó 20,015 s y 31.372.896 muestras sin dropped/fatal; margen medio
13,17 %, cola pico 2/4 y slack mínimo 331.718 ticks. Al cambiar a 12 bits/132
ticks (1.212.121 S/s) se agotó el plazo de recepción; ese candidato no llegó a
medirse. La pareja se restauró y los temporales privados se retiraron.

En `higher12_132_isolated_20261114` un ensayo aislado no alcanzó el candidato:
el flujo cerró en el control inicial de 14 bits/40 kS/s. La causa no quedó
determinada; la restauración y la recuperación de 10 s pasaron. No atribuir el
fallo a 12/132. Ninguna tasa nueva se incorporó; 10/102 requiere ensayos más
largos, carga combinada y calificación adicional.
