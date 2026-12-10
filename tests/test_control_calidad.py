import unittest

from agents.control_calidad import AgenteControlCalidad


class TestControlCalidad(unittest.TestCase):
    def setUp(self):
        self.agente = AgenteControlCalidad()

    def test_detecta_inconsistencias_de_estructura_y_muestra(self):
        secciones = {
            "introduccion": (
                "El primer capítulo presenta la teoría. El segundo capítulo aborda factores. "
                "El tercer capítulo desarrolla aplicaciones. La investigación se realizó "
                "en una empresa del sector manufacturero, en Colombia, con una muestra de 150 empleados."
            ),
            "desarrollo": (
                "CAPÍTULO 1: Marco teórico\n1.1 Conceptos\n"
                "CAPÍTULO 2: Factores\n1.1 Antecedentes\n"
                "En el desarrollo se describe una empresa del sector servicios.\n"
            ),
            "conclusiones": (
                "La muestra estuvo conformada por 312 empleados. "
                "Los resultados fueron estadísticamente significativos."
            ),
            "referencias": "Organ, D. W. (1988). Organizational citizenship behavior.",
        }
        antes = dict(secciones)
        informe = self.agente.auditar(secciones, {})
        codigos = {h["codigo"] for h in informe["hallazgos"]}

        self.assertIn("CAPITULOS_INTRO_DESARROLLO", codigos)
        self.assertIn("TAMANOS_MUESTRA_DIVERGENTES", codigos)
        self.assertIn("SUBCAPITULOS_REPETIDOS", codigos)
        self.assertIn("RESULTADOS_REQUIEREN_RESPALDO", codigos)
        self.assertIn("CONTEXTO_SECTORIAL_DIVERGENTE", codigos)
        self.assertEqual(secciones, antes, "La auditoría no debe modificar las secciones.")
        self.assertFalse(informe["correcciones_automaticas"])
        self.assertTrue(informe["aprobacion_humana_requerida"])

    def test_no_marca_citas_con_referencias_coincidentes(self):
        secciones = {
            "introduccion": "La teoría de intercambio es relevante (Blau, 1964).",
            "desarrollo": "Blau (1964) desarrolló este enfoque.",
            "conclusiones": "El marco conceptual ayuda a interpretar el tema.",
            "referencias": "Blau, P. M. (1964). Exchange and power in social life. Wiley.",
        }
        informe = self.agente.auditar(secciones, {})
        codigos = {h["codigo"] for h in informe["hallazgos"]}
        self.assertNotIn("CITAS_SIN_REFERENCIA_DETECTADA", codigos)

    def test_seccion_vacia_se_reporta(self):
        informe = self.agente.auditar(
            {"introduccion": "", "desarrollo": "", "conclusiones": "", "referencias": ""},
            {},
        )
        self.assertEqual(informe["resumen"]["criticos"], 4)


if __name__ == "__main__":
    unittest.main()
