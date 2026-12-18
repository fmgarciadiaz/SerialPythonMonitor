# Perfiles de adquisición · V21

[Capacidades](CAPACIDADES.md) · [Controles](GUIA_FUNCIONES.md#vt)

Elegí resolución y tasa en **Adquisición**. El selector filtra los perfiles por
resolución, destino y modo de salida. **Mostrar todas las tasas**, en el menú
del selector, muestra perfiles adicionales admitidos en la configuración.
**CH1** significa adquisición solo en A2. En dual, la tasa indicada es por canal.

| Resolución | Máximo CH1 del catálogo | Máximo dual por canal |
|---|---:|---:|
| 8 bits | 2.500.000 S/s | 800.000 S/s |
| 10 bits | 1.428.571 S/s | 640.000 S/s |
| 12 bits | 1.176.470 S/s | 540.540 S/s |
| 14 bits | 1.025.641 S/s | 434.782 S/s |
| 16 bits | 150.943 S/s | 76.226 S/s |

Las tasas de la tabla corresponden al catálogo SPI. A 2,50 MS/s, RADIO
usa A0 a 20 kHz. Se observó un cierre intermitente a esa tasa.
Los perfiles UART/R4 admiten tasas menores.

Los cuatro máximos duales de 8 a 14 bits usan SPI a 38 MHz y una cola
de 16 bloques. Se pueden elegir desde **Adquisición**. Para 14 bits,
el ensayo con RADIO por A0 a 40 kHz incluyó un corte intermitente y
una repetición de 73 s que completó PLAY y STOP.
[Resultados de los ensayos](V21_MARGEN_ACTUAL.md#tasas-duales-altas-con-radio-hacia-a0).

Con **Scan US**, las tasas duales nuevas usan dos perfiles auxiliares con la
misma resolución, dos canales y SPI a 38 MHz. Después del escaneo se
restaura la tasa seleccionada. Los auxiliares nuevos se usan internamente.

| Resolución | Tasa seleccionada | Tasas auxiliares por canal |
| --- | ---: | --- |
| 8 bits | 800.000 S/s | 714.285 y 632.411 S/s |
| 10 bits | 640.000 S/s | 588.235 y 519.480 S/s |
| 12 bits | 540.540 S/s | 500.000 y 437.158 S/s |
| 14 bits | 434.782 S/s | 408.163 y 363.636 S/s |

El **período entre muestras** es la inversa de la tasa. El **tiempo de
adquisición** indica cuánto tiempo se conecta la entrada al ADC durante una
subconversión. Ese segundo valor ayuda a evaluar el asentamiento con una
fuente de impedancia dada. La resolución seleccionada y el sobremuestreo no
garantizan por sí solos una precisión analógica determinada.

[Catálogo](../monitor/v21/receiver/rate_catalog.json) ·
[Geometrías y ciclos](../monitor/v21/receiver/native_profiles.json) ·
[Pruebas y límites](V21_REVISION_LANZAMIENTO.md).
