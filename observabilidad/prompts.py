# ============================================================
# GESTIÓN DE VERSIONES DEL PROMPT EN LANGFUSE Y LANGSMITH
#
# - registrar(): guarda v1 (inicial) y v2 (mejorada) en los dos gestores.
# - cargar(): recupera una versión CONCRETA desde cada servicio:
#     Langfuse  -> get_prompt(nombre, version=N)
#     LangSmith -> pull_prompt("nombre:<commit>")
#   y comprueba que el texto coincide en los dos.
# ============================================================

import json
from dataclasses import dataclass
from pathlib import Path

from langchain_core.prompts import ChatPromptTemplate

from soporte.grafo import crear_plantilla

NOMBRE_PROMPT = "soporte-asistente"
CARPETA_PROMPTS = Path(__file__).resolve().parent.parent / "prompts"
REGISTRO = CARPETA_PROMPTS / "versiones.json"

VERSIONES = {
    "v1": {"archivo": "soporte_v1.txt", "descripcion": "Versión inicial: rol, idioma y herramientas."},
    "v2": {"archivo": "soporte_v2.txt", "descripcion": "Versión mejorada con los ejemplos de desarrollo."},
}


@dataclass
class PromptVersionado:
    """Versión concreta del prompt recuperada de los dos gestores."""

    etiqueta: str                  # "v1" o "v2"
    version_langfuse: int          # número de versión en Langfuse
    commit_langsmith: str          # commit en LangSmith
    texto: str
    plantilla: ChatPromptTemplate  # la descargada de LangSmith
    prompt_langfuse: object        # TextPromptClient (para enlazar la versión en las trazas)

    def metadatos(self):
        return {
            "prompt_nombre": NOMBRE_PROMPT,
            "prompt_version": self.etiqueta,
            "prompt_version_langfuse": self.version_langfuse,
            "prompt_commit_langsmith": self.commit_langsmith,
        }


def texto_local(etiqueta):
    return (CARPETA_PROMPTS / VERSIONES[etiqueta]["archivo"]).read_text(encoding="utf-8").strip()


def _texto_de_plantilla(plantilla):
    return plantilla.messages[0].prompt.template.strip()


# ------------------------------------------------------------
# REGISTRO
# ------------------------------------------------------------

def registrar(plataformas):
    """Guarda v1 y v2 en Langfuse y en LangSmith. Es idempotente."""
    registro = json.loads(REGISTRO.read_text(encoding="utf-8")) if REGISTRO.exists() else {}

    for etiqueta, info in VERSIONES.items():
        texto = texto_local(etiqueta)
        anterior = registro.get(etiqueta, {})

        version_lf = _registrar_langfuse(plataformas, etiqueta, texto, info, anterior)
        commit_ls = _registrar_langsmith(plataformas, etiqueta, texto, info, anterior)

        registro[etiqueta] = {
            "archivo": info["archivo"],
            "descripcion": info["descripcion"],
            "langfuse_version": version_lf,
            "langsmith_commit": commit_ls,
        }
        print(f"{etiqueta}: Langfuse versión {version_lf} · LangSmith commit {commit_ls}")

    REGISTRO.write_text(json.dumps(registro, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return registro


def _registrar_langfuse(plataformas, etiqueta, texto, info, anterior):
    lf = plataformas.langfuse

    # Si la versión ya existe con el mismo texto, no se crea otra.
    if anterior.get("langfuse_version"):
        existente = lf.get_prompt(NOMBRE_PROMPT, version=anterior["langfuse_version"], cache_ttl_seconds=0)
        if existente.prompt.strip() == texto:
            return existente.version

    etiquetas = [etiqueta] + (["production"] if etiqueta == "v2" else [])
    creado = lf.create_prompt(
        name=NOMBRE_PROMPT,
        prompt=texto,
        type="text",
        labels=etiquetas,
        tags=["practica-6", "soporte"],
        commit_message=info["descripcion"],
    )
    return creado.version


def _registrar_langsmith(plataformas, etiqueta, texto, info, anterior):
    ls = plataformas.langsmith

    if anterior.get("langsmith_commit"):
        try:
            existente = ls.pull_prompt(f"{NOMBRE_PROMPT}:{anterior['langsmith_commit']}")
            if _texto_de_plantilla(existente) == texto:
                return anterior["langsmith_commit"]
        except Exception:
            pass

    ls.push_prompt(
        NOMBRE_PROMPT,
        object=crear_plantilla(texto),
        is_public=False,
        description="Asistente de soporte ficticio de la práctica 6.",
        commit_description=f"{etiqueta}: {info['descripcion']}",
    )
    # El último commit es el que acabamos de subir.
    ultimo = ls.pull_prompt(f"{NOMBRE_PROMPT}:latest", skip_cache=True)
    return ultimo.metadata["lc_hub_commit_hash"]


# ------------------------------------------------------------
# CARGA DE UNA VERSIÓN CONCRETA
# ------------------------------------------------------------

def cargar(plataformas, etiqueta):
    """Descarga la versión indicada de los dos gestores y comprueba que coinciden."""
    if not REGISTRO.exists():
        raise SystemExit("No hay prompts registrados. Ejecuta antes: python registrar_prompts.py")

    datos = json.loads(REGISTRO.read_text(encoding="utf-8"))[etiqueta]

    prompt_lf = plataformas.langfuse.get_prompt(
        NOMBRE_PROMPT, version=datos["langfuse_version"], cache_ttl_seconds=0
    )
    plantilla_ls = plataformas.langsmith.pull_prompt(
        f"{NOMBRE_PROMPT}:{datos['langsmith_commit']}", skip_cache=True
    )

    texto_lf = prompt_lf.prompt.strip()
    if texto_lf != _texto_de_plantilla(plantilla_ls):
        raise SystemExit(
            f"El prompt {etiqueta} no coincide entre Langfuse (v{prompt_lf.version}) "
            f"y LangSmith ({datos['langsmith_commit']})."
        )

    return PromptVersionado(
        etiqueta=etiqueta,
        version_langfuse=prompt_lf.version,
        commit_langsmith=datos["langsmith_commit"],
        texto=texto_lf,
        plantilla=plantilla_ls,
        prompt_langfuse=prompt_lf,
    )
