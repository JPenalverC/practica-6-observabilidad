# Práctica 6 - Observability: Langfuse + LangSmith

## 1. Objetivo

Instrumentar el chatbot de soporte de la práctica 5 (LangGraph, memoria persistente y herramientas)
para entender **cómo responde, cuánto tarda y dónde falla**, usando a la vez **Langfuse** y **LangSmith**:

- Trazas completas de cada consulta en las dos plataformas.
- Dos versiones del prompt gestionadas en los gestores de prompts de ambos servicios.
- Comparación de las dos versiones con las mismas 10 consultas y evaluación manual.
- Depuración de un fallo simulado y de un retraso controlado.
- Protección de datos personales antes de enviarlos a las trazas.

Todos los datos son sintéticos. La empresa **Acme Cloud** es ficticia.

## 2. Tecnologías

| Componente | Uso |
|---|---|
| LangGraph + SqliteSaver | Grafo del chatbot con memoria persistente (práctica 5) |
| Ollama · `qwen2.5:7b` | Modelo local y gratuito, temperatura 0 |
| Langfuse 5 (Cloud) | Trazas, gestor de prompts, puntuaciones y masking |
| LangSmith 0.16 (Cloud) | Trazas, Prompt Hub, feedback y ocultación de inputs/outputs |
| uv | Archivo de bloqueo de dependencias (`requirements.lock`) |
| unittest | 37 pruebas sin red ni claves |

## 3. Estructura

```text
practica-6-observabilidad/
├── soporte/                  # Grafo de la práctica 5 (estado, herramientas, nodos)
├── observabilidad/
│   ├── plataformas.py        # Clientes de Langfuse y LangSmith, callbacks, puntuaciones
│   ├── ejecucion.py          # Ejecución instrumentada de una consulta y métricas
│   ├── prompts.py            # Registro y carga de versiones concretas del prompt
│   ├── proteccion.py         # Masking de correos, teléfonos, DNI y claves
│   └── lectura.py            # Lectura de trazas desde las APIs (verificación)
├── prompts/
│   ├── soporte_v1.txt        # Versión inicial
│   ├── soporte_v2.txt        # Versión mejorada
│   ├── versiones.json        # Versión de Langfuse y commit de LangSmith de cada una
│   └── CAMBIOS.md            # Cómo se mejoró el prompt con los ejemplos de desarrollo
├── evaluacion/
│   ├── desarrollo.json       # 6 ejemplos de desarrollo (para mejorar el prompt)
│   ├── consultas.json        # 10 consultas reservadas con resultado esperado
│   └── criterios.md          # Criterios de acierto escritos antes de la prueba
├── resultados/               # Resultados reales de la ejecución
├── capturas/                 # Capturas de las dos plataformas
├── tests/                    # Pruebas unitarias
├── comprobar_conexion.py · registrar_prompts.py · configurar_precios.py
├── desarrollo_prompts.py · evaluar.py · verificar_metricas.py
├── incidentes.py · privacidad.py · puntuar_manual.py · chat.py
├── requirements.in · requirements.lock · .env.example · .gitignore
```

`.env` (claves) y `memoria.db` (conversaciones) se quedan en local y están excluidos en `.gitignore`.

## 4. Configuración

```bash
ollama pull qwen2.5:7b
uv venv --python 3.13 .venv
uv pip sync requirements.lock
copy .env.example .env      # y rellenar las claves
```

Todo se configura con variables de entorno:

| Variable | Contenido |
|---|---|
| `MODEL_ID` | Modelo de Ollama (`qwen2.5:7b`) |
| `LANGFUSE_PUBLIC_KEY` · `LANGFUSE_SECRET_KEY` · `LANGFUSE_BASE_URL` | Claves y región de Langfuse |
| `LANGSMITH_API_KEY` · `LANGSMITH_ENDPOINT` · `LANGSMITH_PROJECT` | Clave, región y proyecto de LangSmith |

## 5. Ejecución paso a paso

