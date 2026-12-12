"""Agente de referencias bibliográficas con restricciones contra referencias inventadas.

El agente solo puede formatear registros recuperados por los buscadores. No debe
completar metadatos ausentes ni añadir referencias por iniciativa propia.
"""

import re
import unicodedata

from agents.base import AgenteBase


_PLACEHOLDERS_AUTORES = {
    "", "autor desconocido", "unknown author", "web", "sin autor",
    "no author", "wikipedia", "nan", "none", "null",
}
_PLACEHOLDERS_ANIO = {"", "s.f.", "sf", "n.d.", "nd", "unknown", "desconocido", "none", "null"}


def _normalizar(texto: str) -> str:
    """Normaliza texto para comparar títulos sin depender de mayúsculas o tildes."""
    texto = unicodedata.normalize("NFKD", str(texto or ""))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", texto.lower()).strip()


def _es_wikipedia(fuente: dict) -> bool:
    if fuente.get("es_wikipedia"):
        return True
    identificadores = " ".join(
        str(fuente.get(k, "")) for k in ("fuente", "url", "titulo")
    ).lower()
    return "wikipedia" in identificadores


def _metadatos_minimos(fuente: dict) -> bool:
    """Solo admite registros con título, autor identificable y año identificable."""
    titulo = str(fuente.get("titulo", "")).strip()
    autores = str(fuente.get("autores", "")).strip().lower()
    anio = str(fuente.get("anio", "")).strip().lower()
    return bool(
        titulo
        and autores not in _PLACEHOLDERS_AUTORES
        and anio not in _PLACEHOLDERS_ANIO
        and re.search(r"\b(19|20)\d{2}\b", anio)
    )


class AgenteReferencias(AgenteBase):
    def __init__(self, client):
        super().__init__(client, "AgenteReferencias")

    def generar(self, contexto: dict) -> str:
        tema = contexto.get("tema", "tema no especificado")
        nivel = self._nivel_descripcion(contexto.get("nivel", ""))
        fuentes = contexto.get("fuentes", []) or []

        # No incluir Wikipedia ni registros sin autor/año identificables en la
        # bibliografía. Se contabilizan para informar la limitación al usuario.
        candidatas = []
        omitidas = []
        vistas = set()
        for fuente in fuentes:
            if not isinstance(fuente, dict):
                continue
            titulo = str(fuente.get("titulo", "")).strip()
            if not titulo:
                continue
            clave = _normalizar(titulo)
            if clave in vistas:
                continue
            vistas.add(clave)

            if _es_wikipedia(fuente):
                omitidas.append((titulo, "Wikipedia no se incorpora como referencia académica"))
                continue
            if not _metadatos_minimos(fuente):
                omitidas.append((titulo, "faltan autor o año identificables"))
                continue
            candidatas.append(fuente)

        if not candidatas:
            return (
                "No se generaron referencias bibliográficas: las fuentes recuperadas "
                "no contienen metadatos mínimos verificables (autor, año y título). "
                "Se requiere completar y comprobar los registros antes de incorporarlos."
            )

        # Enviar únicamente metadatos existentes. Nunca pedir fuentes adicionales,
        # traducciones de títulos, inferencias de autores ni reconstrucciones de DOI.
        lineas = []
        titulos_validacion = []
        for indice, fuente in enumerate(candidatas[:40], start=1):
            titulo = str(fuente.get("titulo", "")).strip()
            autores = str(fuente.get("autores", "")).strip()
            anio = str(fuente.get("anio", "")).strip()
            revista = str(fuente.get("revista") or fuente.get("fuente") or "").strip()
            doi = str(fuente.get("doi", "")).strip()
            url = str(fuente.get("url", "")).strip()
            idioma = str(fuente.get("idioma", "no identificado")).strip()
            lineas.append(
                f"[FUENTE {indice:02d}] AUTOR(ES): {autores} | AÑO: {anio} | "
                f"TÍTULO EXACTO: {titulo} | PUBLICACIÓN/FUENTE: {revista} | "
                f"DOI REGISTRADO: {doi} | URL REGISTRADA: {url} | IDIOMA: {idioma}"
            )
            titulos_validacion.append(titulo)

        system_prompt = """Eres un asistente bibliográfico especializado en APA, 7.ª edición.
Tu única tarea es dar formato a los registros bibliográficos suministrados.
REGLAS OBLIGATORIAS:
- Utiliza exclusivamente las fuentes incluidas en el mensaje del usuario.
- Está prohibido inventar, añadir, sustituir o completar referencias.
- No inventes autores, iniciales, años, títulos, revistas, volúmenes, números,
  páginas, editoriales, DOI ni URL.
- No traduzcas ni reformules los títulos originales.
- Si un dato necesario no está disponible, no lo deduzcas. Omite ese dato y
  añade al final de esa referencia: [METADATOS INCOMPLETOS: revisar registro].
- No presentes como DOI un enlace que no esté identificado como DOI.
- No afirmes que una referencia o enlace ha sido verificado externamente.
- Ordena alfabéticamente por el primer autor cuando los datos lo permitan.
- Devuelve una referencia por párrafo, sin introducción ni bibliografía adicional.
"""

        user_prompt = f"""Formatea en APA 7 las fuentes disponibles para una monografía
 de nivel {nivel} sobre: {tema}.

No existe una cuota mínima por idioma. No agregues fuentes para alcanzar cantidades.
Conserva exactamente los títulos y los datos recibidos.

REGISTROS RECUPERADOS:
{chr(10).join(lineas)}

Devuelve únicamente las referencias que correspondan a estos registros."""

        salida = self._llamar_llm(system_prompt, user_prompt, max_tokens=4000)
        if not salida or salida.startswith("[Error en"):
            return salida or "[Error en AgenteReferencias: respuesta vacía del modelo]"

        # Barrera posterior: descartar párrafos cuyo título no pueda vincularse
        # con alguno de los títulos de entrada. Reduce el riesgo de añadidos
        # alucinados; no constituye verificación bibliográfica externa.
        parrafos = [p.strip() for p in re.split(r"\n\s*\n", salida) if p.strip()]
        aceptados = []
        descartados = 0
        titulos_norm = [_normalizar(t) for t in titulos_validacion]
        for parrafo in parrafos:
            texto_norm = _normalizar(parrafo)
            coincide = any(
                titulo and (titulo in texto_norm or texto_norm in titulo)
                for titulo in titulos_norm
            )
            if coincide:
                aceptados.append(parrafo)
            else:
                descartados += 1

        if not aceptados:
            return (
                "No se pudo producir una lista de referencias vinculable de forma "
                "conservadora con los títulos recuperados. No se incorporaron "
                "referencias generadas sin correspondencia; revise los metadatos "
                "de las fuentes y vuelva a intentarlo."
            )

        resultado = "\n\n".join(aceptados)
        if descartados:
            resultado += (
                f"\n\n[CONTROL DE REFERENCIAS: se descartaron {descartados} "
                "párrafo(s) sin correspondencia identificable con los títulos "
                "de las fuentes suministradas.]"
            )
        if omitidas:
            resultado += (
                f"\n\n[CONTROL DE METADATOS: {len(omitidas)} registro(s) "
                "fueron excluidos por ser Wikipedia o por carecer de autor/año "
                "identificables. Deben revisarse antes de citarlos.]"
            )
        return resultado
