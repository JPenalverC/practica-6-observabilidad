# ============================================================
# CHATBOT INSTRUMENTADO (memoria + herramientas + trazas)
#
# Ejecutar:
#   python chat.py --conversacion cliente-ana
#   python chat.py --conversacion cliente-ana --version v1
# ============================================================

import argparse

from observabilidad.ejecucion import abrir_memoria, construir_grafo_instrumentado, ejecutar_consulta
from observabilidad.plataformas import Plataformas
from observabilidad.prompts import cargar


def main():
    argumentos = argparse.ArgumentParser(description="Chatbot de soporte instrumentado.")
    argumentos.add_argument("--conversacion", default="chat-demo", help="thread_id de la conversación")
    argumentos.add_argument("--version", choices=["v1", "v2"], default="v2", help="versión del prompt")
    opciones = argumentos.parse_args()

    plataformas = Plataformas()
    prompt = cargar(plataformas, opciones.version)
    conexion, memoria = abrir_memoria()
    grafo = construir_grafo_instrumentado(prompt, memoria)

    print(f"Prompt {prompt.etiqueta} (Langfuse v{prompt.version_langfuse} · LangSmith {prompt.commit_langsmith})")
    print(f"Conversación: {opciones.conversacion}. Escribe 'salir' para terminar.")

    try:
        while True:
            try:
                pregunta = input("\n> ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if pregunta.lower() in {"salir", "exit", "quit"}:
                break
            if not pregunta:
                continue

            r = ejecutar_consulta(grafo, plataformas, prompt, pregunta=pregunta,
                                  conversacion=opciones.conversacion, etiquetas=["chat"])
            print(f"\nAsistente: {r.respuesta}")
            print(f"  [{r.consulta_id}] {r.duracion_s} s · herramientas: {r.herramientas or 'ninguna'}"
                  f" · tokens: {r.tokens_totales} · errores: {len(r.errores)}")
    finally:
        plataformas.enviar()
        conexion.close()


if __name__ == "__main__":
    main()
