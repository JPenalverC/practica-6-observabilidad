# Incidentes simulados

Pregunta: «¿Cómo va el ticket TCK-1001?» · prompt v2 · retraso simulado: 6.0 s

## fallo_herramienta

- consulta_id: `incidente-20261204-222701-fallo_herramienta`
- Duración total: 3.17 s
- Respuesta al usuario: Lo siento, parece que hay un problema con la herramienta para consultar el ticket. Intentemos de nuevo más tarde.
- Langfuse: https://cloud.langfuse.com/project/cmx9gxocz01xrad0kllt9ntv6/traces/2384ba97a8cdb1e9b116cfe5d98371a4
- LangSmith: https://smith.langchain.com/o/fa7cbd8b-5b69-4624-ae6c-d4c21dd1bb52/projects/p/c8f0680e-ff55-43a3-948a-3d7c8457eb10/r/6560b3b8-d0b3-578f-8f4c-e2b42fc2867a?poll=true

| Plataforma | Paso con error | Mensaje |
|---|---|---|
| Langfuse | consultar_ticket (TOOL) | Fallo simulado: el servicio de tickets no responde. |
| LangSmith | consultar_ticket (tool) | ConnectionError('Fallo simulado: el servicio de tickets no responde.') |

## retraso_herramienta

- consulta_id: `incidente-20261204-222701-retraso_herramienta`
- Duración total: 9.42 s
- Respuesta al usuario: El ticket TCK-1001 sigue en curso. El equipo de sistemas está revisando la configuración de tu cuenta de correo corporativo. Te mantendremos informado.
- Langfuse: https://cloud.langfuse.com/project/cmx9gxocz01xrad0kllt9ntv6/traces/eeb97a30a373a373ab81568194d94805
- LangSmith: https://smith.langchain.com/o/fa7cbd8b-5b69-4624-ae6c-d4c21dd1bb52/projects/p/c8f0680e-ff55-43a3-948a-3d7c8457eb10/r/c6f905e3-7123-545e-944c-89d032a7d41b?poll=true

| Plataforma | Paso más lento (nodo y paso interno) | Duración |
|---|---|---|
| Langfuse | herramientas (CHAIN) | 6.00 s |
| Langfuse | consultar_ticket (TOOL) | 6.00 s |
| LangSmith | herramientas (chain) | 6.00 s |
| LangSmith | consultar_ticket (tool) | 6.00 s |
