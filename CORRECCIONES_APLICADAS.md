# Correcciones aplicadas — MonografiasBot1 V2

## Primera intervención: Agente de Referencias

Archivo modificado: `agents/referencias.py`.

- Se eliminaron las cuotas obligatorias por idioma (5 español, 5 inglés y 3 portugués), porque podían incentivar la incorporación de referencias no recuperadas.
- El agente solo recibe registros procedentes del buscador; se prohíbe explícitamente añadir o completar referencias con datos inferidos.
- Se excluyen de la bibliografía los registros identificados como Wikipedia y aquellos sin autor o año identificables. Se informa que deben revisarse.
- Se incorporó una validación posterior que descarta párrafos que no pueden vincularse con los títulos de entrada.
- Si no hay registros suficientes o la salida no se puede vincular con las fuentes, el agente informa la limitación en lugar de fabricar una bibliografía.

## Límites

Esta protección reduce el riesgo de referencias inventadas, pero no verifica externamente la existencia de cada publicación, la exactitud de sus metadatos ni la correspondencia de DOI/URL. Esa verificación requiere una fase posterior del buscador.

## Verificación realizada

- Compilación sintáctica de `agents/referencias.py`: correcta.
- Cinco comprobaciones aisladas de las reglas de admisión de fuentes: correctas.
- No se ejecutó la aplicación ni se hicieron llamadas a Groq o a servicios externos.
- No se modificaron otros archivos del proyecto.