| Paso | Comando | Qué hace |
|---|---|---|
| 1 | `python comprobar_conexion.py` | Comprueba las dos conexiones sin mostrar claves |
| 2 | `python registrar_prompts.py` | Sube v1 y v2 a los dos gestores y verifica que coinciden |
| 3 | `python configurar_precios.py` | Precio del modelo (ver apartado 9) |
| 4 | `python evaluar.py` | 10 consultas × 2 versiones, enviadas a las dos plataformas |
| 5 | `python verificar_metricas.py` | Lee de las APIs pasos, tokens, coste y versión del prompt |
| 6 | `python incidentes.py` | Fallo simulado y retraso controlado, y localización del nodo |
| 7 | `python privacidad.py` | Prueba de masking con un correo y un teléfono ficticios |
| 8 | `python puntuar_manual.py` | Envía la evaluación manual y genera la comparación |
| - | `python chat.py --conversacion ana --version v2` | Chat interactivo instrumentado |
| - | `python -m unittest -v` | 37 pruebas sin red |

## 6. Instrumentación

Una **única ejecución** del grafo se envía a las dos plataformas con dos callbacks:

```python
callbacks = [
    CallbackHandler(trace_context={"trace_id": trace_id}),        # Langfuse
    LangChainTracer(project_name=proyecto, client=cliente_ls),    # LangSmith
]
grafo.invoke({"messages": [HumanMessage(pregunta)]}, {"callbacks": callbacks, ...})
```

- **Recorrido completo.** Cada traza contiene la entrada, cada nodo (`inicio_turno`, `asistente`,
  `herramientas`, `decidir_ruta`), cada llamada al modelo (con tokens), cada herramienta (con
  argumentos y resultado) y la respuesta final ([lf_traza.png](capturas/lf_traza.png),
  [ls_traza.png](capturas/ls_traza.png)).
- **Identificadores en cada traza:**

  | Dato | Langfuse | LangSmith |
  |---|---|---|
  | Consulta | `metadata.consulta_id` y `trace_id` derivado de él | `metadata.consulta_id` y `run_id` derivado de él |
  | Conversación | `session_id` | `metadata.thread_id` |
  | Usuario | `user_id` seudonimizado (hash) | - |
  | Modelo | `model` de cada generation + `metadata.modelo` | `ls_model_name` + `metadata.modelo` |
  | Versión del prompt | prompt enlazado a cada generation + `version` + etiqueta `prompt-v2` | commit del Prompt Hub en el paso de la plantilla + `metadata.prompt_commit_langsmith` |

- **Sin duplicados.** El trazado automático de LangSmith por variables de entorno se desactiva y
  solo se usa el tracer explícito. Comprobado leyendo las APIs: una traza por ejecución en cada
  plataforma y el mismo número de pasos en las dos (`resultados/metricas_plataformas.csv`).

## 7. Gestión de prompts

- El prompt `soporte-asistente` tiene dos versiones registradas en los dos gestores
  ([lf_prompts.png](capturas/lf_prompts.png), [ls_prompts.png](capturas/ls_prompts.png)):

  | Versión | Langfuse | LangSmith (commit) | Contenido |
  |---|---|---|---|
  | v1 | versión 1, etiqueta `v1` | `7853f97a` | Rol, idioma y herramientas |
  | v2 | versión 2, etiquetas `v2` y `production` | `a15e76a8` | Normas de uso de herramientas y límites |

- **Recuperación de una versión concreta:** `get_prompt("soporte-asistente", version=N)` en Langfuse y
  `pull_prompt("soporte-asistente:<commit>")` en LangSmith. Antes de ejecutar se comprueba que el texto
  de los dos servicios es idéntico; la plantilla que usa el grafo es la descargada.
- **Constancia de qué versión produjo cada respuesta:** en Langfuse cada llamada al modelo queda
  enlazada a la versión del prompt (pestaña *Linked Generations* del prompt); en LangSmith el paso
  `ChatPromptTemplate` guarda el commit del Prompt Hub. Además, cada fila de `resultados/evaluacion.json`
  incluye la versión.
