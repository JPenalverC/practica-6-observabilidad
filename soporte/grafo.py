# ============================================================
# GRAFO DEL ASISTENTE DE SOPORTE
#
#   START -> inicio_turno -> asistente --(¿herramienta?)--> herramientas -> asistente
#                                 |
#                                 +--(límite agotado)--> limite -> END
#                                 +--(respuesta directa)----------> END
# ============================================================

from typing import Literal

from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from soporte.estado import EstadoSoporte
from soporte.herramientas import (
    HERRAMIENTAS,
    HERRAMIENTAS_POR_NOMBRE,
    ArgumentoInvalido,
)

# Máximo de llamadas a herramientas en un mismo turno.
MAX_LLAMADAS_POR_TURNO = 2

# Límite de seguridad de LangGraph: número máximo de pasos por ejecución.
# Con 2 llamadas por turno el grafo nunca necesita más de 7 pasos.
LIMITE_PASOS = 12

MENSAJE_LIMITE = (
    "He alcanzado el límite de consultas que puedo hacer en un mismo mensaje. "
    "¿Puedes concretar un poco más tu petición?"
)

MENSAJE_FALLO_MODELO = (
    "Lo siento, ahora mismo no puedo procesar tu consulta. "
    "Inténtalo de nuevo en unos minutos."
)


def crear_plantilla(instrucciones):
    """Plantilla de chat: instrucciones de sistema + historial de la conversación."""
    return ChatPromptTemplate.from_messages([
        ("system", instrucciones),
        MessagesPlaceholder("messages"),
    ])


