# ============================================================
# PASO 3 · Configurar el precio del modelo
#
# qwen2.5 se ejecuta en local con Ollama: el coste real por token es 0.
# Las plataformas no conocen este modelo, así que sin esta configuración
# el coste aparece VACÍO. Se declara el precio real (0), sin inventar datos.
#
# - Langfuse: se intenta crear por API; si las claves del proyecto no
#   tienen permiso (models:CUD), se muestran los pasos para la web.
# - LangSmith: el precio se configura en la web.
#
# Ejecutar: python configurar_precios.py
# ============================================================

import re

from observabilidad.plataformas import Plataformas
from soporte.configuracion import obtener_model_id

modelo_id = obtener_model_id()
patron = f"(?i)^{re.escape(modelo_id)}$"
# El nombre debe ser exactamente el del modelo: las webs generan el patrón a partir de él.
nombre = modelo_id

plataformas = Plataformas()
modelos = plataformas.langfuse.api.models

if any(m.model_name == nombre for m in modelos.list(limit=100).data):
    print(f"Langfuse: el modelo '{nombre}' ya tiene precio configurado.")
else:
    try:
        modelos.create(model_name=nombre, match_pattern=patron, unit="TOKENS",
                       input_price=0.0, output_price=0.0)
        print(f"Langfuse: creado '{nombre}' con precio 0 por token.")
    except Exception as error:
        print(f"Langfuse: no se puede crear por API ({type(error).__name__}). Configúralo en la web:")
        print(f"""  1. Abre cloud.langfuse.com > tu proyecto > Settings > Models.
  2. Pulsa "Add model definition" y rellena:
       Model name:     {nombre}
       Match pattern:  {patron}
       Precio de input y output: 0 (por token)
  3. Guarda. Las trazas nuevas calcularán el coste (0 $).""")

print(f"""
LangSmith (configuración en la web):
  1. Abre smith.langchain.com > Settings > Model Pricing.
  2. Pulsa "+ Model" y rellena:
       Model name:     {nombre}
       Match pattern:  ^{re.escape(modelo_id)}$
       Provider:       ollama
       Input price:    0
       Output price:   0
  3. Guarda. Las trazas nuevas mostrarán el coste (0 $).
""")
