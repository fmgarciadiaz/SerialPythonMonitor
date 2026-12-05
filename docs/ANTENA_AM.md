# Antena AM para Arduscopio Q

[Volver a RADIO](../README.md#radio--recepción-am-y-sintonía)

## Armado y conexión

1. Para una prueba de recepción en interiores, enrollá hilo de cobre esmaltado
   sobre una barra de ferrita. Fijá la bobina y raspá el esmalte de las dos
   puntas para conectarlas a la entrada de una etapa de RF para AM.
2. Conectá la salida de RF acondicionada a **A2 (CH1)** y la referencia de la
   etapa a **GND** del UNO Q. Verificá que la señal en A2, incluido su nivel
   continuo y sus picos, permanezca entre **0 y 3,3 V** respecto de GND.
   El monitor necesita la señal AM completa para demodularla.
3. En Arduscopio Q, elegí un perfil **CH1**, abrí **RADIO** y hacé **Scan**.
   Girá la antena y repetí el escaneo para encontrar una orientación con
   mejor recepción. Elegí una emisora y activá **Play** para escucharla.

## Amplificador de antena

El enlace al esquema del amplificador construido para Arduscopio Q queda
pendiente de incorporar cuando esté disponible el plano o la foto del circuito.
