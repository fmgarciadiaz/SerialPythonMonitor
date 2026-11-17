# Arduscopio Q · V21

Pareja instalada: Scope V21 (`scope-v21-main-1`) y relay `serialmonitor-usb-stream-v21`. Ejecutar `python -m monitor.v21 --gui` con Python 3.13.

El 16/11 se verificaron dos ciclos de conexión, adquisición ADC14 dual a 40 kS/s y desconexión. Informe: `diagnosticos/resultados_v21/normal_reconnect_20261116/report.json`. Esto no califica todavía todos los modos ni tasas. Preparar y Restablecer Q recargan la misma pareja V21 instalada, verifican identidad y fuentes, y comprueban diez segundos de adquisición en perfil seguro. No actualizan el firmware a fuentes nuevas sin validación. La prueba física de recuperación está en `diagnosticos/resultados_v21/recovery_20261116.json`.
