# Receptor V21

**Conectar** comprueba los binarios de Scope V21 y el relay, abre un túnel
USB/ADB y empieza la recepción en un proceso independiente de la GUI.

| Archivo | Función |
|---|---|
| [unoq_usb.py](unoq_usb.py) | Localización de ADB y herramientas USB |
| [unoq_config_decoder.py](unoq_config_decoder.py) | CRC, orden, épocas y continuidad de muestras |
| [native_profiles.json](native_profiles.json) | Geometría, período y formato de los perfiles nativos |
| [unoq_config_receiver.py](unoq_config_receiver.py) | Órdenes, confirmaciones y recepción |
| [unoq_wav.py](unoq_wav.py) y [pcm12.py](pcm12.py) | Transporte de bloques de audio |

La preparación y recuperación se implementan en [q_support](../q_support/).
El [relay C](../../../arduino/v21/relay/) corre dentro del UNO Q.
[Protocolo y flujo](../../../docs/TRANSPORTE_TECNICO.md).