def construir_grafo(modelo, plantilla, checkpointer=None):
    """Construye y compila el grafo.

    modelo: cualquier modelo de chat de LangChain con soporte de herramientas.
    plantilla: ChatPromptTemplate con las instrucciones. En la práctica 6 se
        descarga de Langfuse o LangSmith en una versión concreta.
    checkpointer: memoria persistente (por ejemplo SqliteSaver) o None.
    """

    # La plantilla y el modelo forman la llamada al modelo de cada turno.
    cadena_asistente = plantilla | modelo.bind_tools(HERRAMIENTAS)

    # --------------------------------------------------------
    # NODO 1: inicio del turno
    # --------------------------------------------------------
    def inicio_turno(state: EstadoSoporte) -> dict:
        # El límite de herramientas y los errores son por turno.
        return {"llamadas_herramientas": 0, "errores": []}

    # --------------------------------------------------------
    # NODO 2: asistente (llamada al modelo)
    # --------------------------------------------------------
    def asistente(state: EstadoSoporte, config: RunnableConfig) -> dict:
        try:
            respuesta = cadena_asistente.invoke({"messages": state["messages"]}, config)
        except Exception as error:
            # Si el modelo falla, terminamos con un mensaje controlado.
            return {
                "messages": [AIMessage(MENSAJE_FALLO_MODELO)],
                "errores": state["errores"] + [
                    f"Fallo del modelo: {type(error).__name__}: {error}"
                ],
            }

        return {"messages": [respuesta]}

    # --------------------------------------------------------
    # CONEXIÓN CONDICIONAL: ¿herramienta, límite o fin?
    # --------------------------------------------------------
    def decidir_ruta(state: EstadoSoporte) -> Literal["herramientas", "limite", "__end__"]:
        ultimo = state["messages"][-1]

        # El modelo puede responder: terminamos.
        if not getattr(ultimo, "tool_calls", None):
            return END

        # El modelo pide otra herramienta, pero ya no quedan llamadas.
        if state["llamadas_herramientas"] >= MAX_LLAMADAS_POR_TURNO:
            return "limite"

        return "herramientas"

    # --------------------------------------------------------
    # NODO 3: herramientas (ejecución validada)
    # --------------------------------------------------------
    def herramientas(state: EstadoSoporte, config: RunnableConfig) -> dict:
        ultimo = state["messages"][-1]
        disponibles = MAX_LLAMADAS_POR_TURNO - state["llamadas_herramientas"]
        ejecutadas = 0
        errores = list(state["errores"])
        resultados = []

        for llamada in ultimo.tool_calls:
            nombre = llamada["name"]

            # Cada llamada solicitada debe recibir una respuesta.
            if ejecutadas >= disponibles:
                contenido = "No ejecutada: se ha alcanzado el límite de llamadas del turno."
                errores.append(f"{nombre}: límite de {MAX_LLAMADAS_POR_TURNO} llamadas alcanzado")
                resultados.append(_resultado(llamada, contenido, "error"))
                continue

            ejecutadas += 1
            herramienta = HERRAMIENTAS_POR_NOMBRE.get(nombre)

            # El modelo solo puede usar las herramientas registradas.
            if herramienta is None:
                contenido = f"Error: la herramienta '{nombre}' no existe."
                errores.append(f"Herramienta desconocida: {nombre}")
                resultados.append(_resultado(llamada, contenido, "error"))
                continue

            try:
                # Ejecutamos la función Python registrada, nunca código del modelo.
                # Pasamos la configuración: así la herramienta aparece como un
                # paso propio dentro de la traza y recibe la simulación de incidentes.
                contenido = herramienta.invoke(llamada["args"], config)
                estado = "success"

            except (ArgumentoInvalido, ValidationError) as error:
                contenido = f"Error: argumentos no válidos. {_resumir(error)}"
                estado = "error"
                errores.append(f"{nombre}: argumento inválido {llamada['args']}")

            except Exception as error:
                contenido = "Error: la herramienta no está disponible en este momento."
                estado = "error"
                errores.append(f"{nombre}: fallo {type(error).__name__}: {error}")

            resultados.append(_resultado(llamada, contenido, estado))

        return {
            "messages": resultados,
            "llamadas_herramientas": state["llamadas_herramientas"] + ejecutadas,
            "errores": errores,
        }

    # --------------------------------------------------------
    # NODO 4: límite agotado (terminación controlada)
    # --------------------------------------------------------
    def limite(state: EstadoSoporte) -> dict:
        ultimo = state["messages"][-1]

        # Respondemos a las llamadas pendientes para dejar
        # el historial consistente en los siguientes turnos.
        pendientes = [
            _resultado(llamada, "No ejecutada: límite de llamadas del turno alcanzado.", "error")
            for llamada in ultimo.tool_calls
        ]

        return {
            "messages": pendientes + [AIMessage(MENSAJE_LIMITE)],
            "errores": state["errores"] + [
                f"Límite de {MAX_LLAMADAS_POR_TURNO} llamadas a herramientas agotado"
            ],
        }

    # --------------------------------------------------------
    # CONSTRUCCIÓN DEL GRAFO
    # --------------------------------------------------------
    constructor = StateGraph(EstadoSoporte)

    constructor.add_node("inicio_turno", inicio_turno)
    constructor.add_node("asistente", asistente)
    constructor.add_node("herramientas", herramientas)
    constructor.add_node("limite", limite)

    constructor.add_edge(START, "inicio_turno")
    constructor.add_edge("inicio_turno", "asistente")
    constructor.add_conditional_edges("asistente", decidir_ruta)
    constructor.add_edge("herramientas", "asistente")
    constructor.add_edge("limite", END)

    return constructor.compile(checkpointer=checkpointer)


def _resultado(llamada, contenido, estado):
    """Crea el mensaje con el resultado de una llamada a herramienta."""
    return ToolMessage(
        content=contenido,
        tool_call_id=llamada["id"],
        name=llamada["name"],
        status=estado,
    )


def _resumir(error):
    """Mensaje de error breve y legible para el modelo."""
    if isinstance(error, ValidationError):
        return "Revisa el nombre y el tipo de los argumentos."
    return str(error)
