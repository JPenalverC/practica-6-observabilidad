# ============================================================
# LECTURA DE TRAZAS DESDE LAS PLATAFORMAS
# Permite comprobar con datos reales lo que ha llegado a cada una:
# pasos, errores, latencias, tokens, coste y datos ocultos.
# ============================================================

import json
import time

CAMPOS_LANGFUSE = "core,basic,io,metadata,model,usage,prompt,metrics"


def _esperar(funcion, minimo=1, intentos=24, pausa=5.0):
    """Repite la lectura hasta que llegan los datos (la ingesta es asíncrona)."""
    anterior = -1
    datos = []
    for _ in range(intentos):
        datos = funcion()
        # Esperamos a tener datos y a que el número deje de crecer.
        if len(datos) >= minimo and len(datos) == anterior:
            return datos
        anterior = len(datos)
        time.sleep(pausa)
    return datos


def observaciones_langfuse(plataformas, trace_id, minimo=1):
    """Todas las observaciones (pasos) de una traza de Langfuse."""
    def leer():
        respuesta = plataformas.langfuse.api.observations.get_many(
            trace_id=trace_id, fields=CAMPOS_LANGFUSE, limit=100,
        )
        return list(respuesta.data)
    return _esperar(leer, minimo)


def runs_langsmith(plataformas, run_id, minimo=1):
    """Todos los runs (pasos) de una traza de LangSmith."""
    def leer():
        try:
            return list(plataformas.langsmith.list_runs(
                project_name=plataformas.proyecto_langsmith, trace_id=run_id,
            ))
        except Exception:
            return []
    return _esperar(leer, minimo)


def duracion_run(run):
    if run.start_time and run.end_time:
        return (run.end_time - run.start_time).total_seconds()
    return None


def como_texto(objetos):
    """Serializa lo recibido de una plataforma para buscar textos en ello."""
    def convertir(o):
        if hasattr(o, "model_dump"):
            return o.model_dump(mode="json")
        if hasattr(o, "dict"):
            return o.dict()
        return str(o)
    return json.dumps([convertir(o) for o in objetos], ensure_ascii=False, default=str)
