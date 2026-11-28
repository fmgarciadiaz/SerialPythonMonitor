# Revisión Técnica V21 y Oportunidades de Mejora (26/11/2026)

> **REGLA DE AISLAMIENTO:** V17, V18 y V19 permanecen archivadas en `historico/`. **V20 es la pareja estable y no debe modificarse.** Todo el trabajo nuevo va exclusivamente en `arduino/v21/`, `monitor/v21/` y `tests/v21/`.

---

## 1. Estado General de V21

Al 26 de noviembre de 2026, V21 integra avances importantes respecto a V20:

* **Integridad local verificada:** `arduino/v21/manifest.json` y `monitor/v21/q_support/installed_pair.json` tienen **0 discrepancias** de SHA256 frente a los archivos en disco.
* **Cola y transporte:**
  * `max_slots = 40` en SRAM3 ([`acquisition_storage.h`](arduino/v21/oscilloscope/sketch/acquisition_storage.h)) y `HighSingleSamples` de 16 slots para perfiles rápidos de 10/12/14 bits (`static_assert` C++ verificados).
  * `PCM12` (22 × 640 muestras) para salida de audio RADIO/A0 (`pcm12.h`, `wav_protocol.h`, `unoq_wav.py`).
  * `deferred_scratch_credits` / `publish_deferred_scratch()` en [`sketch.ino`](arduino/v21/oscilloscope/sketch/sketch.ino#L246) durante el DMA RX.
  * Envío atómico por lote de 2 frames (`scope_send_batch`) en [`frame_send_batch.h`](arduino/v21/relay/frame_send_batch.h) y [`unoq_config_stream.c`](arduino/v21/relay/unoq_config_stream.c).
* **Tests:** Las suites unitarias verificadas de `tests/v21/` (`test_clone.py`, `test_sram3_queue_expansion.py`, `test_radio_poll_policy.py`, `test_radio_bandwidth_options.py`, `test_wav_reset_confirmation.py`, `test_synth_keyboard_autostart.py`, `test_synth_output_display.py`) pasan correctamente cuando se ejecutan sin mezclar bindings Qt en el mismo proceso.

---

## 2. Bugs e Inconsistencias a Corregir

### 2.1. Perfil `ticks = 65` (ADC8, ~2,461 MS/s) huérfano entre firmware y monitor
* **Dónde aparece:** [`arduino/v21/oscilloscope/sketch/high_rate_profile.h`](arduino/v21/oscilloscope/sketch/high_rate_profile.h#L5), [`arduino/v21/relay/high_rate_profile.h`](arduino/v21/relay/high_rate_profile.h#L5), [`sketch.ino`](arduino/v21/oscilloscope/sketch/sketch.ino#L637) y [`unoq_config_stream.c`](arduino/v21/relay/unoq_config_stream.c#L166).
* **Problema:** No está declarado en [`monitor/v21/receiver/native_profiles.json`](monitor/v21/receiver/native_profiles.json) ni en [`monitor/v21/receiver/unoq_acquisition.py`](monitor/v21/receiver/unoq_acquisition.py). Si se intenta negociar o se recibe por wire, el monitor no lo reconoce.
* **Acción:** Definir si `ticks = 65` se incorpora explícitamente en `native_profiles.json` y `unoq_acquisition.py` (como experimental) o si se retira del firmware/relay para mantener el contrato pareado 1:1.

### 2.2. Tooltips de la GUI desactualizados (`32` vs `40` slots)
* **Archivo:** [`monitor/v21/app.py`](monitor/v21/app.py#L6117-L6125).
* **Problema:** Para `experimental_adc8` (p. ej. `ticks = 66, 67, 72, 80`), los textos del tooltip siguen diciendo `"ADC8/CH1 con cola 32 en SRAM3"`, `"cola pico 8/32"` y `"(32 slots)"`, mientras que el firmware, el relay y `native_profiles.json` ya operan con **40 slots**.
* **Acción:** Actualizar los textos del tooltip de `experimental_adc8` para reflejar los **40 slots** vigentes (o leer dinámicamente `profile._native['queue_slots']`).

### 2.3. Tuplas legacy de `16` slots en `_visible_experimental_adc8`
* **Archivo:** [`monitor/v21/receiver/unoq_acquisition.py`](monitor/v21/receiver/unoq_acquisition.py#L16-L24).
* **Problema:** `_visible_experimental_adc8` conserva `(8, 1, 80, 3488, 16)` y `(8, 1, 72, 3488, 16)` cuando en `native_profiles.json` ambos perfiles ya tienen `"queue_slots": 40`.
* **Acción:** Limpiar las tuplas obsoletas de 16 slots una vez confirmado que no se usan como fallback.

### 2.4. Latencia de buffering en `RADIO/A0` a 20 kHz con `PCM12`
* **Archivo:** [`monitor/v21/radio/output.py`](monitor/v21/radio/output.py#L24-L30).
* **Problema:** `minimum_blocks = 22` y `maximum_blocks = 22` (de 640 muestras cada uno) equivalen a **352 ms** a 40 kHz, pero a **20 kHz** (obligatorio en `extreme_adc8` 2,5 MS/s) suben a **704 ms** de buffer antes de drenar, aumentando el retardo audible al sintonizar o cambiar ganancia/filtro.
* **Acción:** Evaluar parametrizar `minimum_blocks` / `maximum_blocks` según `rate` (por ejemplo, ~11–12 bloques a 20 kHz para mantener ~350–380 ms de colchón).

### 2.5. Conflicto PyQt6 / PySide6 en ejecución conjunta de `tests/v21/`
* **Problema:** En el entorno conda coexisten `PyQt6` y `PySide6`. Al correr todo `tests/v21/` en un único proceso de `unittest`, macOS termina con segfault (`exit code 139`) al descargar Qt por clases `QDarwin*PermissionHandler` duplicadas.
* **Acción:** Documentar la ejecución por proceso separado o aislar el entorno de tests con `PySide6` únicamente.

---

## 3. Oportunidades de Eficiencia y Rendimiento

### 3.1. Relay C: unificar envío por lote contiguo (`scope_send_batch`) y throttle de `accept()`
* **Archivo:** [`arduino/v21/relay/unoq_config_stream.c`](arduino/v21/relay/unoq_config_stream.c#L164-L195).
* **Oportunidad:**
  1. Actualmente `scope_send_batch` (que envía los 2 frames = 1984 B en 1 solo `send()` cuando la cola está vacía) está limitado a `8/64..67`, `10/108..112`, `12/132..142` y `14/156`. Otros perfiles de alta tasa como **`8/72` (2,222 MS/s)** y **`8/80` (2,000 MS/s)** siguen yendo por el bucle de dos llamadas `scope_send_frame` por lote.
  2. El throttle de `accept()` cada 32 lotes (`scope_throttle`) solo aplica a `8/64..67`, pero no a `10/108..112`, `12/132..142` ni `14/156`.
* **Ganancia esperada:** Reducción a la mitad de las syscalls `send()` en `8/72` y `8/80`, y menor jitter por `accept()` en los candidatos de 10/12/14 bits.

### 3.2. Host DSP: evitar cálculo por bloque de `i0`/`sinc` y copias en `AudioResampler`
* **Archivo:** [`monitor/v21/radio/stream.py`](monitor/v21/radio/stream.py#L34-L74).
* **Oportunidad:**
  * En cada bloque, `AudioResampler.process` hace `self.buffer = np.concatenate((self.buffer, values))`.
  * Cuando `input_rate / output_rate` no tiene fracción exacta dentro de `limit_denominator(4096)` (frecuente en tasas como `2,424 MHz -> 37,878 Hz -> 40 kHz`), entra en la rama que recalcula `self._weights(...)` (`np.i0`, `np.sinc`) para cada muestra de salida y copia una matriz `N_out × 128` desde `sliding_window_view`.
* **Ganancia esperada:** Precalcular una tabla polifásica de fases fijas (p. ej. 256 o 512 fases) o un ring buffer elimina el cálculo trigonométrico/Bessel por bloque y reduce significativamente la CPU en el hilo de procesamiento de radio.

### 3.3. GUI: cachear máscaras de frecuencia en `RadioLedSpectrum`
* **Archivo:** [`monitor/v21/radio/led_spectrum.py`](monitor/v21/radio/led_spectrum.py#L51-L61).
* **Oportunidad:** Cada 75 ms recalcula `np.fft.rfftfreq(2048, 1/self.rate)`, los bordes logarítmicos `edges` y las 10 máscaras booleanas dentro de un `for i in range(10)`.
* **Ganancia esperada:** Precalcular/cachear las 10 máscaras (o pares de índices `slice(lo, hi)`) por `self.rate` evita trabajo repetido en el hilo de UI.

### 3.4. Explorar tasas superiores en 10, 12 y 14 bits (con opción `RADIO/A0` sólo a 20 kHz)
* **Situación actual (topes vigentes en `native_profiles.json` y `high_rate_profile.h`):**
  * **10 bits (CH1, 5568 pares):** máximo calificado `112 ticks` (1,428 MS/s, cola 16). En `high_rate_profile.h` ya figuran `110 ticks` (1,454 MS/s) y `108 ticks` (1,481 MS/s) como candidatos internos.
  * **12 bits (CH1, 7488 pares):** máximo calificado `136 ticks` (1,176 MS/s, cola 16). En `high_rate_profile.h` ya figura `132 ticks` (1,212 MS/s).
  * **14 bits (CH1, 5952 pares):** máximo calificado `156 ticks` (1,025 MS/s, cola 16).
* **Propuesta:**
  * Evaluar el siguiente escalón de ticks hacia abajo en **10, 12 y 14 bits** replicando la estrategia aplicada en `extreme_adc8` (8 bits / 64 ticks / 2,5 MS/s):
    1. En los perfiles límite donde `RADIO/A0` a 40 kHz agote el margen, **restringir `RADIO/A0` únicamente a 20 kHz** (reduce a la mitad el caudal de bloques PCM12 por SPI/TCP y la carga de CPU del relay/MCU).
    2. Extender el throttle de `accept()` del relay (`unoq_config_stream.c`) a los candidatos rápidos de 10/12/14 bits (hoy solo cubre 8 bits `64..67`).
    3. Si hace falta absorber más jitter en 10/12/14 bits, `HighSingleSamples` en `acquisition_storage.h` usa 16 slots (~262 KiB) mientras SRAM3 tiene 512 KiB (margen disponible en la unión respecto a `40 * 3584` = ~286 KiB, e incluso ampliable si se reacomoda la unión sin tocar `DualMemory`).

---

## 4. Deuda Técnica y Mantenibilidad

1. **Duplicación de predicados de perfiles en C:** Las listas de `(bits, period, node_pairs)` están repetidas manualmente en `sketch/high_rate_profile.h`, `relay/high_rate_profile.h`, `sketch.ino` y `unoq_config_stream.c`. Centralizarlas en helpers inline en `high_rate_profile.h` evitará desincronizaciones como la de `ticks = 65`.
2. **Monolito `monitor/v21/app.py`:** Supera las **7.500 líneas (417 KB)** mezclando UI, render, lógica de radio, sesiones y diagnóstico en `SerialMonitorWindow`. Conviene extraer nuevos componentes a módulos dedicados.
3. **Limpieza de working tree (`git status`):** Hay archivos de logs eliminados en `diagnosticos/` y 38 archivos modificados en V21 sin commit; conviene ordenar o hacer commit de control antes de iniciar nuevas campañas en placa.

---

## 5. Orden Sugerido de Trabajo para Codex

1. **Higiene y coherencia rápida (bajo riesgo):**
   * Resolver `ticks = 65` (alinear o retirar), actualizar tooltips a 40 slots en `app.py` y limpiar tuplas de 16 slots en `unoq_acquisition.py`.
2. **Eficiencia en Relay C (`arduino/v21/relay/`):**
   * Centralizar predicados en `high_rate_profile.h` y extender `scope_send_batch` a `8/72` y `8/80` (y throttle de `accept()` a 10/12/14 bits rápidos).
3. **Eficiencia en DSP/UI (`monitor/v21/`):**
   * Tabla polifásica precalculada en `AudioResampler` y caché de bandas por `rate` en `RadioLedSpectrum`.
   * Ajustar `minimum_blocks`/`maximum_blocks` de `RadioDacSource` cuando `rate == 20000`.
4. **Validación en placa (solo cuando toque campaña):**
   * Compilar/validar en UNO Q el par actualizado y regenerar `manifest.json` + `installed_pair.json` si cambia cualquier binario.
