# ============================================================
# PASO 6 · Depuración: fallo simulado y retraso controlado
#
# Ejecuta dos consultas con incidentes provocados en la herramienta
# consultar_ticket y localiza, leyendo las trazas de las dos
# plataformas, qué paso (nodo/herramienta) causó cada problema.
#
# Salida: resultados/incidentes.md
#
# Ejecutar: python incidentes.py
# ============================================================

from datetime import datetime
from pathlib import Path

from observabilidad.ejecucion import abrir_memoria, construir_grafo_instrumentado, ejecutar_consulta
from observabilidad.lectura import duracion_run, observaciones_langfuse, runs_langsmith
from observabilidad.plataformas import Plataformas
from observabilidad.prompts import cargar
from soporte.herramientas import RETRASO_SIMULADO_S, SIMULACION_FALLO, SIMULACION_RETRASO

CARPETA = Path(__file__).resolve().parent
PREGUNTA = "¿Cómo va el ticket TCK-1001?"
NODOS_GRAFO = {"inicio_turno", "asistente", "herramientas", "limite"}


def analizar_langfuse(plataformas, trace_id):
    observaciones = observaciones_langfuse(plataformas, trace_id, minimo=5)
    con_error = [o for o in observaciones if o.level == "ERROR"]
    # Se busca primero el nodo del grafo más lento y después el paso
    # más lento dentro de él (llamada al modelo o herramienta).
    lentos = sorted((o for o in observaciones if not o.is_root_observation and o.latency is not None),
                    key=lambda o: o.latency, reverse=True)
    nodo = next((o for o in lentos if o.name in NODOS_GRAFO), None)
    hoja = next((o for o in lentos if o.type in ("TOOL", "GENERATION")), None)
    return observaciones, con_error, [x for x in (nodo, hoja) if x]


def analizar_langsmith(plataformas, run_id):
    runs = runs_langsmith(plataformas, run_id, minimo=5)
    con_error = [r for r in runs if r.error]
    lentos = sorted((r for r in runs if r.parent_run_id and duracion_run(r) is not None),
                    key=duracion_run, reverse=True)
    nodo = next((r for r in lentos if r.name in NODOS_GRAFO), None)
    hoja = next((r for r in lentos if r.run_type in ("tool", "llm")), None)
    return runs, con_error, [x for x in (nodo, hoja) if x]


def primera_linea(error):
    return str(error).split("Traceback")[0].splitlines()[0].strip()


def main():
    plataformas = Plataformas()
    prompt = cargar(plataformas, "v2")
    conexion, memoria = abrir_memoria()
    grafo = construir_grafo_instrumentado(prompt, memoria)
    marca = datetime.now().strftime("%Y%m%d-%H%M%S")

    ejecuciones = []
    try:
        for simulacion in (SIMULACION_FALLO, SIMULACION_RETRASO):
            conversacion = f"incidente-{marca}-{simulacion}"
            print(f"\nEjecutando con simulación '{simulacion}'...")
            r = ejecutar_consulta(grafo, plataformas, prompt, pregunta=PREGUNTA,
                                  conversacion=conversacion, consulta_id=conversacion,
                                  simulacion=simulacion, etiquetas=["incidente"])
            print(f"  Respuesta: {r.respuesta}")
            print(f"  Duración: {r.duracion_s} s · errores: {r.errores}")
            ejecuciones.append(r)
        plataformas.enviar()
    finally:
        conexion.close()

    print("\nLeyendo las trazas desde Langfuse y LangSmith (puede tardar un minuto)...")
    informe = ["# Incidentes simulados", "",
               f"Pregunta: «{PREGUNTA}» · prompt v2 · retraso simulado: {RETRASO_SIMULADO_S} s", ""]

    for r in ejecuciones:
        _, errores_lf, lentos_lf = analizar_langfuse(plataformas, r.langfuse_trace_id)
        _, errores_ls, lentos_ls = analizar_langsmith(plataformas, r.langsmith_run_id)

        informe += [f"## {r.simulacion}", "",
                    f"- consulta_id: `{r.consulta_id}`",
                    f"- Duración total: {r.duracion_s} s",
                    f"- Respuesta al usuario: {r.respuesta}",
                    f"- Langfuse: {plataformas.url_langfuse(r.langfuse_trace_id)}",
                    f"- LangSmith: {plataformas.url_langsmith(r.langsmith_run_id)}", ""]

        if r.simulacion == SIMULACION_FALLO:
            informe += ["| Plataforma | Paso con error | Mensaje |", "|---|---|---|"]
            informe += [f"| Langfuse | {o.name} ({o.type}) | {o.status_message} |" for o in errores_lf]
            informe += [f"| LangSmith | {x.name} ({x.run_type}) | {primera_linea(x.error)} |" for x in errores_ls]
        else:
            informe += ["| Plataforma | Paso más lento (nodo y paso interno) | Duración |", "|---|---|---|"]
            informe += [f"| Langfuse | {o.name} ({o.type}) | {o.latency:.2f} s |" for o in lentos_lf]
            informe += [f"| LangSmith | {x.name} ({x.run_type}) | {duracion_run(x):.2f} s |" for x in lentos_ls]
        informe.append("")

    ruta = CARPETA / "resultados" / "incidentes.md"
    ruta.parent.mkdir(exist_ok=True)
    ruta.write_text("\n".join(informe), encoding="utf-8")
    print("\n".join(informe))
    print(f"\nInforme guardado en {ruta.relative_to(CARPETA)}")


if __name__ == "__main__":
    main()
