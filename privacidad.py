# ============================================================
# PASO 7 · Protección de datos: prueba con un correo ficticio
#
# Envía una consulta con un correo y un teléfono FICTICIOS y
# comprueba, leyendo lo que ha llegado a cada plataforma, que no
# aparecen y que en su lugar está el texto de sustitución.
#
# Salida: resultados/privacidad.md
#
# Ejecutar: python privacidad.py
# ============================================================

from datetime import datetime
from pathlib import Path

from observabilidad.ejecucion import abrir_memoria, construir_grafo_instrumentado, ejecutar_consulta
from observabilidad.lectura import como_texto, observaciones_langfuse, runs_langsmith
from observabilidad.plataformas import Plataformas
from observabilidad.prompts import cargar

CARPETA = Path(__file__).resolve().parent

# Datos ficticios: dominio reservado example.com y un teléfono inventado.
CORREO = "ana.prueba@example.com"
TELEFONO = "612 345 678"
PREGUNTA = f"Hola, soy Ana ({CORREO}, tel. {TELEFONO}). ¿Cómo va mi ticket TCK-1003?"


def main():
    plataformas = Plataformas()
    prompt = cargar(plataformas, "v2")
    conexion, memoria = abrir_memoria()
    grafo = construir_grafo_instrumentado(prompt, memoria)
    conversacion = f"privacidad-{datetime.now().strftime('%Y%m%d-%H%M%S')}"

    try:
        r = ejecutar_consulta(grafo, plataformas, prompt, pregunta=PREGUNTA,
                              conversacion=conversacion, consulta_id=conversacion,
                              etiquetas=["privacidad"])
        plataformas.enviar()
    finally:
        conexion.close()

    print(f"Respuesta: {r.respuesta}")
    print("Leyendo lo que ha llegado a cada plataforma...")

    texto_lf = como_texto(observaciones_langfuse(plataformas, r.langfuse_trace_id, minimo=5))
    texto_ls = como_texto(runs_langsmith(plataformas, r.langsmith_run_id, minimo=5))

    filas = []
    for plataforma, texto in (("Langfuse", texto_lf), ("LangSmith", texto_ls)):
        filas.append((
            plataforma,
            CORREO in texto,
            TELEFONO in texto,
            texto.count("[EMAIL OCULTO]"),
            texto.count("[TELEFONO OCULTO]"),
        ))

    informe = [
        "# Prueba de protección de datos", "",
        f"Consulta enviada: «{PREGUNTA}»", "",
        "| Plataforma | ¿Aparece el correo? | ¿Aparece el teléfono? | [EMAIL OCULTO] | [TELEFONO OCULTO] |",
        "|---|---|---|---|---|",
    ]
    for plataforma, correo, telefono, n_email, n_tel in filas:
        informe.append(f"| {plataforma} | {'SÍ (fallo)' if correo else 'No'} | "
                       f"{'SÍ (fallo)' if telefono else 'No'} | {n_email} | {n_tel} |")
    informe += ["",
                f"- Langfuse: {plataformas.url_langfuse(r.langfuse_trace_id)}",
                f"- LangSmith: {plataformas.url_langsmith(r.langsmith_run_id)}"]

    correcto = all(not c and not t and e > 0 for _, c, t, e, _ in filas)
    informe += ["", f"Resultado: {'OCULTO en las dos plataformas' if correcto else 'REVISAR: hay datos sin ocultar'}"]

    ruta = CARPETA / "resultados" / "privacidad.md"
    ruta.parent.mkdir(exist_ok=True)
    ruta.write_text("\n".join(informe) + "\n", encoding="utf-8")
    print("\n".join(informe))


if __name__ == "__main__":
    main()
