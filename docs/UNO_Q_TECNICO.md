# UNO Q · pines, firmware y memoria

[Scope V21](../arduino/v21/README.md) · [Arquitectura](ARQUITECTURA.md)

| Pin | Uso |
|---|---|
| A2 | CH1 |
| A3 | CH2 |
| A0 | DAC del generador, rango nominal de 0 a 3,3 V |
| GND | Masa común con la señal o el circuito |

Las entradas tienen rango nominal de 0 a 3,3 V. En perfiles de un canal se
adquiere A2. La frecuencia de muestreo y el tiempo de adquisición del ADC
aparecen por perfil. La impedancia de fuente influye en el asentamiento.

## MCU y SRAM3

El [sketch](../arduino/v21/oscilloscope/sketch/sketch.ino) integra el bucle SPI,
comandos y motores. [acquisition.h](../arduino/v21/oscilloscope/sketch/acquisition.h)
coordina disparo temporizado, DMA y validación de nodos. El
[DAC](../arduino/v21/oscilloscope/sketch/generator_dma.h) genera ondas y el
[motor de audio](../arduino/v21/oscilloscope/sketch/wav_dma.h) reproduce PCM.

En el BSP auditado de Zephyr 1.1.0, el mapa RAM del kernel termina en
`0x200538D0`. Los buffers de adquisición ocupan
`[0x20060000, 0x200BE060)` y SRAM termina en `0x200C0000`. El instalador
verifica la identidad de los archivos del BSP antes de cargar el sketch.

[Perfiles y tasas](CONFIGURACION_ADQUISICION.md) ·
[Evidencia de la auditoría y ensayos](V21_REVISION_LANZAMIENTO.md).
