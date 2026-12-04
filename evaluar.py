# ============================================================
# PASO 4 · Comparar v1 y v2 con las mismas 10 consultas
#
# Mismo modelo y mismos parámetros para las dos versiones.
# Cada ejecución se envía a Langfuse y LangSmith a la vez.
# Registra duración, llamadas a herramientas, errores y tokens.
#
# Salidas:
#   resultados/evaluacion.json     (todo el detalle, con IDs de traza)
#   resultados/evaluacion.csv      (tabla para revisar)
#   resultados/revision_manual.csv (plantilla para la evaluación manual)
#
# Ejecutar: python evaluar.py
# ============================================================

import csv
import json
from datetime import datetime
from pathlib import Path
from statistics import mean

from observabilidad.ejecucion import (
    PARAMETROS_MODELO,
    abrir_memoria,
    construir_grafo_instrumentado,
    ejecutar_consulta,
    enviar_puntuaciones_automaticas,
)
from observabilidad.plataformas import Plataformas
from observabilidad.prompts import cargar
from soporte.configuracion import obtener_model_id

CARPETA = Path(__file__).resolve().parent
RESULTADOS = CARPETA / "resultados"
VERSIONES = ["v1", "v2"]


def comprobacion_herramientas(consulta, usadas):
    """Ayuda para el criterio C2 (la decisión final es manual)."""
    nombres = {u.split(":")[0] for u in usadas}
    permitidas = set(consulta["herramientas_permitidas"])
    obligatoria = consulta["herramienta_obligatoria"]
    return nombres <= permitidas and (obligatoria is None or obligatoria in nombres)


def main():
    consultas = json.loads((CARPETA / "evaluacion" / "consultas.json").read_text(encoding="utf-8"))["consultas"]
    ronda = datetime.now().strftime("%Y%m%d-%H%M%S")
    RESULTADOS.mkdir(exist_ok=True)

    plataformas = Plataformas()
    conexion, memoria = abrir_memoria()
    filas = []
    ejecutados = []

    print(f"Ronda {ronda} · modelo {obtener_model_id()} · parámetros {PARAMETROS_MODELO}")

    try:
        for etiqueta in VERSIONES:
            prompt = cargar(plataformas, etiqueta)
            grafo = construir_grafo_instrumentado(prompt, memoria)
            print(f"\n=== Prompt {etiqueta} (Langfuse v{prompt.version_langfuse} · LangSmith {prompt.commit_langsmith})")

            for consulta in consultas:
                conversacion = f"eval-{ronda}-{etiqueta}-{consulta['id']}"

                # Turnos previos de la conversación (para las preguntas que dependen de la memoria).
                for i, previo in enumerate(consulta.get("contexto", [])):
                    ejecutar_consulta(grafo, plataformas, prompt, pregunta=previo, conversacion=conversacion,
                                      consulta_id=f"{conversacion}-contexto{i + 1}",
                                      etiquetas=["evaluacion", "contexto", consulta["id"]])

                r = ejecutar_consulta(grafo, plataformas, prompt, pregunta=consulta["pregunta"],
                                      conversacion=conversacion, consulta_id=conversacion,
                                      etiquetas=["evaluacion", consulta["id"]])

                fila = r.como_dict()
                fila.update({
                    "id": consulta["id"],
                    "ronda": ronda,
                    "esperado": consulta["esperado"],
                    "ayuda_herramienta_ok": comprobacion_herramientas(consulta, r.herramientas),
                    "ayuda_palabras_clave": all(p.lower() in r.respuesta.lower() for p in consulta["palabras_clave"]),
                })
                filas.append(fila)
                print(f"  {consulta['id']} {r.duracion_s:6.2f} s · herramientas {r.herramientas or '-'}"
                      f" · tokens {r.tokens_totales} · {r.respuesta[:70]!r}")

                ejecutados.append(r)

        # Primero se envían las trazas; después, las puntuaciones que las referencian.
        plataformas.enviar()
        for r in ejecutados:
            enviar_puntuaciones_automaticas(plataformas, r)
        plataformas.enviar()

    finally:
        conexion.close()

    guardar(filas)
    resumen(filas)


def guardar(filas):
    (RESULTADOS / "evaluacion.json").write_text(
        json.dumps(filas, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    columnas = ["id", "prompt_version", "pregunta", "respuesta", "herramientas", "llamadas_herramientas",
                "errores", "tokens_entrada", "tokens_salida", "tokens_totales", "duracion_s",
                "ayuda_herramienta_ok", "ayuda_palabras_clave", "consulta_id",
                "langfuse_trace_id", "langsmith_run_id"]
    with open(RESULTADOS / "evaluacion.csv", "w", newline="", encoding="utf-8-sig") as f:
        escritor = csv.DictWriter(f, fieldnames=columnas, extrasaction="ignore", delimiter=";")
        escritor.writeheader()
        for fila in filas:
            escritor.writerow({**fila, "herramientas": ", ".join(fila["herramientas"]),
                               "errores": "; ".join(fila["errores"])})

    # Plantilla de revisión manual (criterios en evaluacion/criterios.md).
    with open(RESULTADOS / "revision_manual.csv", "w", newline="", encoding="utf-8-sig") as f:
        escritor = csv.writer(f, delimiter=";")
        escritor.writerow(["id", "prompt_version", "pregunta", "esperado", "herramientas", "respuesta",
                           "C1_responde", "C2_herramienta", "C3_no_inventa", "acierto", "comentario"])
        for fila in filas:
            escritor.writerow([fila["id"], fila["prompt_version"], fila["pregunta"], fila["esperado"],
                               ", ".join(fila["herramientas"]), fila["respuesta"], "", "", "", "", ""])


def resumen(filas):
    print("\nResumen por versión (mismo modelo y parámetros):")
    print(f"{'Versión':8} {'Duración media':>15} {'Llamadas herram.':>17} {'Errores':>8} {'Tokens totales':>15}")
    for etiqueta in VERSIONES:
        datos = [f for f in filas if f["prompt_version"] == etiqueta]
        print(f"{etiqueta:8} {mean(f['duracion_s'] for f in datos):>13.2f} s"
              f" {sum(f['llamadas_herramientas'] for f in datos):>17}"
              f" {sum(len(f['errores']) for f in datos):>8}"
              f" {sum(f['tokens_totales'] for f in datos):>15}")
    print("\nDetalle: resultados/evaluacion.csv · Revisión manual: resultados/revision_manual.csv")


if __name__ == "__main__":
    main()
