# Arduscopio Q V21 · capacidades

[Presentación](../README.md) · [Guía de funciones](GUIA_FUNCIONES.md)

- **Entradas.** A2/CH1 y A3/CH2, rango nominal de 0 a 3,3 V. Hay perfiles de uno y dos canales con resoluciones seleccionables de 8 a 16 bits. [Tasas, ciclos y condiciones](CONFIGURACION_ADQUISICION.md).
- **Análisis.** V(t), FFT, Heatmap y Bode. La vista temporal ofrece trigger y captura SINGLE. Los cursores se ajustan a cada vista.
- **Generador.** A0 usa un DAC de 12 bits. Ofrece ondas periódicas, pulso, Sweep y Chirp. El límite de frecuencia depende de la forma de onda. [Controles del generador](GUIA_FUNCIONES.md#generador).
- **Audio.** Grabación CSV/WAV, reproducción WAV, sintetizador con MIDI y radio AM con salida por A0. [WAV](WAV_TASAS.md) · [Synth](SYNTH.md) · [Radio](GUIA_FUNCIONES.md#radio).
- **Filtro.** Fuentes CH1, CH2 y RADIO, filtros de corte o rechazo y ecualizador de seis bandas. [Uso de Filtro](GUIA_FUNCIONES.md#filter).

Las tasas del selector, el ancho de banda analógico y la precisión efectiva
son parámetros distintos. [Evidencia física y límites](V21_REVISION_LANZAMIENTO.md).
