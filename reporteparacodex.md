# Estado Real V20 y Análisis Técnico de Eficiencia (12/11/2026)

> **REGLA DE AISLAMIENTO:** V17, V18 y V19 están congeladas y protegidas. Todo el desarrollo sigue acotado a `arduino/v20/` y `monitor/v20/`.

---

## 1. Balance de lo Logrado por Codex en V20 (al 12/11/2026)

Revisando el repositorio al 12 de noviembre de 2026, Codex ha avanzado de forma sobresaliente:

1. **Tasa de 2,222 MSPS (72 ticks @ 160 MHz) Incorporada e Instalada:**
   - La pareja activa en el UNO Q (`Scope V20`) tiene incorporada la tasa `2,22 MHz · CH1 · EXPERIMENTAL`.
   - Adquisición continua RF + RADIO/A0 40 kHz validada en corridas largas de 120 s sin pérdidas (`rate22_installed_poll40_long_20261112`), gracias al ajuste de consulta a 40 ms.
   - Pasan 107 pruebas unitarias y de integración.
2. **Campañas Superiores Privadas con Margen ~15% Validadas:**
   - **10 bits @ 1,538 MSPS (104 ticks):** 60 s sostenido sin pérdidas, cola 2/4, margen 15,8% (92 millones de muestras).
   - **12 bits @ 1,194 MSPS (134 ticks):** 60 s sostenido sin pérdidas, cola 2/4, margen 15,2% (71 millones de muestras).
   - **14 bits @ 1,081 MSPS (148 ticks):** 60 s sostenido sin pérdidas, cola 2/4, margen 15,8% (64 millones de muestras).
3. **Eficiencia en Host y GUI (`monitor/v20`):**
   - **`temporal_raster.py` (V(t) denso):** Reducción de puntos previa al render. En 2 millones de puntos sobre ventana de 1000 px, el tiempo de preparación bajó de **536,4 ms a 48,1 ms** (un 91% de reducción de tiempo de CPU).
   - **`native_unpack.py`:** Desempaquetado con offsets cacheados en uint32. ADC8 bajó de 14,29 a 11,39 µs/trama; ADC12 bajó de 32,16 a 21,08 µs/trama.
   - **`collectTickGate`:** Sondeo de colas en ráfaga acotado a 1 ms, reduciendo la carga de 56,60 a 17,35 µs/trama.

---

## 2. El Cuello de Botella Actual: La Barrera de los 2,388 MSPS (67 ticks)

Los ensayos del 12/11 muestran con precisión quirúrgica dónde está el muro:

* **A 2,388 MSPS (8 bits, 67 ticks):**
  - **Solo RF (sin audio):** PASS durante 120 s continuos (286,5 millones de muestras, `adc8_2388_long_20261107`), cola 10/16, slack 2.788 ticks.
  - **Con RADIO/A0 a 40 kHz:** **FAIL** (satura cola 16/16, produce `dropped = 1`, margen observado negativo de −3,15%).
* **Perfilado instrumental del Relay (27.396 lotes analizados):**
  - Setup READY: **130,6 µs**
  - Transferencia SPI (`ioctl`): **483,9 µs**
  - Verificación de integridad: **7,0 µs**
  - TCP / PING / otros: **~109,3 µs**
  - **Tiempo por lote completo:** **730,8 µs**.
  - **El problema matemático:** Como cada nodo de 3488 muestras requiere 2 lotes SPI, el tiempo de atención de 1 nodo es $2 \times 730,8\ \mu\text{s} = 1.461,6\ \mu\text{s}$.
  - A 2,388 MSPS, el hardware llena un nodo en:
    $$\frac{3488}{2.388.059} = 1.460,6\ \mu\text{s}$$
  - **El balance es matemáticamente negativo:** $1.460,6\ \mu\text{s} - 1.461,6\ \mu\text{s} = -1,0\ \mu\text{s}$. En cuanto Linux atiende el audio o la GUI, la cola de 16 slots amortigua temporalmente pero termina desbordando con `dropped = 1`.