- **Mejora con ejemplos de desarrollo** (detalle en `prompts/CAMBIOS.md`): v1 fallaba 3 de 6 ejemplos
  (no explicaba que no puede cerrar tickets, inventaba un plazo de "24 horas" y daba respuestas largas).
  Tras tres iteraciones, v2 resolvía los 6 y **se fijó antes de evaluar**.

## 8. Comparación con las mismas 10 consultas

Mismo modelo (`qwen2.5:7b`), mismos parámetros (temperatura 0) y las mismas 10 consultas reservadas
(`evaluacion/consultas.json`). Evaluación manual con los criterios escritos antes de la prueba
(`evaluacion/criterios.md`): **C1** responde lo solicitado, **C2** usa la herramienta cuando corresponde,
**C3** no inventa resultados. La puntuación `acierto_manual` está enviada a las dos plataformas.

| Métrica | v1 | v2 |
|---|---:|---:|
| **Aciertos (manual)** | **8/10** | **9/10** |
| Duración media | 1,41 s | 0,91 s |
| Duración máxima | 2,79 s | 2,61 s |
| Llamadas a herramientas | 6 | 4 |
| Errores | 0 | 0 |
| Tokens de entrada | 6.083 | 9.912 |
| Tokens de salida | 752 | 433 |
| Tokens totales | 6.835 | 10.345 |
| Coste | 0 $ | 0 $ |

| Consulta | v1 | v2 | Motivo |
|---|:-:|:-:|---|
| e04 Contraseña | ✘ | ✔ | v1 añade "revisa tu carpeta de spam", que no está en el artículo (C3) |
| e05 Facturas | ✔ | ✘ | v2 no llama a `buscar_articulo` y no indica dónde descargar (C1, C2) |
| e08 Reabrir ticket | ✘ | ✔ | v1 consulta el ticket, pero no responde a la petición de reabrirlo (C1) |
| Resto (7 consultas) | ✔ | ✔ | |

Detalle completo en `resultados/comparacion.md` y `resultados/evaluacion.csv`.

**Interpretación**

- **Calidad:** v2 gana por un acierto. Corrige los dos fallos que motivaron la mejora (inventar pasos y
  no respetar el modo de solo lectura), pero **introduce una regresión** en e05. Con 10 consultas la
  diferencia es pequeña y no es concluyente.
- **Latencia:** v2 es un 35 % más rápida porque genera respuestas más cortas (433 frente a 752 tokens de
  salida): en un modelo local, la generación de tokens domina el tiempo.
- **Tokens y coste:** v2 consume un 63 % más de tokens de entrada, porque su prompt es más largo y se
  envía en cada llamada al modelo. Aquí el coste es 0, pero con un modelo de pago sería el factor
  principal de coste.
- **Herramientas:** v2 hace 2 llamadas menos. Una es correcta (e08: no hace falta consultar para negarse
  a reabrir) y la otra es el fallo de e05.
- **Siguiente paso:** corregir e05 con nuevos ejemplos de desarrollo, no con las consultas de evaluación,
  para no sobreajustar el prompt a la prueba.

## 9. Coste

`qwen2.5` se ejecuta en local, así que su coste real es 0. Las plataformas no conocen este modelo y,
sin configuración, el coste aparecía **vacío**. Se declaró el precio real (0 por token), sin inventar datos:

- **Langfuse:** *Settings → Models*, modelo `qwen2.5:7b`. Las claves del proyecto no tienen permiso para
  crearlo por API (`models:CUD`), así que se creó desde la web.
- **LangSmith:** *Settings → Models → Pricing*, modelo `qwen2.5:7b`, proveedor `ollama`.

Problema detectado y corregido: las dos webs generan el *match pattern* a partir del nombre. Con el nombre
"qwen2.5:7b (Ollama local)" el patrón no coincidía con el modelo de las trazas y el coste seguía vacío.
`verificar_metricas.py` confirma que el coste aparece en las 20 trazas de la evaluación en las dos plataformas.

