# ============================================================
# PROTECCIÓN DE DATOS EN LAS TRAZAS
# Oculta datos personales y claves ANTES de que salgan del equipo.
#   - Langfuse: Langfuse(mask=mascara_langfuse)
#   - LangSmith: Client(hide_inputs=..., hide_outputs=..., hide_metadata=...)
# ============================================================

import hashlib
import re

from pydantic import BaseModel

# Patrones de datos sensibles y su sustituto.
REGLAS = [
    # Claves de Langfuse, LangSmith y de proveedores de modelos.
    (re.compile(r"\b(?:sk-lf-|pk-lf-|lsv2_[a-z]{2}_|sk-)[A-Za-z0-9_\-]{8,}"), "[CLAVE OCULTA]"),
    # Correos electrónicos.
    (re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+"), "[EMAIL OCULTO]"),
    # DNI/NIE españoles.
    (re.compile(r"\b[XYZ]?\d{7,8}[A-HJ-NP-TV-Z]\b"), "[DNI OCULTO]"),
    # Teléfonos españoles (9 dígitos, con o sin prefijo +34).
    (re.compile(r"(?<!\d)(?:\+34[ ]?)?[6789]\d{2}[ ]?\d{3}[ ]?\d{3}(?!\d)"), "[TELEFONO OCULTO]"),
]


def ocultar_texto(texto):
    """Sustituye los datos sensibles de un texto."""
    for patron, sustituto in REGLAS:
        texto = patron.sub(sustituto, texto)
    return texto


def ocultar(datos):
    """Recorre cualquier estructura (texto, dict, lista, mensajes) y oculta los datos sensibles.

    Devuelve una copia: nunca modifica los objetos originales del grafo.
    """
    if isinstance(datos, str):
        return ocultar_texto(datos)
    if isinstance(datos, dict):
        return {clave: ocultar(valor) for clave, valor in datos.items()}
    if isinstance(datos, (list, tuple)):
        return type(datos)(ocultar(valor) for valor in datos)
    if isinstance(datos, BaseModel):
        # Mensajes de LangChain y otros objetos: se envían como diccionario.
        return ocultar(datos.model_dump())
    return datos


def mascara_langfuse(*, data, **_):
    """Función de masking con la firma que espera Langfuse."""
    return ocultar(data)


def seudonimo(identificador):
    """Identificador de usuario seudonimizado (no reversible) para las trazas."""
    return "usr-" + hashlib.sha256(identificador.encode("utf-8")).hexdigest()[:12]
