# Plan de revisión V21

La revisión cubre la app de escritorio, el relay de Linux y el firmware del UNO Q. Los cambios se ensayan por separado, con V20 como referencia estable. Cada prueba física empieza con un único dueño del Q, identidad de firmware y relay verificada y respaldo pareado cuando se vaya a instalar un candidato.

| Prioridad | Hallazgo o pregunta | Comprobación y criterio |
| --- | --- | --- |
| P1 · A0 | La rampa de continua se actualiza a 2 kHz. CH2 mostró un componente cerca de esa frecuencia y el usuario oye un zumbido. Por lectura del firmware, WAV puede publicar `IDLE` antes del nivel final y un nuevo arranque puede truncar la transición. | Comparar la rampa actual con una transferencia DMA finita a la frecuencia del DAC, a igual carga, amplitud y duración. Medir en CH2 el componente de 2 kHz, el nivel final y el tiempo de transición. Probar STOP repetido, inicio inmediato, cambio de modo y continuidad ADC. |
| P1 · Synth | El primer ingreso construye el panel y el proceso de síntesis se crea bajo demanda. Además, el diario escribe sincrónicamente por evento. Su costo durante el arranque sigue sin medirse. | Cronometrar selección del modo, primer repintado, proceso listo, primera nota, ACK de PLAY y primera salida no neutra. Comparar arranque frío y caliente, con y sin MIDI. Probar nota breve, tecla soltada durante la carga y cambio de modo sin doble arranque ni notas retenidas. |
| P2 · Audio y recuperación | Las pruebas cortas cubren casos de piano a 20 y 40 kHz. Quedan transiciones bajo carga y el comportamiento con conexiones interrumpidas. | Ensayar RADIO/WAV/Synth, STOP durante arranque, cierre, reconexión y cambio de perfil. Registrar faltantes de audio, muestras ADC perdidas, errores de CRC, estado final de A0 e identidad restaurada. |
| P2 · Catálogo y rutas de diagnóstico | La revisión encontró textos e identificadores heredados. Algunos identificadores conservan compatibilidad y algunas cifras describen ensayos históricos. | Cruzar las tasas visibles, su perfil de firmware, capacidades del relay y evidencia asociada. Comparar etiquetas, ayuda y recibo. Validar los cambios de texto con pruebas de catálogo sin publicar perfiles privados. |
| P3 · Rendimiento de escritorio | El costo de DSP, IPC y dibujo depende de la vista y del tamaño de ventana. | Comparar V(t), FFT y Heatmap en ventanas cortas y largas, con la ventana visible. Registrar FPS con datos nuevos, picos de CPU y memoria. Separar esos resultados de la holgura del Q. |

La comprobación local cubre estados y contratos. En placa se registran por separado continuidad del transporte, holgura, forma de onda eléctrica, escucha y restauración. Un pase en una dimensión sólo acredita esa medición.

Rampa DMA instalada en V21. La comparación eléctrica por CH2 mostró una reducción de 35–37 dB a 2 kHz y tiempos de transición de 9,40 ms al subir y 9,93 ms al bajar entre el 10 % y el 90 %. Quedan la escucha y los casos de STOP repetido e inicio inmediato. El ACK de la orden y la confirmación de nivel final representan eventos distintos.

### Cierre del flujo al reanudar RADIO

El 30/11, con el diagnóstico privado y ADC8 CH1 a 2,50 MS/s, el Q cerró el flujo unos 0,29 s después de solicitar Play tras un Stop de RADIO/A0 a 20 kHz. En el tramo anterior se reprodujeron 101.760 muestras. El firmware registró `fatal=1`, `dropped=0`, cola pico 6/40 y motivo 4. El chequeo después de copiar y validar detectó que el DMA de adquisición ya no estaba en el nodo opuesto. Falta confirmar qué consumió ese margen y si el fallo del 28/11 tuvo la misma causa. La pareja original se restauró con 401.408 muestras continuas y cero descartes o fallos en el perfil seguro.

El 01/12 se repitió la transición con el mismo diagnóstico, omitiendo la rampa de inicio y parada de PCM en el firmware privado. RADIO reanudó a 2,50 MS/s y completó 20 s a 20 kHz sin fallo registrado. Una corrida exitosa sólo delimita la hipótesis. Se verificó la restauración del firmware habitual con rampa y el perfil seguro.

En la comparación pareada posterior, ambas variantes completaron tres reinicios y un tramo final de 12 s, con 241.280 muestras en A0 en ese tramo y sin fallo registrado. La prueba cubrió la transición y el transporte, sin calificar carga gráfica visible. La restauración de la pareja habitual se verificó después de cada variante.

Con la rampa activa, FFT Spectre de 16.384 puntos y la ventana expuesta en las diez observaciones periódicas durante audio, el diagnóstico privado completó cinco reinicios y 20 s finales (401.280 muestras en A0). No registró fallos. La pareja habitual volvió al perfil seguro con 401.408 muestras continuas, sin descartes ni errores de adquisición.