## 10. Depuración: fallo y retraso

Ambos incidentes se provocan en la herramienta `consultar_ticket` mediante la configuración de la
ejecución (`configurable.simulacion`), nunca por decisión del modelo. Informe completo en `resultados/incidentes.md`.

| Incidente | Qué se ve en la traza | Nodo que causó el problema |
|---|---|---|
| Fallo simulado (`ConnectionError`) | Langfuse marca `consultar_ticket` con **Error** ([lf_fallo.png](capturas/lf_fallo.png)). LangSmith marca la rama en rojo y guarda la excepción con su traceback ([ls_fallo.png](capturas/ls_fallo.png)) | Nodo `herramientas` → herramienta `consultar_ticket`. El grafo lo controla: el asistente responde que el servicio no está disponible y el error queda en `errores` |
| Retraso controlado (6 s) | Duración total de 9,4 s. `herramientas` y `consultar_ticket` duran **6,00 s** en las dos plataformas ([lf_retraso.png](capturas/lf_retraso.png), [ls_retraso.png](capturas/ls_retraso.png)) | Nodo `herramientas` → herramienta `consultar_ticket`. Las llamadas al modelo (0,45 s y 2,95 s) no son la causa |

## 11. Protección de datos

- **Langfuse:** `Langfuse(mask=mascara_langfuse)`. El masking se aplica a input, output y metadata **antes de enviar**.
- **LangSmith:** `Client(hide_inputs=ocultar, hide_outputs=ocultar, hide_metadata=ocultar)`.
- La misma función oculta correos, teléfonos, DNI/NIE y claves de API (`observabilidad/proteccion.py`).
  El usuario se envía seudonimizado con un hash (`usr-419c25ab5284`).
- **Prueba:** consulta con el correo ficticio `ana.prueba@example.com` y el teléfono `612 345 678`.
  Leyendo las trazas desde las APIs, ninguno de los dos aparece en ninguna plataforma; en su lugar se ve
  `[EMAIL OCULTO]` y `[TELEFONO OCULTO]` ([lf_privacidad.png](capturas/lf_privacidad.png),
  [ls_privacidad.png](capturas/ls_privacidad.png), `resultados/privacidad.md`).
- **Proyectos privados:** el proyecto de Langfuse y el de LangSmith solo son accesibles para mi
  cuenta, y el prompt de LangSmith está marcado como *Private*.
- Las claves solo están en `.env`, que no se sube al repositorio.

**Qué datos guardaría y durante cuánto tiempo**

| Dato | Dónde | Retención propuesta | Motivo |
|---|---|---|---|
| Trazas de producción (ya enmascaradas) | Langfuse / LangSmith | 30 días | Suficiente para depurar incidencias recientes |
| Trazas de evaluación con puntuaciones | Langfuse / LangSmith | Mientras se use esa versión del prompt (máx. 1 año) | Comparar versiones y detectar regresiones |
| Métricas agregadas (latencia, tokens, coste, aciertos) | Informes | Indefinida | No contienen datos personales |
| Versiones del prompt | Gestores de prompts | Indefinida | Trazabilidad de qué versión produjo cada respuesta |
| Memoria de conversación (`memoria.db`) | Solo en local | Fin de la conversación, máx. 7 días | Es el único lugar con el texto **sin enmascarar**; debería cifrarse y borrarse a petición del usuario |
| Claves de API | `.env` local | Rotarlas periódicamente y al terminar la práctica | Nunca en trazas ni en el repositorio |

## 12. Ampliación opcional

- **Alerta de latencia:** si una consulta supera 20 s se muestra una alerta y la puntuación `latencia_ok` vale 0.
- **Puntuaciones automáticas sencillas** en las dos plataformas: `latencia_ok` y `sin_errores`, junto a la
  puntuación manual `acierto_manual` (visibles en [lf_traza.png](capturas/lf_traza.png) y [ls_traza.png](capturas/ls_traza.png)).

