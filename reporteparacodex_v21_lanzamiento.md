# Reporte Técnico para Codex · Rumbo al Lanzamiento de Arduscopio Q V21 (05/12/2026)

> **REGLA DE AISLAMIENTO:** V17, V18 y V19 están archivadas en `historico/`. **V20 es la pareja estable y no debe modificarse.** Todo el trabajo va en `arduino/v21/`, `monitor/v21/` y `tests/v21/`.

---

## 1. Estado Actual Verificado (05/12/2026)

* **Pruebas automáticas:** `python -m monitor.v21 --self-test` pasó al **100 %** hoy en procesos aislados por módulo (~54 s total).
* **Reorganización modular lograda:** `monitor/v21/` ya separa limpiamente `analysis/`, `audio/`, `dsp/`, `io/`, `q_support/`, `radio/`, `receiver/`, `scope/`, `synth/` y `ui/`, con `monitor/v21/__main__.py` como entrypoint claro (`--gui`, `--self-test`).
* **Instalador integrado:** `scope-v21-install.zip` verificado íntegro (`firmware 04f580332625`, `relay 28d867e0d654`) junto con `q_support/initial_package.py`, `q_support/service.py` y `q_support/recovery.py`.
* **Licencia y documentación:** `LICENSE.md`, `licencias/TERCEROS.md` y `README.md` (landing con GIFs, guías y arquitectura) ya están listos.
* **Synth Piano Virtual:** mejorado con martillo sensible a velocidad/histéresis, golpe mecánico por registro, *damper thump* al soltar, estiramiento Railsback, micro-unísonos por tecla y tabla armónica por convolución FFT de IR densa de 45 ms (`0,30 ms/bloque`), con latencia reducida (`minimum_blocks = 8` en piano puro a 40 kHz).

---

## 2. Puntos Críticos y Bugs para el Lanzamiento

### 2.1. Descubrimiento multiplataforma de `adb` (macOS vs Linux/Windows)
* **Archivos:** `monitor/v21/receiver/unoq_usb.py` (`adb_path()`) y `monitor/v21/q_support/board.py`.
* **Problema:** Hoy solo buscan `UNOQ_ADB`, `shutil.which('adb')` o `~/Library/Arduino15/packages/arduino/tools/adb/*/adb` (ruta exclusiva de macOS).
* **Impacto en lanzamiento:** Si un usuario instala Arduscopio Q en **Linux** (`~/.arduino15/packages/arduino/tools/adb/*/adb`) o **Windows** (`%LOCALAPPDATA%/Arduino15/packages/arduino/tools/adb/*/adb.exe`), el programa no detectará `adb` aunque tenga Arduino IDE / App Lab instalado.
* **Acción:** Extender `adb_path()` y `Board` para buscar las rutas estándar de Arduino15 en Linux y Windows (y `adb.exe` en Windows).

### 2.2. Escritura de logs/sesiones en carpeta del repositorio (`ROOT / 'diagnosticos/...'`)
* **Archivos:** `monitor/v21/app.py`, `monitor/v21/io/receiver_lifecycle.py` (`SESSION_DIR`), `monitor/v21/q_support/prepare.py`.
* **Problema:** Las sesiones, trazas de autoload y reportes de fallo se escriben dentro del árbol del código fuente (`diagnosticos/resultados_v21/`).
* **Impacto en lanzamiento:** Si el usuario instala la app vía `pip`, paquete macOS/Windows o en un directorio sin permisos de escritura (ej. `/Applications` o `/usr/local`), fallará o ensuciará la instalación.
* **Acción:** Usar un directorio de datos de usuario por defecto (ej. `QStandardPaths.AppDataLocation` o `~/.arduscopio_q`, sobreescribible con `ARDUSCOPIO_DATA_DIR`), manteniendo `diagnosticos/` solo si el repo es escribible en modo desarrollo.

### 2.3. Empaquetado estándar (`pyproject.toml`) y verificación de entorno
* **Problema:** Todavía no hay `pyproject.toml` ni `setup.py` con dependencias y entry point (`arduscopio-q = monitor.v21.__main__:main`). Además, si falta `numba` o `python-rtmidi` o si conviven `PyQt6` y `PySide6`, el usuario no tiene un diagnóstico amigable al abrir.
* **Acción:**
  1. Agregar `pyproject.toml` en la raíz (declarando `monitor/v21/requirements.txt` y script CLI/GUI).
  2. Al iniciar `--gui`, validar dependencias críticas y mostrar un diálogo claro si falta algún paquete o driver.

