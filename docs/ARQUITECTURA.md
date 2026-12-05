# Arquitectura de Arduscopio Q V21

[Presentación](../README.md) · [Índice técnico](README.md)

```mermaid
flowchart LR
    IN["A2 / CH1 · A3 / CH2"] --> MCU["STM32: ADC, temporizadores y DMA"]
    MCU --> OUT["A0: DAC"]
    MCU <-->|"SPI + READY"| RELAY["Linux del UNO Q: relay"]
    RELAY <-->|"TCP por USB / ADB"| RX["PC: receptor en proceso separado"]
    RX <-->|"Muestras, comandos y audio"| UI["PC: monitor, análisis, DSP y generador"]
```

## STM32 · adquirir y generar

Scope programa el ADC y los temporizadores y mueve muestras mediante DMA. La
cola en SRAM3 desacopla la adquisición del envío. El firmware entrega índices,
marcas de tiempo y contadores de continuidad. Controla la salida A0, tanto para
formas de onda locales como para audio en bloques. [MCU, pines y mapa RAM](UNO_Q_TECNICO.md).

## Linux del Q · enlazar

El relay vive en un contenedor separado de la app Python de Scope. Usa READY para
sincronizar SPI, valida los lotes y entrega las tramas por un socket TCP. Devuelve
al MCU cambios de ADC, controles del generador y bloques PCM. [Transporte y protocolo](TRANSPORTE_TECNICO.md).

## Computadora · mostrar, analizar y producir audio

El receptor valida cada trama antes de entregar muestras al monitor. La GUI
mantiene el historial y dibuja V(t), FFT y Heatmap. Bode mide la respuesta con
estímulos generados por A0. RADIO demodula CH1, Filtro procesa la entrada elegida
y Synth produce audio en el host. Cuando se usa A0, el relay devuelve al DAC el
audio de RADIO, WAV o Synth. [Módulos del monitor](MONITOR_TECNICO.md).

## Preparación y recuperación

**Preparar Q** instala el ZIP verificado cuando la pareja está ausente.
**Conectar** revisa la identidad instalada y abre una sesión de adquisición.
**Restablecer Q** recarga la misma pareja y comprueba un perfil seguro.
[Instalación](../README.md#cómo-instalar) · [Pruebas y límites](V21_REVISION_LANZAMIENTO.md).