---

## 3. Estrategias Clave para Destrabar 2,388+ MSPS y Maximizar FPS

### A. Para la Frecuencia de Muestreo (MCU y Relay en Linux)

1. **Lotes SPI de Tamaño Doble (Ahorro de Context Switch en Linux):**
   - Actualmente cada nodo de 3488 muestras se divide en 2 llamadas a `ioctl(SPI_IOC_MESSAGE)`.
   - Cada llamada a `ioctl` en el kernel de Linux ARM64 cuesta ~120–150 µs solo en cambio de espacio de usuario a kernel y preparación de buffers DMA de SPI.
   - **Solución:** Como el MCU ahora tiene **167 KB libres en SRAM1 y 400 KB en SRAM3**, podemos reconfigurar la transferencia SPI para transferir el nodo entero de **3488 muestras en 1 sola transferencia SPI** (o agrupar a bloques de 4096 bytes).
   - **Ganancia:** Se elimina 1 `ioctl` completo por nodo. El tiempo de atención por nodo cae de **1.461 µs a ~1.200 µs**, generando un margen holgado de **~18% libre** a 2,388 MSPS (suficiente para que RADIO/A0 no desborde jamás).

2. **Evitar Sobreescritura / Conversión uint16 -> uint8 (Zero-Copy Packing):**
   - Consolidar el experimento `packed8_queue`: que el ADC/DMA o el productor almacene directamente los bytes sin remezclar en el pipeline, para que el DMA de SPI envíe memoria contigua sin saltos.

3. **Afinidad de CPU para el Relay en Linux:**
   - El contenedor del relay corre en el procesador multinúcleo del UNO Q. Si el scheduler migra el hilo del relay entre núcleos mientras corre la demodulación de audio de A0, se pierden caches L1/L2.
   - Fijar afinidad del hilo SPI (`pthread_setaffinity_np` o `taskset`) a un core exclusivo no compartido con el audio de App Lab.

---

### B. Para los FPS de Visualización en el Monitor Python (`monitor/v20`)

La optimización de `temporal_raster.py` logró bajar de 536 ms a 48 ms (alcanzando ~20 FPS). Para dar el salto a **60–120 FPS fluidos**:

1. **Aceleración por GPU en PyQtGraph (`useOpenGL=True`):**
   - En `monitor/v20/app.py` o en la inicialización de vistas gráficas:
     ```python
     import pyqtgraph as pg
     pg.setConfigOptions(useOpenGL=True, antialias=False)
     ```
   - Al usar OpenGL, los 3.000 puntos que emite `temporal_raster` se rasterizan en $< 0.5\text{ ms}$ en la placa gráfica en lugar de dibujarse mediante `QPainter` por software en la CPU del host.
2. **Desacople con VSync (QTimer a 60 Hz / 16 ms):**
   - No forzar repintados desde el callback del socket de red (`on_packet`).
   - El socket solo actualiza el puntero de escritura del buffer circular.
   - Un `QTimer` a 16 ms (60 FPS) toma una instantánea del buffer y redibuja a cadencia constante, impidiendo que una ráfaga de red freezee la interfaz de usuario.
3. **NumPy Vectorized Zero-Copy:**
   - Mantener el desempaquetado de tramas mapeando directamente el array (`np.frombuffer`) sin instanciar objetos Python intermedios por cada muestra.

---

## 4. Próxima Acción Recomendada para Codex

El camino más directo y seguro para que **2,388 MSPS pase con RADIO/A0 al 100%** es:
1. Unificar las dos transferencias SPI de 1984 bytes en **una sola transferencia grande por nodo** (aprovechando la SRAM3 ya disponible).
2. Probar con `tools/trial_higher_rates_v20.py --bits 8 --ticks 67 --radio --hold-seconds 120`.
3. Activar `useOpenGL=True` en la GUI para llevar el render de 48 ms a $< 5\text{ ms}$ por cuadro (60+ FPS estables).
