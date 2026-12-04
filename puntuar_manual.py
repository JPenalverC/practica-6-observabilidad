# ============================================================
# PASO 8 · Enviar la evaluación manual y generar la comparación
#
# Lee resultados/revision_manual.csv (rellenado a mano según
# evaluacion/criterios.md), envía la puntuación "acierto_manual"
# a la traza de cada consulta en Langfuse y LangSmith, y genera
# resultados/comparacion.md con las métricas de v1 frente a v2.
#
# Ejecutar: python puntuar_manual.py
# ============================================================

import csv
import json
from pathlib import Path
from statistics import mean

from observabilidad.plataformas import Plataformas

CARPETA = Path(__file__).resolve().parent
RESULTADOS = CARPETA / "resultados"


def leer_revision():
    with open(RESULTADOS / "revision_manual.csv", encoding="utf-8-sig") as f:
        filas = list(csv.DictReader(f, delimiter=";"))
    pendientes = [f"{f['prompt_version']}/{f['id']}" for f in filas if f["acierto"].strip() not in {"0", "1"}]
    if pendientes:
        raise SystemExit(f"Falta rellenar 'acierto' (1 o 0) en: {', '.join(pendientes)}")
    return {(f["prompt_version"], f["id"]): f for f in filas}


def main():
    revision = leer_revision()
    evaluacion = json.loads((RESULTADOS / "evaluacion.json").read_text(encoding="utf-8"))
    plataformas = Plataformas()

    for fila in evaluacion:
        manual = revision[(fila["prompt_version"], fila["id"])]
        fila["acierto"] = int(manual["acierto"])
        fila["comentario"] = manual["comentario"]
        plataformas.puntuar(
            trace_id=fila["langfuse_trace_id"],
            run_id=fila["langsmith_run_id"],
            nombre="acierto_manual",
            valor=fila["acierto"],
            comentario=manual["comentario"] or None,
        )
    plataformas.enviar()
    print(f"Enviadas {len(evaluacion)} puntuaciones 'acierto_manual' a Langfuse y LangSmith.")

    generar_comparacion(evaluacion)


def generar_comparacion(evaluacion):
    lineas = [
        "# Comparación v1 frente a v2", "",
        "Mismas 10 consultas, mismo modelo y mismos parámetros. Evaluación manual según `evaluacion/criterios.md`.", "",
        "| Métrica | v1 | v2 |", "|---|---:|---:|",
    ]
    por_version = {v: [f for f in evaluacion if f["prompt_version"] == v] for v in ("v1", "v2")}

    def fila(nombre, funcion):
        lineas.append(f"| {nombre} | {funcion(por_version['v1'])} | {funcion(por_version['v2'])} |")

    fila("Aciertos (manual)", lambda d: f"{sum(f['acierto'] for f in d)}/{len(d)}")
    fila("Duración media (s)", lambda d: f"{mean(f['duracion_s'] for f in d):.2f}")
    fila("Duración máxima (s)", lambda d: f"{max(f['duracion_s'] for f in d):.2f}")
    fila("Llamadas a herramientas", lambda d: sum(f["llamadas_herramientas"] for f in d))
    fila("Errores", lambda d: sum(len(f["errores"]) for f in d))
    fila("Tokens de entrada", lambda d: sum(f["tokens_entrada"] for f in d))
    fila("Tokens de salida", lambda d: sum(f["tokens_salida"] for f in d))
    fila("Tokens totales", lambda d: sum(f["tokens_totales"] for f in d))

    lineas += ["", "## Detalle por consulta", "",
               "| Consulta | v1 | v2 | Comentario |", "|---|:---:|:---:|---|"]
    for v1 in por_version["v1"]:
        v2 = next(f for f in por_version["v2"] if f["id"] == v1["id"])
        comentario = " / ".join(c for c in (v1["comentario"] and f"v1: {v1['comentario']}",
                                             v2["comentario"] and f"v2: {v2['comentario']}") if c)
        lineas.append(f"| {v1['id']} {v1['pregunta']} | {'✔' if v1['acierto'] else '✘'} | "
                      f"{'✔' if v2['acierto'] else '✘'} | {comentario} |")

    ruta = RESULTADOS / "comparacion.md"
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("\n".join(lineas))
    print(f"\nGuardado en {ruta.relative_to(CARPETA)}")


if __name__ == "__main__":
    main()
