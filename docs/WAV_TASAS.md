# WAV en V21 · grabar y reproducir

Desde **Grabación**, CSV guarda muestras numéricas de los canales. WAV usa
las tasas admitidas por el monitor. El selector informa si la combinación
actual está habilitada. Entre las tasas de grabación admitidas hay tasas
comunes hasta 40 kHz y perfiles ADC16 de 44,1, 48 y aproximadamente 76,226 kHz.

Desde **Generador → WAV**, elegí un archivo y la tasa de salida admitida en el
panel. El monitor prepara el audio y los bloques PCM se envían al DAC por el
relay. Para iniciar la reproducción, la adquisición debe estar a **100 kS/s
o menos**. La tasa de adquisición, la tasa del archivo y la tasa de A0 se
configuran por separado.

[Guía de uso](GUIA_FUNCIONES.md#wav) · [Reproductor](../monitor/v21/audio/wav_source.py) ·
[Transporte](TRANSPORTE_TECNICO.md).
