# ============================================================
# PRUEBAS DE LA INSTRUMENTACIÓN (sin red ni claves)
# Masking de datos, incidentes simulados y enlace con el prompt.
# ============================================================

import unittest
from unittest.mock import patch

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import MemorySaver

from observabilidad.proteccion import mascara_langfuse, ocultar, ocultar_texto, seudonimo
from soporte.grafo import LIMITE_PASOS, construir_grafo, crear_plantilla
from soporte.herramientas import (
    SIMULACION_FALLO,
    SIMULACION_RETRASO,
    consultar_ticket,
)
from tests.modelo_simulado import ModeloSimulado, pedir_herramienta, responder


class TestProteccionDeDatos(unittest.TestCase):

    def test_oculta_correos(self):
        texto = ocultar_texto("Escribe a ana.prueba@example.com o a j.p+test@correo.example.es")
        self.assertNotIn("@", texto)
        self.assertEqual(texto.count("[EMAIL OCULTO]"), 2)

    def test_oculta_telefonos_y_dni(self):
        texto = ocultar_texto("Llama al 612 345 678 o al +34 912345678. DNI 12345678Z")
        self.assertNotIn("612 345 678", texto)
        self.assertNotIn("912345678", texto)
        self.assertNotIn("12345678Z", texto)

    def test_oculta_claves_de_api(self):
        texto = ocultar_texto("claves sk-lf-1234567890abcdef pk-lf-abcdef123456 lsv2_pt_0123456789abcdef")
        self.assertEqual(texto.count("[CLAVE OCULTA]"), 3)

    def test_no_altera_datos_del_negocio(self):
        texto = "El ticket TCK-1001 se actualizó el 2026-12-01."
        self.assertEqual(ocultar_texto(texto), texto)

    def test_recorre_estructuras_y_mensajes_sin_modificar_el_original(self):
        mensaje = HumanMessage("Soy ana.prueba@example.com")
        datos = {"messages": [mensaje], "extra": ("tel 612345678",)}

        resultado = ocultar(datos)

        self.assertIn("[EMAIL OCULTO]", resultado["messages"][0]["content"])
        self.assertEqual(resultado["extra"], ("tel [TELEFONO OCULTO]",))
        self.assertEqual(mensaje.content, "Soy ana.prueba@example.com")

    def test_firma_de_la_mascara_de_langfuse(self):
        self.assertEqual(mascara_langfuse(data="x@example.com"), "[EMAIL OCULTO]")

    def test_seudonimo_estable_y_no_reversible(self):
        self.assertEqual(seudonimo("ana"), seudonimo("ana"))
        self.assertNotEqual(seudonimo("ana"), seudonimo("luis"))
        self.assertNotIn("ana", seudonimo("ana"))


class TestIncidentesSimulados(unittest.TestCase):

    def test_config_no_forma_parte_del_esquema_de_la_herramienta(self):
        # El modelo solo ve ticket_id: la simulación no la puede activar el modelo.
        self.assertEqual(list(consultar_ticket.args), ["ticket_id"])

    def test_fallo_simulado(self):
        config = {"configurable": {"simulacion": SIMULACION_FALLO}}
        with self.assertRaises(ConnectionError):
            consultar_ticket.invoke({"ticket_id": "TCK-1001"}, config)

    def test_retraso_simulado(self):
        config = {"configurable": {"simulacion": SIMULACION_RETRASO}}
        with patch("soporte.herramientas.time.sleep") as espera:
            resultado = consultar_ticket.invoke({"ticket_id": "TCK-1001"}, config)
        espera.assert_called_once()
        self.assertIn("Estado: en curso", resultado)

    def test_el_grafo_controla_el_fallo_simulado(self):
        modelo = ModeloSimulado(respuestas=[
            pedir_herramienta("consultar_ticket", {"ticket_id": "TCK-1001"}),
            responder("El servicio de tickets no está disponible."),
        ])
        grafo = construir_grafo(modelo, crear_plantilla("Pruebas."), MemorySaver())
        config = {"configurable": {"thread_id": "t", "simulacion": SIMULACION_FALLO},
                  "recursion_limit": LIMITE_PASOS}

        estado = grafo.invoke({"messages": [HumanMessage("¿Cómo va TCK-1001?")]}, config)

        resultado = [m for m in estado["messages"] if isinstance(m, ToolMessage)][0]
        self.assertEqual(resultado.status, "error")
        self.assertIn("ConnectionError", estado["errores"][0])
        self.assertIsInstance(estado["messages"][-1], AIMessage)


class TestPlantilla(unittest.TestCase):

    def test_el_modelo_recibe_las_instrucciones_de_la_version(self):
        modelo = ModeloSimulado(respuestas=[responder("Hola.")])
        grafo = construir_grafo(modelo, crear_plantilla("INSTRUCCIONES V2"), MemorySaver())

        grafo.invoke({"messages": [HumanMessage("Hola")]}, {"configurable": {"thread_id": "t"}})

        primer_mensaje = modelo.recibidos[0][0]
        self.assertEqual(primer_mensaje.type, "system")
        self.assertEqual(primer_mensaje.content, "INSTRUCCIONES V2")


if __name__ == "__main__":
    unittest.main(verbosity=2)
