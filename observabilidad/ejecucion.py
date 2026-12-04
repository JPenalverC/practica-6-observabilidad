# ============================================================
# EJECUCIÓN INSTRUMENTADA DE UNA CONSULTA
#
# Una sola ejecución del grafo se envía a la vez a Langfuse y a
# LangSmith (dos callbacks), con los mismos identificadores:
#   consulta_id · conversación (thread_id) · modelo · versión del prompt
# ============================================================

import sqlite3
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

from langchain_core.messages import HumanMessage
from langfuse import propagate_attributes
from langgraph.checkpoint.sqlite import SqliteSaver

from observabilidad.proteccion import seudonimo
from soporte.configuracion import crear_modelo, obtener_model_id
from soporte.grafo import LIMITE_PASOS, construir_grafo

RUTA_MEMORIA = Path(__file__).resolve().parent.parent / "memoria.db"

# Parámetros del modelo: idénticos para v1 y v2.
PARAMETROS_MODELO = {"temperature": 0}

# Ampliación opcional: alerta de latencia.
UMBRAL_LATENCIA_S = 20.0

NOMBRE_TRAZA = "consulta-soporte"


@dataclass
class ResultadoConsulta:
    consulta_id: str
    conversacion: str
    prompt_version: str
    modelo: str
    pregunta: str
    respuesta: str
    herramientas: list = field(default_factory=list)
    llamadas_herramientas: int = 0
    errores: list = field(default_factory=list)
    tokens_entrada: int = 0
    tokens_salida: int = 0
    duracion_s: float = 0.0
    alerta_latencia: bool = False
    simulacion: str = "ninguna"
    langfuse_trace_id: str = ""
    langsmith_run_id: str = ""

    @property
    def tokens_totales(self):
        return self.tokens_entrada + self.tokens_salida

    def como_dict(self):
        datos = asdict(self)
        datos["tokens_totales"] = self.tokens_totales
        return datos


def abrir_memoria(ruta=RUTA_MEMORIA):
    """Memoria persistente del chatbot (SqliteSaver)."""
    conexion = sqlite3.connect(ruta, check_same_thread=False)
    return conexion, SqliteSaver(conexion)


def construir_grafo_instrumentado(prompt, checkpointer):
    """Grafo de la práctica 5 con la versión del prompt descargada de los gestores."""
    return construir_grafo(crear_modelo(), prompt.plantilla, checkpointer)


def ejecutar_consulta(grafo, plataformas, prompt, *, pregunta, conversacion,
                      consulta_id=None, simulacion=None, etiquetas=(), usuario="usuario-demo"):
    """Ejecuta un turno del chatbot y lo registra en Langfuse y LangSmith."""

    consulta_id = consulta_id or f"q-{uuid.uuid4().hex[:12]}"
    modelo_id = obtener_model_id()
    callbacks, trace_id, run_id = plataformas.callbacks_para(consulta_id)

    etiquetas = ["practica-6", f"prompt-{prompt.etiqueta}", *etiquetas]
    if simulacion:
        etiquetas.append(f"simulacion-{simulacion}")

    metadatos = {
        "consulta_id": consulta_id,
        "conversacion": conversacion,
        "thread_id": conversacion,  # LangSmith agrupa las conversaciones por thread_id
        "modelo": modelo_id,
        **{f"modelo_{k}": v for k, v in PARAMETROS_MODELO.items()},
        **prompt.metadatos(),
        "simulacion": simulacion or "ninguna",
    }

    config = {
        "configurable": {"thread_id": conversacion, "simulacion": simulacion},
        "recursion_limit": LIMITE_PASOS,
        "callbacks": callbacks,
        "run_name": NOMBRE_TRAZA,
        "run_id": run_id,
        "tags": etiquetas,
        "metadata": metadatos,
    }

    previos = len(grafo.get_state({"configurable": {"thread_id": conversacion}}).values.get("messages", []))
    inicio = time.perf_counter()

    # propagate_attributes añade a la traza de Langfuse la sesión, el usuario
    # (seudonimizado), la versión y el prompt; este último queda enlazado a
    # cada llamada al modelo (generation).
    with propagate_attributes(
        trace_name=NOMBRE_TRAZA,
        session_id=conversacion,
        user_id=seudonimo(usuario),
        version=prompt.etiqueta,
        tags=etiquetas,
        metadata={clave: str(valor) for clave, valor in metadatos.items()},
        prompt=prompt.prompt_langfuse,
    ):
        estado = grafo.invoke({"messages": [HumanMessage(pregunta)]}, config)

    duracion = time.perf_counter() - inicio
    nuevos = estado["messages"][previos:]

    resultado = ResultadoConsulta(
        consulta_id=consulta_id,
        conversacion=conversacion,
        prompt_version=prompt.etiqueta,
        modelo=modelo_id,
        pregunta=pregunta,
        respuesta=str(estado["messages"][-1].content),
        herramientas=[f"{m.name}:{m.status}" for m in nuevos if m.type == "tool"],
        llamadas_herramientas=estado.get("llamadas_herramientas", 0),
        errores=list(estado.get("errores", [])),
        duracion_s=round(duracion, 2),
        alerta_latencia=duracion > UMBRAL_LATENCIA_S,
        simulacion=simulacion or "ninguna",
        langfuse_trace_id=trace_id,
        langsmith_run_id=str(run_id),
    )

    # Tokens de todas las llamadas al modelo del turno.
    for mensaje in nuevos:
        uso = getattr(mensaje, "usage_metadata", None) or {}
        resultado.tokens_entrada += uso.get("input_tokens", 0)
        resultado.tokens_salida += uso.get("output_tokens", 0)

    if resultado.alerta_latencia:
        print(f"  ALERTA DE LATENCIA: {duracion:.1f} s (umbral {UMBRAL_LATENCIA_S:.0f} s)")

    return resultado


def enviar_puntuaciones_automaticas(plataformas, resultado):
    """Ampliación opcional: puntuaciones automáticas sencillas en las dos plataformas."""
    plataformas.puntuar(
        trace_id=resultado.langfuse_trace_id,
        run_id=resultado.langsmith_run_id,
        nombre="latencia_ok",
        valor=0 if resultado.alerta_latencia else 1,
        comentario=f"{resultado.duracion_s} s (umbral {UMBRAL_LATENCIA_S:.0f} s)",
    )
    plataformas.puntuar(
        trace_id=resultado.langfuse_trace_id,
        run_id=resultado.langsmith_run_id,
        nombre="sin_errores",
        valor=0 if resultado.errores else 1,
        comentario="; ".join(resultado.errores) or None,
    )
