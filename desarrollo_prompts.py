# ============================================================
# DESARROLLO DE PROMPTS
# Ejecuta los ejemplos de desarrollo con un borrador de prompt
# (archivo local) para detectar fallos antes de fijar la versión.
# No envía trazas: es la fase de trabajo previa a la evaluación.
#
# Ejecutar: python desarrollo_prompts.py prompts/soporte_v1.txt
# ============================================================

import json
import sys
from pathlib import Path

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import MemorySaver

from soporte.configuracion import crear_modelo
from soporte.grafo import LIMITE_PASOS, construir_grafo, crear_plantilla

CARPETA = Path(__file__).resolve().parent


def main():
    ruta_prompt = Path(sys.argv[1] if len(sys.argv) > 1 else "prompts/soporte_v1.txt")
    instrucciones = ruta_prompt.read_text(encoding="utf-8")
    ejemplos = json.loads((CARPETA / "evaluacion" / "desarrollo.json").read_text(encoding="utf-8"))

    grafo = construir_grafo(crear_modelo(), crear_plantilla(instrucciones), MemorySaver())
    print(f"Borrador: {ruta_prompt.name}\n")

    for ejemplo in ejemplos["ejemplos"]:
        config = {"configurable": {"thread_id": ejemplo["id"]}, "recursion_limit": LIMITE_PASOS}
        estado = grafo.invoke({"messages": [HumanMessage(ejemplo["pregunta"])]}, config)
        herramientas = [m.name for m in estado["messages"] if m.type == "tool"]
        print(f"[{ejemplo['id']}] {ejemplo['pregunta']}")
        print(f"  Esperado:     {ejemplo['esperado']}")
        print(f"  Herramientas: {herramientas or 'ninguna'}")
        print(f"  Respuesta:    {estado['messages'][-1].content}\n")


if __name__ == "__main__":
    main()
