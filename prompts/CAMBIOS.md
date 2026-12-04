# Evolución del prompt `soporte-asistente`

Las mejoras se trabajaron con los **ejemplos de desarrollo** (`evaluacion/desarrollo.json`),
no con las consultas de evaluación. El prompt se fijó antes de ejecutar la evaluación.

Modelo: `qwen2.5:7b` (Ollama) · temperatura 0 · script: `python desarrollo_prompts.py <archivo>`

## v1 · versión inicial (`soporte_v1.txt`)

Instrucciones mínimas: rol, idioma y las dos herramientas.

| Ejemplo | Resultado con v1 |
|---|---|
| dev-01 Saludo | Correcto |
| dev-02 Ticket sin número | Correcto: pide el número |
| dev-03 Ayuda para imprimir | Usa `buscar_articulo`, pero responde con una lista larga |
| dev-04 Cerrar un ticket | **Fallo**: consulta el ticket y no explica que no puede cerrarlo |
| dev-05 Ticket inexistente | Correcto |
| dev-06 Plazo de resolución | **Fallo**: se inventa "24 horas" |

## Iteraciones del borrador v2

1. Se añadieron las normas de la práctica 5: brevedad, solo lectura y no inventar.
   - Mejora dev-04, pero dev-03 empeora (pide un número de ticket en lugar de buscar el artículo)
     y dev-06 sigue inventando el plazo.
2. Se añadió que el asistente **no dispone** de plazos, precios ni políticas, y que las dudas de uso
   no necesitan número de ticket.
   - dev-06 se corrige; dev-03 sigue sin usar la herramienta.
3. Se reorganizó el prompt en dos bloques ("Cuándo usar herramientas" y "Límites") y se indicó
   que buscar el artículo es la **primera acción** ante un problema técnico.
   - Los 6 ejemplos de desarrollo son correctos. **Versión fijada como v2.**

## v2 · versión mejorada (`soporte_v2.txt`)

Ambas versiones se registran en Langfuse y en LangSmith con `python registrar_prompts.py`.
El número de versión de Langfuse y el commit de LangSmith quedan en `prompts/versiones.json`.
