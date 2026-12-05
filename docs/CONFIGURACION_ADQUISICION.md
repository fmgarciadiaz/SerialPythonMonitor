# Perfiles de adquisición · V21

[Capacidades](CAPACIDADES.md) · [Controles](GUIA_FUNCIONES.md#vt)

Elegí resolución y tasa en **Adquisición**. El selector filtra los perfiles por
resolución, destino y modo de salida. **Mostrar todas las tasas**, en el menú
del selector, muestra perfiles adicionales admitidos en la configuración.
**CH1** significa adquisición solo en A2. En dual, la tasa indicada es por canal.

| Resolución | Máximo CH1 del catálogo | Máximo dual por canal |
|---|---:|---:|
| 8 bits | 2.500.000 S/s | 632.411 S/s |
| 10 bits | 1.428.571 S/s | 519.480 S/s |
| 12 bits | 1.176.470 S/s | 437.158 S/s |
| 14 bits | 1.025.641 S/s | 363.636 S/s |
| 16 bits | 150.943 S/s | 76.226 S/s |

Las tasas de la tabla corresponden al catálogo SPI. A 2,50 MS/s, RADIO
usa A0 a 20 kHz. Se observó un cierre intermitente a esa tasa.
Los perfiles UART/R4 admiten tasas menores.

El **período entre muestras** es la inversa de la tasa. El **tiempo de
adquisición** indica cuánto tiempo se conecta la entrada al ADC durante una
subconversión. Ese segundo valor ayuda a evaluar el asentamiento con una
fuente de impedancia dada. La resolución seleccionada y el sobremuestreo no
garantizan por sí solos una precisión analógica determinada.

[Catálogo](../monitor/v21/receiver/rate_catalog.json) ·
[Geometrías y ciclos](../monitor/v21/receiver/native_profiles.json) ·
[Pruebas y límites](V21_REVISION_LANZAMIENTO.md).
