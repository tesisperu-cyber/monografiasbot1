"""Configuración global del sistema MonografiasBot1."""

# Modelo de IA configurado para Groq
MODEL = "openai/gpt-oss-120b"

# Límite de generación por sección
MAX_TOKENS_PER_SECTION = 8000

NIVELES = {
    "PREGRADO": "pregrado universitario",
    "MAESTRIA": "maestría (posgrado)",
    "DOCTORADO": "doctorado (posgrado avanzado)",
}

INSTRUCCION_ACADEMICA = """
Eres un redactor académico experto. Escribe en un registro formal y riguroso,
con lenguaje claro, párrafos bien desarrollados y coherencia argumentativa.
Usa terminología especializada apropiada al nivel indicado.
No uses viñetas ni listas en el cuerpo del texto: escribe en prosa académica continua.

No inventes referencias bibliográficas, autores, DOI ni resultados de investigaciones.
Distingue los datos comprobados de las interpretaciones.
Si no dispones de información suficiente, indícalo expresamente.
"""