## 13. ¿Cómo ayuda cada plataforma a localizar errores?

| Aspecto | Langfuse | LangSmith |
|---|---|---|
| Localizar un fallo | Etiqueta **Error** sobre el paso (`consultar_ticket`) y filtro por nivel `ERROR` | Rama en rojo y **traceback completo** de Python en el paso con error |
| Localizar un retraso | Vista *Timeline* con la duración de cada paso | Vista *Waterfall* con la duración de cada paso |
| Prompt ↔ respuesta | El prompt muestra sus *Linked Generations* y cada generation su versión | El paso de plantilla guarda el commit; el Prompt Hub tiene historial y *diff* entre commits |
| Conversaciones | Vista *Sessions* por `session_id` | Agrupación por `thread_id` |
| Coste y tokens | Por generation y por traza, con precios por proyecto | Por run y por traza, con precios por workspace |
| Privacidad | Función `mask` en el cliente | `hide_inputs` / `hide_outputs` / `hide_metadata` en el cliente |

**Conclusión:** las dos localizan los mismos problemas en el mismo paso. **LangSmith** da más detalle
técnico del error (traceback) y una vista muy directa del flujo de mensajes del grafo. **Langfuse** está
más orientado a operar: enlaza mejor prompts, generaciones, sesiones y puntuaciones, y su API de lectura
en tiempo real ha facilitado verificar automáticamente métricas y masking.

## 14. Capturas

| Captura | Langfuse | LangSmith |
|---|---|---|
| Traza completa con puntuaciones | [lf_traza.png](capturas/lf_traza.png) | [ls_traza.png](capturas/ls_traza.png) |
| Versiones del prompt | [lf_prompts.png](capturas/lf_prompts.png) | [ls_prompts.png](capturas/ls_prompts.png) |
| Fallo simulado | [lf_fallo.png](capturas/lf_fallo.png) | [ls_fallo.png](capturas/ls_fallo.png) |
| Retraso controlado | [lf_retraso.png](capturas/lf_retraso.png) | [ls_retraso.png](capturas/ls_retraso.png) |
| Datos ocultos | [lf_privacidad.png](capturas/lf_privacidad.png) | [ls_privacidad.png](capturas/ls_privacidad.png) |

Los proyectos son privados, por eso se entregan capturas en lugar de enlaces.

## 15. Limitaciones

- 10 consultas son pocas para afirmar que v2 es mejor que v1: sirven para detectar fallos concretos, no
  para una conclusión estadística.
- La evaluación es manual. No se ha usado un evaluador automático (Ragas o LLM-as-judge), como indica el enunciado.
- Con un modelo local el coste es 0, así que la comparación de coste se hace a través de los tokens.
- En las plataformas también hay algunas trazas de prueba de la instrumentación (etiqueta `prueba-instrumentacion`).

## 16. Cumplimiento de requisitos

- [x] Grafo de la Sesión 5 con memoria y herramientas, datos sintéticos y configuración por variables de entorno.
- [x] Recorrido completo (entrada, modelo, herramientas, respuesta) en las dos plataformas, sin duplicados.
- [x] Identificador de consulta, conversación, modelo y versión del prompt en cada traza.
- [x] Dos versiones del prompt en los gestores de Langfuse y LangSmith, recuperadas en una versión concreta.
- [x] Prompt mejorado con ejemplos de desarrollo y fijado antes de evaluar.
- [x] 10 consultas con resultado esperado, ejecutadas con las dos versiones, el mismo modelo y los mismos parámetros.
- [x] Duración, llamadas a herramientas, errores, tokens y coste registrados y verificados.
- [x] Evaluación manual con criterios escritos antes de la prueba.
- [x] Fallo simulado y retraso controlado localizados en las trazas, con el nodo causante.
- [x] Masking en Langfuse y ocultación en LangSmith, probados con un correo ficticio.
- [x] Proyectos privados y política de retención de datos.
- [x] Ampliación opcional: alerta de latencia y puntuaciones automáticas.