### 2.4. Estado de working tree y contrato `wav_queue.h`
* **Working tree:** Hay ~22 archivos modificados/nuevos en `git status` sin commit (incluyendo `installed_pair.json`, `sketch.yaml`, `scope-v21-install.zip` y el módulo `filter_equalizer.py`). Conviene cerrar commit/tag limpio antes de empaquetar release.
* **Nota técnica `Synth`:** `arduino/v21/oscilloscope/sketch/wav_queue.h:21` exige `used >= 4` en `ready()` para aceptar `PLAY` (`reason = 2` / `BUSY` si se manda con 3). Mantener `minimum_blocks >= 4` (actualmente `5` a 20 kHz y `8` en piano puro a 40 kHz).

---

## 3. Mejoras de Eficiencia Pendientes

1. **Relay C (`arduino/v21/relay/unoq_config_stream.c`):**
   * Extender `scope_send_batch()` (1 solo `send()` de 1984 B por lote en lugar de 2 `send()` de 992 B) también a **`8/72` (2,222 MS/s)** y **`8/80` (2,000 MS/s)**.
   * Extender el throttle de `accept()` (cada 32 lotes) a los candidatos rápidos de 10, 12 y 14 bits.
   * Centralizar los predicados de tasas rápidas entre `sketch/high_rate_profile.h`, `relay/high_rate_profile.h`, `sketch.ino` y `unoq_config_stream.c` para evitar divergencias.
2. **DSP de Radio (`monitor/v21/radio/`):**
   * Precalcular una tabla polifásica fija en `AudioResampler` cuando el cociente `input_rate / output_rate` no cierra en `Fraction.limit_denominator(4096)` (evita recalcular `np.i0`/`np.sinc` por bloque).
   * Cachear las 10 máscaras de bandas de frecuencia en `RadioLedSpectrum` por `(rate, 2048)` en lugar de recomputar `rfftfreq` y máscaras cada 75 ms.
3. **Mantenibilidad de `monitor/v21/app.py`:**
   * `app.py` sigue concentrando ~7.500 líneas. Ir moviendo acciones de exportación, diálogo de preparación Q y preferencias a submódulos dedicados reduce riesgo de regresiones antes del lanzamiento.

---

## 4. Sugerencias Funcionales de Alto Valor para el Lanzamiento

1. **Modo Demo / Simulador Offline (sin UNO Q conectado):**
   * Permitir abrir la GUI y probar **V(t)**, **FFT**, **Heatmap**, **Bode** y **Synth** con señales sintéticas locales (senoidal, cuadrada, barrido, ruido o FM) sin requerir la placa física conectada. Clave para que nuevos usuarios, docentes o evaluadores prueben el programa apenas lo descargan.
2. **Asistente guiado de Primer Uso (`Preparar Q`):**
   * Flujo paso a paso claro en la barra/diálogo ("1. Conectar UNO Q por USB → 2. Instalar/Verificar Scope V21 → 3. Conectar") con indicador de progreso real durante la compilación de Zephyr (~45–60 s) para que el usuario no piense que la app se colgó.
3. **Exportación directa en 1 clic (PNG / CSV):**
   * Botón para exportar la captura visible de V(t) o el espectro FFT a CSV o imagen PNG limpia (muy útil en laboratorio, informes y docencia).
4. **Persistencia de preferencias (`QSettings`):**
   * Recordar entre sesiones: tasa/bits preferidos, modo de render (GPU/CPU), unidades/cursores, ganancia/banda de Radio y último preset del Synth.
5. **Salida de audio local opcional para el Synth (baja latencia en PC):**
   * Ofrecer un selector "Salida Synth: Pin A0 (UNO Q) / Audio de PC" (usando `sounddevice` o `QAudioSink`) para tocar el Piano Virtual con **< 15 ms de latencia** desde teclado MIDI cuando no se necesita la salida analógica física por A0.

---

## 5. Checklist Corto Pre-Release

- [ ] Hacer `adb_path()` / `Board` compatible con macOS, Linux y Windows.
- [ ] Mover escritura de `diagnosticos/` y sesiones en ejecución de usuario a `AppData` / `~/.arduscopio_q` con fallback al repo.
- [ ] Agregar `pyproject.toml` con dependencias y entrypoint `arduscopio-q`.
- [ ] Aplicar eficiencia de `scope_send_batch` en `8/72` y `8/80` + caché de bandas en `RadioLedSpectrum`.
- [ ] Evaluar **Modo Demo Offline** y **Asistente de Primer Uso** para usuarios nuevos.
- [ ] Limpiar `git status` y generar tag de release tras verificar `python -m monitor.v21 --self-test` y smoke físico en UNO Q.
