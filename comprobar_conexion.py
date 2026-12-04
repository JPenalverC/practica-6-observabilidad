# ============================================================
# PASO 1 · Comprobar la conexión con Langfuse y LangSmith
# No muestra ninguna clave: solo si la conexión funciona.
#
# Ejecutar: python comprobar_conexion.py
# ============================================================

import os

from observabilidad.plataformas import Plataformas
from soporte.configuracion import obtener_model_id

plataformas = Plataformas()
estado = plataformas.comprobar_conexion()

print(f"Modelo (MODEL_ID):   {obtener_model_id()}")
print(f"Langfuse ({os.environ['LANGFUSE_BASE_URL']}): {'OK' if estado['langfuse'] else 'ERROR'}")
print(f"LangSmith ({os.environ['LANGSMITH_ENDPOINT']}): {'OK' if estado['langsmith'] else 'ERROR'}")
print(f"Proyecto LangSmith:  {plataformas.proyecto_langsmith}")

if not all(estado.values()):
    raise SystemExit("\nRevisa las claves y la región (URL) en el archivo .env.")
