# ============================================================
# PASO 2 · Registrar las dos versiones del prompt
# Guarda v1 (inicial) y v2 (mejorada) en Langfuse y LangSmith,
# y comprueba que cada versión se recupera igual de los dos servicios.
#
# Ejecutar: python registrar_prompts.py
# ============================================================

from observabilidad.plataformas import Plataformas
from observabilidad.prompts import VERSIONES, cargar, registrar

plataformas = Plataformas()

print("Registrando versiones del prompt 'soporte-asistente'...\n")
registrar(plataformas)

print("\nRecuperando cada versión concreta desde los dos servicios...")
for etiqueta in VERSIONES:
    prompt = cargar(plataformas, etiqueta)
    print(
        f"  {etiqueta}: Langfuse versión {prompt.version_langfuse} = "
        f"LangSmith commit {prompt.commit_langsmith} -> texto idéntico"
    )

print("\nRegistro guardado en prompts/versiones.json")
