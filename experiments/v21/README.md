# Experimentos privados de V21

Las variantes de esta carpeta se aíslan de la pareja distribuida. Para probar
una compilación en el Q se usa acceso exclusivo, se guarda el estado de partida
y se verifica la restauración después del ensayo.

- [node_prefetch](node_prefetch/README.md) contiene el constructor de candidatos
  de firmware, políticas del relay y su runner de prueba.
- [radio_resampler_benchmark.py](radio_resampler_benchmark.py) compara localmente
  el remuestreo sinc con una tabla interpolada en señales sintéticas.

[Resultados y decisiones de integración](../../docs/V21_REVISION_LANZAMIENTO.md).
