# ============================================================
# CONEXIÓN CON LANGFUSE Y LANGSMITH
# Las claves, regiones y proyectos se leen de variables de entorno (.env).
# ============================================================

import os
import uuid
import warnings

from dotenv import load_dotenv
from langchain_core.tracers import LangChainTracer
from langfuse import Langfuse
from langfuse.langchain import CallbackHandler
from langsmith import Client

from observabilidad.proteccion import mascara_langfuse, ocultar

load_dotenv()

# LangSmith 0.16 marca como obsoletas las lecturas síncronas (read_run, list_runs,
# get_run_url) a partir del 31/01/2027; su sustituto solo existe en versión asíncrona.
# Se mantienen porque funcionan con la versión fijada en requirements.lock.
warnings.filterwarnings("ignore", message=r".*deprecated and will be removed after Jan 31, 2027.*")

VARIABLES_OBLIGATORIAS = [
    "LANGFUSE_PUBLIC_KEY",
    "LANGFUSE_SECRET_KEY",
    "LANGFUSE_BASE_URL",
    "LANGSMITH_API_KEY",
    "LANGSMITH_ENDPOINT",
    "LANGSMITH_PROJECT",
]


def comprobar_variables():
    """Comprueba que existen las variables. Nunca muestra sus valores."""
    faltan = [nombre for nombre in VARIABLES_OBLIGATORIAS if not os.getenv(nombre, "").strip()]
    if faltan:
        raise SystemExit(f"Faltan variables en .env: {', '.join(faltan)}")


class Plataformas:
    """Clientes de Langfuse y LangSmith con la protección de datos activada."""

    def __init__(self):
        comprobar_variables()

        # Desactivamos el trazado automático de LangSmith por variables de entorno:
        # el trazado se hace con un tracer explícito para no duplicar registros.
        os.environ["LANGSMITH_TRACING"] = "false"
        os.environ["LANGCHAIN_TRACING_V2"] = "false"

        # Langfuse: el masking se aplica a input, output y metadata antes de enviar.
        self.langfuse = Langfuse(mask=mascara_langfuse)

        # LangSmith: transformación de inputs, outputs y metadata antes de enviar.
        self.langsmith = Client(
            hide_inputs=ocultar,
            hide_outputs=ocultar,
            hide_metadata=ocultar,
        )
        self.proyecto_langsmith = os.environ["LANGSMITH_PROJECT"]

    # --------------------------------------------------------
    def comprobar_conexion(self):
        """Devuelve True/False por plataforma sin mostrar ninguna clave."""
        estado = {}
        try:
            estado["langfuse"] = bool(self.langfuse.auth_check())
        except Exception:
            estado["langfuse"] = False
        try:
            next(iter(self.langsmith.list_projects(limit=1)), None)
            estado["langsmith"] = True
        except Exception:
            estado["langsmith"] = False
        return estado

    # --------------------------------------------------------
    def callbacks_para(self, consulta_id):
        """Callbacks de una ejecución: los dos trazadores comparten el consulta_id.

        - Langfuse: el trace_id se deriva del consulta_id (determinista).
        - LangSmith: el run_id raíz se deriva también del consulta_id.
        Así la misma consulta se localiza en las dos plataformas.
        """
        trace_id_langfuse = Langfuse.create_trace_id(seed=consulta_id)
        run_id_langsmith = uuid.uuid5(uuid.NAMESPACE_URL, f"practica6/{consulta_id}")

        callbacks = [
            CallbackHandler(trace_context={"trace_id": trace_id_langfuse}),
            LangChainTracer(project_name=self.proyecto_langsmith, client=self.langsmith),
        ]
        return callbacks, trace_id_langfuse, run_id_langsmith

    # --------------------------------------------------------
    def url_langfuse(self, trace_id):
        return self.langfuse.get_trace_url(trace_id=trace_id)

    def url_langsmith(self, run_id):
        try:
            run = self.langsmith.read_run(run_id)
            return self.langsmith.get_run_url(run=run, project_name=self.proyecto_langsmith)
        except Exception:
            return None

    def puntuar(self, *, trace_id, run_id, nombre, valor, comentario=None):
        """Envía la misma puntuación a Langfuse (score) y a LangSmith (feedback)."""
        self.langfuse.create_score(
            trace_id=trace_id, name=nombre, value=float(valor),
            data_type="NUMERIC", comment=comentario,
        )
        self.langsmith.create_feedback(
            run_id=run_id, key=nombre, score=float(valor), comment=comentario,
            session_id=self._id_proyecto_langsmith(),
        )

    def _id_proyecto_langsmith(self):
        """LangSmith pide indicar el proyecto (session_id) al que pertenece la traza puntuada."""
        if not hasattr(self, "_proyecto_id"):
            self._proyecto_id = self.langsmith.read_project(project_name=self.proyecto_langsmith).id
        return self._proyecto_id

    def enviar(self):
        """Fuerza el envío de los datos pendientes a las dos plataformas."""
        self.langfuse.flush()
        self.langsmith.flush()
