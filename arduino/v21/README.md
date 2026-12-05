# Scope V21 · firmware y relay del UNO Q

Scope V21 es la pareja del [monitor](../../monitor/v21/README.md). El perfil
usa `arduino:zephyr:unoq` con Arduino Zephyr 1.1.0. La app de App Lab se llama
**Scope V21** y el relay corre en el contenedor `serialmonitor-usb-stream-v21`.

| Componente | Fuente |
|---|---|
| App Python de App Lab | [oscilloscope/python/main.py](oscilloscope/python/main.py) |
| MCU STM32 | [sketch.ino](oscilloscope/sketch/sketch.ino) y los encabezados del [sketch](oscilloscope/sketch/) |
| Relay Linux | [unoq_config_stream.c](relay/unoq_config_stream.c) y sus [encabezados](relay/) |
| Perfil de compilación | [sketch.yaml](oscilloscope/sketch/sketch.yaml) |
| Identidad y BSP | [manifiesto](manifest.json) y [contrato de placa](unoq.json) |

El MCU toma CH1 y CH2 con disparo temporizado y DMA. El mismo MCU gobierna el
DAC de A0. El relay atiende READY y SPI, valida los lotes SCP1 y expone
el flujo al monitor por TCP a través de USB/ADB. La cola SRAM3 admite 40
nodos en perfiles SPI40. Otras geometrías usan 16 o 4 según el perfil.
La cola del DAC usa 22 slots y acepta bloques PCM de 480 muestras o PCM12
empaquetado de hasta 640 muestras.

**Preparar Q** instala la app y el relay desde el [ZIP emparejado](../../scope-v21-install.zip).
Primero reproduce el binario del ZIP y verifica el BSP auditado. **Conectar**
comprueba la pareja activa y abre la adquisición. **Restablecer Q** recarga la
misma pareja y verifica un perfil seguro.

[Cableado y memoria](../../docs/UNO_Q_TECNICO.md) ·
[Transporte](../../docs/TRANSPORTE_TECNICO.md) ·
[Revisión de lanzamiento](../../docs/V21_REVISION_LANZAMIENTO.md).
