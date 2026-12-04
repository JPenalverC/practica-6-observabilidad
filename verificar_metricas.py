# ============================================================
# PASO 5 · Verificar en las plataformas las métricas de la evaluación
#
# Lee de Langfuse y LangSmith cada traza de resultados/evaluacion.json
# y comprueba que aparecen: pasos, tokens, coste, latencia y el
# vínculo con la versión del prompt. No inventa los datos que falten:
# si un valor no ha llegado, se marca como "sin dato".
#
# Salida: resultados/metricas_plataformas.csv
#
# Ejecutar: python verificar_metricas.py
# ============================================================

import csv
import json
from pathlib import Path

from observabilidad.lectura import duracion_run, observaciones_langfuse, runs_langsmith
from observabilidad.plataformas import Plataformas

CARPETA = Path(__file__).resolve().parent
RESULTADOS = CARPETA / "resultados"


def metricas_langfuse(plataformas, trace_id):
    observaciones = observaciones_langfuse(plataformas, trace_id, minimo=3)
    generaciones = [o for o in observaciones if o.type == "GENERATION"]
    raiz = next((o for o in observaciones if o.is_root_observation), None)
    costes = [o.total_cost for o in generaciones if o.total_cost is not None]
    tokens = sum((o.usage_details or {}).get("total", 0) for o in generaciones)
    versiones = {o.prompt_version for o in generaciones if o.prompt_version is not None}
    return {
        "lf_pasos": len(observaciones),
        "lf_llamadas_modelo": len(generaciones),
        "lf_herramientas": sum(1 for o in observaciones if o.type == "TOOL"),
        "lf_tokens": tokens,
        "lf_coste": sum(costes) if costes else "sin dato",
        "lf_latencia_s": round(raiz.latency, 2) if raiz and raiz.latency is not None else "sin dato",
        "lf_prompt_version": ",".join(map(str, sorted(versiones))) or "sin vínculo",
    }


def metricas_langsmith(plataformas, run_id):
    runs = runs_langsmith(plataformas, run_id, minimo=3)
    raiz = next((r for r in runs if r.parent_run_id is None), None)
    llm = [r for r in runs if r.run_type == "llm"]
    return {
        "ls_pasos": len(runs),
        "ls_llamadas_modelo": len(llm),
        "ls_herramientas": sum(1 for r in runs if r.run_type == "tool"),
        "ls_tokens": raiz.total_tokens if raiz and raiz.total_tokens is not None else "sin dato",
        "ls_coste": float(raiz.total_cost) if raiz and raiz.total_cost is not None else "sin dato",
        "ls_latencia_s": round(duracion_run(raiz), 2) if raiz and duracion_run(raiz) else "sin dato",
        "ls_prompt_commit": (raiz.metadata or {}).get("prompt_commit_langsmith", "sin vínculo") if raiz else "sin dato",
    }


def main():
    filas = json.loads((RESULTADOS / "evaluacion.json").read_text(encoding="utf-8"))
    plataformas = Plataformas()
    salida = []

    for fila in filas:
        datos = {"id": fila["id"], "prompt_version": fila["prompt_version"],
                 "local_tokens": fila["tokens_totales"], "local_duracion_s": fila["duracion_s"]}
        datos.update(metricas_langfuse(plataformas, fila["langfuse_trace_id"]))
        datos.update(metricas_langsmith(plataformas, fila["langsmith_run_id"]))
        salida.append(datos)
        print(f"{fila['prompt_version']} {fila['id']}: "
              f"Langfuse {datos['lf_pasos']} pasos, {datos['lf_tokens']} tokens, coste {datos['lf_coste']}, "
              f"prompt v{datos['lf_prompt_version']} · "
              f"LangSmith {datos['ls_pasos']} pasos, {datos['ls_tokens']} tokens, coste {datos['ls_coste']}")

    with open(RESULTADOS / "metricas_plataformas.csv", "w", newline="", encoding="utf-8-sig") as f:
        escritor = csv.DictWriter(f, fieldnames=list(salida[0]), delimiter=";")
        escritor.writeheader()
        escritor.writerows(salida)

    for clave, nombre in (("lf_coste", "Langfuse"), ("ls_coste", "LangSmith")):
        faltan = sum(1 for d in salida if d[clave] == "sin dato")
        estado = "aparece en todas las trazas" if not faltan else f"FALTA en {faltan} trazas: revisa el precio del modelo"
        print(f"Coste en {nombre}: {estado}")
    print("\nGuardado en resultados/metricas_plataformas.csv")


if __name__ == "__main__":
    main()
