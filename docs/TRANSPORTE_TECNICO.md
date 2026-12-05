# Transporte de V21 · SPI, relay y USB

[Arquitectura](ARQUITECTURA.md) · [Receptor](../monitor/v21/receiver/README.md)

1. El STM32 anuncia con READY que puede intercambiar un lote por SPI.
2. El [relay C](../arduino/v21/relay/unoq_config_stream.c) recibe las tramas y comprueba CRC, secuencia y continuidad antes de publicarlas por TCP.
3. El monitor abre el puerto del relay a través de un túnel USB/ADB. Comprueba la identidad de Scope y del relay y valida el flujo en su [receptor](../monitor/v21/receiver/).
4. Por el mismo enlace se confirman los cambios de adquisición, llegan los comandos de generación y se transfieren los bloques de audio para A0.

El protocolo usa tramas SCP1 de 992 bytes. La transferencia SPI puede agrupar
dos tramas. La selección del perfil determina reloj SPI, empaquetado de
muestras, geometría de nodos y límites de cola. Los cambios de configuración
se confirman y delimitan una época de adquisición.

SPI por USB es el recorrido normal del UNO Q. Las rutas UART/R4 del monitor
tienen un catálogo limitado y requieren el puente correspondiente. El
[archivo de perfiles](../monitor/v21/receiver/native_profiles.json) y el
[contrato de placa](../arduino/v21/unoq.json) describen la pareja actual.

[Ensayos de transporte y margen](V21_MARGEN_ACTUAL.md).
