# Arduscopio Q · herramientas de V21

Los comandos se ejecutan desde la raíz del repositorio con Python 3.13.
Para el uso normal abrí `python monitor/v21/app.py` y usá **Preparar Q**,
**Conectar** o **Restablecer Q** en la interfaz.

| Uso | Comando o entrada |
|---|---|
| Pruebas locales | `python -m monitor.v21 --self-test` |
| Preparar el Q por consola | `python -m monitor.v21.q_support.service --serial SERIAL --report RUTA.json` |
| Recuperar la pareja instalada | `python -m monitor.v21.q_support.recovery --serial SERIAL --report RUTA.json` |
| Empaquetar la pareja verificada | `python -m tools.bundle_v21 --serial SERIAL --output ZIP_NUEVO` |
| Ensayo GUI con un Q conectado | [gui_live_smoke_v21.py](gui_live_smoke_v21.py), consultar `--help` |
| Medir RADIO, A0 y transporte | [v21_radio_wire_probe.py](v21_radio_wire_probe.py), consultar `--help` |

Los ensayos de placa requieren acceso exclusivo al Q. [Instalación](../README.md#cómo-instalar) ·
[Validación](../docs/V21_REVISION_LANZAMIENTO.md) · [Histórico](../docs/historico/README.md).
