# Antena AM para Arduscopio Q

[Volver a RADIO](../README.md#radio--recepción-am-y-sintonía)

El montaje usa **10 m de cable de cobre** como antena y un **OPA350PA** para
amplificar la señal de RF. Una referencia de **1,65 V** centra la señal para
que el ADC pueda digitalizar la portadora y sus bandas laterales. Arduscopio Q
recupera el audio por software.

## Amplificador de antena

### Foto del montaje

![Montaje en protoboard con diez referencias numeradas](../assets/antena_am_referencias.png)

| Marca | Componente visible |
| --- | --- |
| 1 | Módulo de alimentación para protoboard |
| 2 | Integrado DIP-8 superior |
| 3 | Integrado DIP-8 inferior |
| 4 | Potenciómetro |
| 5 | Capacitor electrolítico de la protoboard derecha |
| 6 | Capacitores cerámicos amarillos, marcados como grupo |
| 7 | Resistencia axial, marcada como ejemplo del grupo |
| 8 | Componente axial negro de dos terminales |
| 9 | Bornera azul de dos tornillos |
| 10 | Arduino UNO Q |

Las marcas identifican los componentes por su aspecto y ubicación. La foto
no permite confirmar las inscripciones de los DIP-8 ni asignar con certeza
los valores y conexiones de todos los pasivos. [Foto sin marcas](../assets/antena_am.png).

### Componentes y conexiones

El esquema usa una ganancia nominal de **2×** con los valores indicados.

| Cantidad | Componente | Uso |
| ---: | --- | --- |
| 1 | Fuente de 3,3 V | Alimentación del operacional y del divisor |
| 1 | OPA350PA, DIP-8 | Amplificador operacional |
| 2 | Resistencias de 10 kΩ | Divisor desde 3,3 V para obtener VBIAS |
| 3 | Resistencias de 100 kΩ | Una polariza la entrada y dos fijan la ganancia |
| 1 | Resistencia de 100 Ω | En serie con la salida |
| 2 | Capacitores de 100 nF | Acople de antena y filtrado de VBIAS |
| 1 | Capacitor de 10 µF | Filtrado de VBIAS |
| 1 | Cable de cobre de 10 m | Antena |

Usá la misma fuente de **3,3 V** para alimentar el operacional y el divisor.
Compartí **GND** entre la fuente, el amplificador y el UNO Q.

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

Pin 7 (V+) ── +3,3 V
Pin 4 (V−) ── GND
Pin 6 (OUT) ── 100 Ω ── A2 (CH1) del UNO Q
Pines 1, 5 y 8 sin conectar
```

La ganancia ideal de la componente de RF es **1 + 100 kΩ / 100 kΩ = 2**.
El OPA350PA tiene un producto ganancia-ancho de banda típico de 38 MHz.
[Hoja de datos y pinout de Texas Instruments](https://www.ti.com/lit/ds/symlink/opa350.pdf).

## Conexión y primera prueba

Conectá la salida a **A2 (CH1)**. Antes de hacerlo, comprobá con un
osciloscopio que la señal completa, incluidos los picos, quede entre
**0 y 3,3 V** respecto de GND.

En el monitor, elegí un perfil **CH1**, abrí **RADIO** y hacé **Scan**.
Seleccioná una emisora y activá **Play** para escucharla.
