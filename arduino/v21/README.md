# Scope V21 — pareja de desarrollo

Clon de `arduino/v20` para desarrollo independiente. Fuentes: `oscilloscope/` (app y firmware) y `relay/` (relay Linux); protocolo y puerto heredados. Identificadores: Scope V21, `scope-v21` y `serialmonitor-usb-stream-v21`.

La pareja V21 está compilada e instalada con recibo propio, fuentes verificadas y pruebas físicas cortas de adquisición y audio. El recibo de V20 no acredita V21. V20 permanece intacta como respaldo estable. El manifiesto registra SHA-256 de las fuentes; las pruebas y sus límites están en [el estado de margen](../../docs/V21_MARGEN_ACTUAL.md).


### Audio experimental V21

El firmware acepta PCM12 empaquetado (marcador 1, hasta 640 muestras) y bloques
anteriores de 480 muestras (marcador 0). Ambos se publican en slots DAC de 640
muestras, con 22 slots y descriptores de longitud real. La búsqueda directa del
slot mantiene las comprobaciones de dirección, alineación y bytes pendientes.
La cola de adquisición usa 40 slots en perfiles SPI40 y 4 en los demás; monitor y
relay usan los mismos límites. No equivale a una garantía de holgura sostenida.

En ADC8 CH1/67ticks (2,388MS/s), el empaquetador recibe sus buffers libres
después de activar SPI/READY, para trabajar mientras transmite el DMA. El nodo
ADC completo sigue retenido hasta EOT; protocolo, CRC y contador de margen no
cambian. Los demás perfiles conservan la devolución anterior.

Las optimizaciones de empaquetado SPI y lotes del relay también se aplican a
ADC8 CH1/66ticks (2,424MS/s). Se validaron pruebas cortas RADIO/WAV/Synth;
la holgura sostenida sigue pendiente. Ver docs/V21_MARGEN_ACTUAL.md.

V21 incorpora experimentalmente ADC10 CH1 a1,429MS/s y ADC14 CH1 a1,026MS/s,
con cola16 y relay por lotes. Ensayos cortos de RADIO, WAV, Synth y Scan US
pasaron; la precisión analógica y la estabilidad sostenida siguen pendientes.

### Rampa A0

La pareja V21 usa una rampa de 16 ms por TIM6 y DMA a 40 kHz. En CH2 se
midieron 9,40 ms de subida y 9,93 ms de bajada entre los umbrales del 10 %
y el 90 %. La componente de 2 kHz de la transición bajó aproximadamente
35 dB al subir y 37 dB al bajar. Queda pendiente la prueba de escucha.
