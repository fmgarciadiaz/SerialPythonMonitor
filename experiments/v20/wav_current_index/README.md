# Índice aritmético de propiedad WAV · candidato privado

Experimento aislado para `wav_hw::current()` de
`arduino/v20/oscilloscope/sketch/wav_dma.h`: reemplaza el recorrido de 30 slots
por resta, división y resto constantes sobre slots de 480 halfwords (960 bytes).
No modifica producción, recibos, firmware instalado ni el Q. No se compiló ni
flasheó firmware; no hay cambios de comportamiento DMA desplegados.

`current_index.h` contiene una función C++17 pura, inline y parametrizada por un
lector de longitud. Lee sólo `nodes[slot].LinkRegisters[2]`, sin copiar las 30
longitudes. Conserva prioridad del neutro (`-2`), rechazo (`-1`), rango de los
30 slots, alineación de halfword, `remaining <= 960` y la igualdad
`within + remaining == length(slot)`. Conserva también las respuestas que el
original produzca para longitudes cero, impares o inválidas; no añade validación
del descriptor.

La precondición es una base PCM real en SRAM con los 28.800 bytes contiguos sin
desbordamiento de dirección de 32 bits. Las pruebas usan `0x20000000`. La
equivalencia compara valores capturados; no demuestra coherencia de lecturas
concurrentes ni altera el orden de lectura de CSAR/CBR1 propuesto abajo.

## Reproducción local

Desde la raíz del repositorio (binarios fuera del árbol):

```sh
clang++ -std=c++17 -O2 -g -Wall -Wextra -Werror \
  -fsanitize=address,undefined -fno-omit-frame-pointer \
  experiments/v20/wav_current_index/test_current.cpp -o /tmp/wav_current_index_test
/tmp/wav_current_index_test
clang++ -std=c++17 -O2 -Wall -Wextra -Werror \
  experiments/v20/wav_current_index/bench_current.cpp -o /tmp/wav_current_index_bench
/tmp/wav_current_index_bench
```

Resultado del 6/11/2026, Apple clang 21.0.0, host x86_64:

```text
PASS 85644358 baseline comparisons; at most one descriptor read
Host median ns/call baseline=22.8709 candidate=1.88285 checksum=22066496
```

El oráculo conserva el bucle y sus condiciones; sustituye exclusivamente los
registros/punteros/longitudes por argumentos numéricos. Se recorren todos los
bytes de los 30 slots, pares e impares, con todos los restantes 0..960, para
tres perfiles: completo, corto/cero e inválido. Se agregan longitudes 0..1918 en
cada slot con extremos y centros, neutro dentro/fuera del rango incluso impar,
direcciones inmediatamente inferiores/superiores, extremos de uint32 y un
millón de casos con semilla fija `0x57415620`. El lector instrumentado verifica
que nunca haya más de una consulta ni índice fuera de rango. ASan/UBSan no
reportaron errores.

El microbenchmark usa 65.536 entradas, 32 pasadas y cinco mediciones alternadas;
75 % de entradas válidas repartidas entre slots, más alineación inválida,
fuera de rango y neutro. Es una medición nativa pequeña de funciones sin acceso
a registros. No acredita ahorro en Cortex-M33, margen de cola, DAC/ADC,
estabilidad física ni FPS; tampoco representa el reparto real de llamadas.

## Propuesta exacta de integración (pendiente)

Compilación aislada del 6/11/2026:
`diagnosticos/resultados_v20/wav_current_build_20261106/report.json`.
El control reprodujo exactamente el BIN instalado
`52f933bdb9c632544624e5d4188a740a9cdb429596bfe5a4d926900e7538aefe`.
Después compiló el candidato
`a1f8406d3e5f31a267aa5956284fab727468432930dbe89b9a5985dc7b480a0f`,
también de 50.616 bytes. El resumen del compilador informa flash 126.644→126.652
bytes y RAM 94.672→94.728 bytes (36 %); no son medidas de rendimiento.
La función no apareció como símbolo separado: no se acreditó inspección de
su desensamblado por esa vía. El ELF y los intermedios quedaron sólo en el Q
y fueron eliminados al terminar; se conserva el BIN y logs pequeños.

No se cargó el candidato. La recarga posterior de la pareja original conservó
exactamente el snapshot previo y verificó 10,025 s, 401.408 muestras y cero
dropped/fatal. En ese punto todavía faltaba el ensayo físico aislado.

## Resultado físico: no incorporado

`wav_current_trial_20261106/report.json` pasó 40 kS/s durante 10 s y 2 MS/s
durante 20 s, con cantidad y duración verificadas, sin dropped/fatal. Margen
RF de 2 MS/s: 7,237 %; no es una mejora frente al control previo cercano al 7,6 %.

`wav_current_radio_20261106/summary.json` pasó RADIO710k/A0-40k con ADC8/2M
durante 27,360 s y ventana expuesta 13/13 observaciones. Se usaron consultas de
80 ms, igual que el control original: margen 1,335 %, pico10/16, frente a
1,289 % y 10/16 del control largo. CHECK asociado a CHUNK: 151,84 µs frente a
153,83 µs. Son corridas secuenciales de distinta duración, sin prueba de mejora
material; el microbenchmark Mac no anticipó una ganancia útil global.

Ambos ensayos restauraron exactamente la pareja original y el gobernador CPU.
La última verificación: 10,026 s, 401.408 muestras y cero dropped/fatal. Se
eliminaron apps y contenedores temporales, stages y redes vacías propias. La
variante se conserva sólo como experimento pequeño y no se promovió.

49 tests locales de recuperación/ensayos pasaron antes de RADIO/A0. El siguiente
estudio debe separar decode, poll, validación de muestras y publish/cache: CHECK
todavía engloba todo y la búsqueda de slot no resultó un cuello dominante.

Para el ensayo privado, copiar el helper al árbol de sketch, incluirlo en
`wav_dma.h` y sustituir únicamente el cuerpo de `current()` por:

```cpp
static_assert(scope_wav::SLOTS == wav_current_candidate::slots);
static_assert(scope_wav::POINTS == wav_current_candidate::points);
const uint32_t address = GPDMA1_Channel4->CSAR;
const uint32_t remaining = GPDMA1_Channel4->CBR1 & DMA_CBR1_BNDT;
return wav_current_candidate::current(
    address, remaining, reinterpret_cast<uint32_t>(data),
    reinterpret_cast<uint32_t>(&neutral),
    [](unsigned slot) -> uint32_t { return nodes[slot].LinkRegisters[2]; });
```

Mantener `SCOPE_WAV_FAST`, los registros leídos y la máscara BNDT originales.
No tocar descriptores, colas, IRQ, DMA, cache, tasas, protocolos ni la pareja
aceptada. Antes de promover: compilación para el destino, inspección del código
generado y campaña física/restauración autorizadas por el coordinador. Este
experimento no habilita tasas públicas ni modifica los recibos de trabajo.
