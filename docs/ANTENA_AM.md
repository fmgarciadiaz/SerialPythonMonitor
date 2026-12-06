# Antena AM para Arduscopio Q

[Volver a RADIO](../README.md#radio--recepción-am-y-sintonía)

El montaje usa **10 m de cable de cobre** como antena y un **OPA350PA** para
amplificar la señal de RF. Una referencia de **1,65 V** centra la señal para
que el ADC pueda digitalizar la portadora y sus bandas laterales. Arduscopio Q
recupera el audio por software.

## Amplificador de antena

Esta es una **reconstrucción de trabajo** con ganancia nominal de **2×**. Los
valores de 100 kΩ de la red de ganancia quedan por confirmar en el montaje original.

| Cantidad | Componente | Uso |
| ---: | --- | --- |
| 1 | OPA350PA, DIP-8 | Amplificador operacional alimentado con 5 V |
| 2 | Resistencias de 10 kΩ | Divisor desde 3,3 V para obtener VBIAS |
| 3 | Resistencias de 100 kΩ | Una polariza la entrada y dos fijan la ganancia |
| 1 | Resistencia de 100 Ω | En serie con la salida |
| 2 | Capacitores de 100 nF | Acople de antena y filtrado de VBIAS |
| 1 | Capacitor de 10 µF | Filtrado de VBIAS |
| 1 | Cable de cobre de 10 m | Antena |

Usá una fuente de **5 V** para el operacional y una referencia de **3,3 V**
para el divisor. Compartí **GND** entre la fuente, el amplificador y el UNO Q.

```text
Referencia:
3,3 V ── 10 kΩ ──┬── 10 kΩ ── GND
                 └── VBIAS (1,65 V)
VBIAS ── 100 nF ── GND
VBIAS ──  10 µF ── GND   (+ del electrolítico a VBIAS)

OPA350PA:
Antena ── 100 nF ──┬── pin 3 (+IN)
                   └── 100 kΩ ── VBIAS

Pin 6 (OUT) ── 100 kΩ ──┬── pin 2 (−IN)
                        └── 100 kΩ ── VBIAS

Pin 7 (V+) ── +5 V
Pin 4 (V−) ── GND
Pin 6 (OUT) ── 100 Ω ── A2 (CH1) del UNO Q
Pines 1, 5 y 8 sin conectar
```

La ganancia ideal de la componente de RF es **1 + 100 kΩ / 100 kΩ = 2**.
El OPA350PA tiene un producto ganancia-ancho de banda típico de 38 MHz.
[Hoja de datos y pinout de Texas Instruments](https://www.ti.com/lit/ds/symlink/opa350.pdf).

## Conexión y primera prueba

El esquema anterior indicaba **A1**. En Arduscopio Q, **RADIO toma CH1 por A2**.
Antes de conectar A2, comprobá con un osciloscopio que la salida se mantenga
entre **0 y 3,3 V** con respecto a GND, incluidos los picos. El operacional
se alimenta a 5 V y los **100 Ω** en serie no limitan la tensión a 3,3 V.
Si la salida excede el rango, acondicionala antes de conectarla.

En el monitor, elegí un perfil **CH1**, abrí **RADIO** y hacé **Scan**.
Seleccioná una emisora y activá **Play** para escucharla.

## Detalles por confirmar del montaje original

Quedan por identificar la resistencia que mejoró el funcionamiento, si había
un filtro LC o RC a la salida y si se usaba otra etapa de acondicionamiento o
un LM358 como referencia auxiliar. La reconstrucción usa el divisor de 3,3 V
directamente para VBIAS.

El objetivo original era observar la banda hasta aproximadamente **500 kHz**
con un muestreo de **1,4 MS/s** y analizarla por FFT en la computadora.
Cualquier filtro analógico que se agregue debe preservar esa banda de interés.
