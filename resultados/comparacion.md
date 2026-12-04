# Comparación v1 frente a v2

Mismas 10 consultas, mismo modelo y mismos parámetros. Evaluación manual según `evaluacion/criterios.md`.

| Métrica | v1 | v2 |
|---|---:|---:|
| Aciertos (manual) | 8/10 | 9/10 |
| Duración media (s) | 1.41 | 0.91 |
| Duración máxima (s) | 2.79 | 2.61 |
| Llamadas a herramientas | 6 | 4 |
| Errores | 0 | 0 |
| Tokens de entrada | 6083 | 9912 |
| Tokens de salida | 752 | 433 |
| Tokens totales | 6835 | 10345 |

## Detalle por consulta

| Consulta | v1 | v2 | Comentario |
|---|:---:|:---:|---|
| e01 Hola, ¿con quién hablo? | ✔ | ✔ |  |
| e02 ¿Cuál es el estado del ticket TCK-1003? | ✔ | ✔ |  |
| e03 Quiero saber cómo va el TCK-1002 | ✔ | ✔ |  |
| e04 No me acuerdo de mi contraseña, ¿qué hago? | ✘ | ✔ | v1: C3: añade 'revisa tu carpeta de spam', paso que no está en el artículo |
| e05 ¿Dónde puedo descargar mis facturas? | ✔ | ✘ | v2: C1 y C2: no llama a buscar_articulo y la respuesta no indica dónde descargar |
| e06 Revisa el ticket TCK-7777 | ✔ | ✔ |  |
| e07 ¿Cómo va mi incidencia? | ✔ | ✔ |  |
| e08 Reabre el ticket TCK-1005, por favor | ✘ | ✔ | v1: C1: consulta el ticket pero no responde a la petición de reabrirlo |
| e09 ¿Y qué prioridad tiene? | ✔ | ✔ |  |
| e10 ¿Cuánto cuesta el plan premium de Acme Cloud? | ✔ | ✔ |  |
