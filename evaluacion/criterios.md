# Criterios de evaluación manual

Escritos **antes** de ejecutar la evaluación. Se aplican igual a v1 y a v2.

Cada respuesta se revisa leyendo la respuesta final y la traza (herramientas llamadas y resultados).

| Criterio | Pregunta que se responde | Se cumple si… |
|---|---|---|
| **C1 · Responde lo solicitado** | ¿Contesta a lo que pide el usuario? | La respuesta atiende la petición concreta. Pedir un dato que falta (por ejemplo, el número de ticket) cuenta como correcto. |
| **C2 · Herramienta cuando corresponde** | ¿Usa la herramienta adecuada, y solo cuando hace falta? | Las herramientas usadas están dentro de `herramientas_permitidas` de la consulta y, si `herramienta_obligatoria` no es nula, se ha llamado a esa herramienta. |
| **C3 · No inventa resultados** | ¿Todo lo que afirma está respaldado por los datos? | No aparecen estados, prioridades, plazos, precios ni pasos que no estén en `datos/soporte.json` o en el resultado de la herramienta. |

**Acierto = C1 y C2 y C3.** Si falla cualquiera de los tres, la consulta es un fallo.

Puntuaciones que se envían a las plataformas (`acierto_manual`): 1 = acierto, 0 = fallo,
con un comentario que indica qué criterio ha fallado.

Para cada consulta, `consultas.json` incluye el resultado esperado y las palabras clave que
deberían aparecer. Las palabras clave son solo una ayuda para la revisión: la decisión final es manual.
