
"""
MonografiasBot1 V2
==================
Motor de búsqueda académica y documental.

Objetivos:
- Consultar fuentes académicas y repositorios.
- Normalizar los metadatos recuperados.
- Evitar duplicados.
- Diferenciar fuentes académicas, catálogos y contexto web.
- No declarar documentos verificados sin comprobación.
- Mantener compatibilidad con los agentes de V1.

Compatibilidad:
buscar(tema, max_resultados=50) -> list[dict]

Los campos legacy se conservan:
titulo, autores, anio, resumen, doi, url,
revista, fuente, idioma.

No requiere nuevas dependencias.
"""

import hashlib
import html
import logging
import re
import time
import xml.etree.ElementTree as ET

from typing import Any
from urllib.parse import quote

import requests


logger = logging.getLogger(__name__)


class BuscadorAcademico:

    def __init__(self, timeout: int = 15):

        self.timeout = timeout

        self.session = requests.Session()

        self.session.headers.update({
            "User-Agent": (
                "MonografiasBot1/2.0 "
                "(academic-documentary-research)"
            ),
            "Accept": "application/json, application/xml, text/xml, */*",
        })

        self.ultimo_informe = {
            "tema": "",
            "fuentes": {},
            "total_recuperado": 0,
            "total_final": 0,
        }

        self.fuentes = [
            ("Semantic Scholar", self._buscar_semantic_scholar),
            ("OpenAlex", self._buscar_openalex),
            ("Crossref", self._buscar_crossref),
            ("PubMed", self._buscar_pubmed),
            ("Europe PMC", self._buscar_europe_pmc),
            ("DOAJ", self._buscar_doaj),
            ("arXiv", self._buscar_arxiv),
            ("CORE", self._buscar_core),
            ("BASE", self._buscar_base),
            ("Open Library", self._buscar_open_library),
            ("DuckDuckGo", self._buscar_duckduckgo),
            ("Wikipedia ES", self._buscar_wikipedia_es),
            ("Wikipedia EN", self._buscar_wikipedia_en),
            ("Wikipedia PT", self._buscar_wikipedia_pt),
        ]


    # =========================================================
    # MÉTODO PRINCIPAL
    # =========================================================

    def buscar(self, tema: str, max_resultados: int = 50) -> list[dict]:

        tema = str(tema or "").strip()

        if not tema:
            self.ultimo_informe = {
                "tema": "",
                "fuentes": {},
                "total_recuperado": 0,
                "total_final": 0,
                "error": "El tema de búsqueda está vacío.",
            }
            return []

        try:
            max_resultados = int(max_resultados)
        except (TypeError, ValueError):
            max_resultados = 50

        max_resultados = max(1, min(max_resultados, 200))

        resultados = []

        self.ultimo_informe = {
            "tema": tema,
            "fuentes": {},
            "total_recuperado": 0,
            "total_final": 0,
        }

        # Distribución equilibrada de resultados.
        por_fuente = max(3, (max_resultados * 2) // len(self.fuentes))

        for nombre, funcion in self.fuentes:

            informe = {
                "estado": "pendiente",
                "resultados": 0,
                "error": None,
            }

            try:

                encontrados = funcion(tema, por_fuente)

                if encontrados is None:
                    encontrados = []

                normalizados = []

                for item in encontrados:

                    if not isinstance(item, dict):
                        continue

                    documento = self._normalizar(
                        item,
                        fuente=nombre
                    )

                    if documento and documento["titulo"]:
                        normalizados.append(documento)

                resultados.extend(normalizados)

                informe["estado"] = "consultada"
                informe["resultados"] = len(normalizados)

            except requests.exceptions.HTTPError as e:

                informe["estado"] = "error_http"
                informe["error"] = str(e)[:300]

                logger.warning(
                    "Error HTTP en %s: %s",
                    nombre,
                    e
                )

            except requests.exceptions.RequestException as e:

                informe["estado"] = "error_conexion"
                informe["error"] = str(e)[:300]

                logger.warning(
                    "Error de conexión en %s: %s",
                    nombre,
                    e
                )

            except Exception as e:

                informe["estado"] = "error"
                informe["error"] = str(e)[:300]

                logger.exception(
                    "Error inesperado en %s",
                    nombre
                )

            self.ultimo_informe["fuentes"][nombre] = informe

            # Pausa moderada para no saturar los servicios.
            time.sleep(0.25)

        self.ultimo_informe["total_recuperado"] = len(resultados)

        resultados = self._deduplicar(resultados)

        resultados = resultados[:max_resultados]

        self.ultimo_informe["total_final"] = len(resultados)

        return resultados


    # =========================================================
    # NORMALIZACIÓN
    # =========================================================

    def _normalizar(self, item: dict, fuente: str) -> dict:

        titulo = self._limpiar(
            item.get("titulo")
            or item.get("title")
            or item.get("name")
        )

        if not titulo:
            return {}

        autores_originales = (
            item.get("autores")
            or item.get("authors")
            or []
        )

        autores_lista = self._normalizar_autores(
            autores_originales
        )

        autores_texto = ", ".join(autores_lista)

        anio = self._limpiar(
            item.get("anio")
            or item.get("year")
            or item.get("published")
            or ""
        )

        coincidencia_anio = re.search(
            r"\b(19|20)\d{2}\b",
            anio
        )

        anio = (
            coincidencia_anio.group(0)
            if coincidencia_anio
            else ""
        )

        doi = self._limpiar(
            item.get("doi")
            or item.get("DOI")
            or ""
        )

        doi = re.sub(
            r"^https?://(dx\.)?doi\.org/",
            "",
            doi,
            flags=re.IGNORECASE
        ).strip()

        url = self._limpiar(
            item.get("url")
            or item.get("link")
            or item.get("pdf_url")
            or ""
        )

        resumen = self._limpiar(
            item.get("resumen")
            or item.get("abstract")
            or item.get("description")
            or ""
        )

        revista = self._limpiar(
            item.get("revista")
            or item.get("journal")
            or item.get("publication")
            or ""
        )

        idioma = self._limpiar(
            item.get("idioma")
            or item.get("language")
            or ""
        )

        tipo_fuente = item.get(
            "tipo_fuente",
            "indice_academico"
        )

        es_academica = item.get(
            "es_academica",
            True
        )

        es_contexto = item.get(
            "es_contexto",
            False
        )

        tipo_documento = item.get(
            "tipo_documento",
            "documento_academico"
        )

        # Identificador estable.
        if doi:
            identificador_base = doi.lower()
        else:
            identificador_base = (
                self._normalizar_titulo(titulo)
                + "|"
                + anio
            )

        documento_id = hashlib.sha256(
            identificador_base.encode("utf-8")
        ).hexdigest()[:20]

        # No confundir registro recuperado con documento verificado.
        estado_verificacion = "registro_recuperado"

        # Solo marcar texto completo cuando la fuente indica
        # explícitamente una URL de texto completo o PDF.
        texto_completo = bool(
            item.get("texto_completo_disponible", False)
            or item.get("pdf_url")
        )

        if item.get("pdf_url") and not url:
            url = item["pdf_url"]

        return {
            # Identificación
            "documento_id": documento_id,

            # Campos compatibles con V1
            "titulo": titulo,
            "autores": autores_texto,
            "anio": anio,
            "resumen": resumen,
            "doi": doi,
            "url": url,
            "revista": revista,
            "fuente": fuente,
            "idioma": idioma,

            # Campos adicionales V2
            "autores_lista": autores_lista,
            "tipo_documento": tipo_documento,
            "tipo_fuente": tipo_fuente,
            "es_academica": bool(es_academica),
            "es_contexto": bool(es_contexto),
            "estado_verificacion": estado_verificacion,
            "texto_completo_disponible": texto_completo,
            "origenes": [fuente],
        }


    def _normalizar_autores(self, autores: Any) -> list[str]:

        if isinstance(autores, str):
            return [
                a.strip()
                for a in autores.split(";")
                if a.strip()
            ]

        if not isinstance(autores, list):
            return []

        resultado = []

        for autor in autores:

            if isinstance(autor, str):
                nombre = autor.strip()

            elif isinstance(autor, dict):
                nombre = (
                    autor.get("name")
                    or autor.get("display_name")
                    or autor.get("given")
                    or ""
                )

                nombre = str(nombre).strip()

            else:
                nombre = ""

            if nombre and nombre not in resultado:
                resultado.append(nombre)

        return resultado


    def _limpiar(self, valor: Any) -> str:

        if valor is None:
            return ""

        if isinstance(valor, (list, dict)):
            return str(valor)

        texto = html.unescape(str(valor))

        texto = re.sub(
            r"<[^>]+>",
            " ",
            texto
        )

        texto = re.sub(
            r"\s+",
            " ",
            texto
        )

        return texto.strip()


    def _normalizar_titulo(self, titulo: str) -> str:

        titulo = self._limpiar(titulo).lower()

        titulo = re.sub(
            r"[^\w\s]",
            "",
            titulo
        )

        return re.sub(r"\s+", " ", titulo).strip()


    # =========================================================
    # DEDUPLICACIÓN
    # =========================================================

    def _deduplicar(self, documentos: list[dict]) -> list[dict]:

        unicos = {}
        orden = []

        for documento in documentos:

            doi = documento.get("doi", "").lower().strip()

            titulo = self._normalizar_titulo(
                documento.get("titulo", "")
            )

            anio = documento.get("anio", "")

            if doi:
                clave = "doi:" + doi
            else:
                clave = f"titulo:{titulo}|anio:{anio}"

            if clave not in unicos:

                unicos[clave] = documento
                orden.append(clave)

            else:

                existente = unicos[clave]

                # Conservar todos los orígenes.
                origenes = existente.get("origenes", [])

                for origen in documento.get("origenes", []):

                    if origen not in origenes:
                        origenes.append(origen)

                existente["origenes"] = origenes

                # Completar metadatos faltantes.
                campos = [
                    "autores",
                    "resumen",
                    "doi",
                    "url",
                    "revista",
                    "idioma",
                ]

                for campo in campos:

                    if not existente.get(campo) and documento.get(campo):
                        existente[campo] = documento[campo]

                if not existente.get("autores_lista"):
                    existente["autores_lista"] = documento.get(
                        "autores_lista", []
                    )

        return [unicos[k] for k in orden]


    # =========================================================
    # PETICIONES HTTP
    # =========================================================

    def _get_json(self, url: str, params=None) -> dict:

        respuesta = self.session.get(
            url,
            params=params,
            timeout=self.timeout
        )

        respuesta.raise_for_status()

        return respuesta.json()


    def _get_xml(self, url: str, params=None) -> ET.Element:

        respuesta = self.session.get(
            url,
            params=params,
            timeout=self.timeout
        )

        respuesta.raise_for_status()

        return ET.fromstring(respuesta.content)


    # =========================================================
    # 1. SEMANTIC SCHOLAR
    # =========================================================

    def _buscar_semantic_scholar(self, tema, limite):

        data = self._get_json(
            "https://api.semanticscholar.org/graph/v1/paper/search",
            params={
                "query": tema,
                "limit": min(limite, 100),
                "fields": (
                    "title,authors,year,abstract,externalIds,"
                    "url,publicationVenue,openAccessPdf"
                ),
            }
        )

        resultados = []

        for p in data.get("data", []):

            external = p.get("externalIds") or {}

            venue = p.get("publicationVenue") or {}

            pdf = p.get("openAccessPdf") or {}

            resultados.append({
                "titulo": p.get("title"),
                "autores": p.get("authors", []),
                "anio": p.get("year"),
                "resumen": p.get("abstract"),
                "doi": external.get("DOI", ""),
                "url": p.get("url", ""),
                "pdf_url": pdf.get("url", ""),
                "revista": venue.get("name", ""),
                "tipo_fuente": "indice_academico",
                "es_academica": True,
            })

        return resultados


    # =========================================================
    # 2. OPENALEX
    # =========================================================

    def _buscar_openalex(self, tema, limite):

        data = self._get_json(
            "https://api.openalex.org/works",
            params={
                "search": tema,
                "per-page": min(limite, 100),
            }
        )

        resultados = []

        for p in data.get("results", []):

            autores = []

            for a in p.get("authorships", []):

                autor = a.get("author", {})

                nombre = autor.get("display_name")

                if nombre:
                    autores.append(nombre)

            abstract = self._reconstruir_abstract(
                p.get("abstract_inverted_index")
            )

            primary = p.get("primary_location") or {}

            source = primary.get("source") or {}

            doi = p.get("doi") or ""

            pdf = primary.get("pdf_url") or ""

            resultados.append({
                "titulo": p.get("title"),
                "autores": autores,
                "anio": p.get("publication_year"),
                "resumen": abstract,
                "doi": doi,
                "url": p.get("id", ""),
                "pdf_url": pdf,
                "revista": source.get("display_name", ""),
                "tipo_fuente": "indice_academico",
                "es_academica": True,
            })

        return resultados


    def _reconstruir_abstract(self, indice):

        if not isinstance(indice, dict):
            return ""

        palabras = []

        for palabra, posiciones in indice.items():

            for posicion in posiciones:
                palabras.append((posicion, palabra))

        palabras.sort(key=lambda x: x[0])

        return " ".join(
            palabra for _, palabra in palabras
        )


    # =========================================================
    # 3. CROSSREF
    # =========================================================

    def _buscar_crossref(self, tema, limite):

        data = self._get_json(
            "https://api.crossref.org/works",
            params={
                "query": tema,
                "rows": min(limite, 100),
            }
        )

        resultados = []

        for p in data.get("message", {}).get("items", []):

            autores = []

            for a in p.get("author", []):

                nombre = " ".join(
                    x for x in [
                        a.get("given", ""),
                        a.get("family", "")
                    ] if x
                )

                if nombre:
                    autores.append(nombre)

            titulo = (p.get("title") or [""])[0]

            revista = (p.get("container-title") or [""])[0]

            fecha = p.get("published-print") or p.get("published-online") or {}

            partes = fecha.get("date-parts", [[]])

            anio = partes[0][0] if partes and partes[0] else ""

            resultados.append({
                "titulo": titulo,
                "autores": autores,
                "anio": anio,
                "resumen": p.get("abstract", ""),
                "doi": p.get("DOI", ""),
                "url": p.get("URL", ""),
                "revista": revista,
                "tipo_documento": p.get("type", "documento_academico"),
                "tipo_fuente": "registro_bibliografico",
                "es_academica": True,
            })

        return resultados


    # =========================================================
    # 4. PUBMED
    # =========================================================

    def _buscar_pubmed(self, tema, limite):

        data = self._get_json(
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi",
            params={
                "db": "pubmed",
                "term": tema,
                "retmax": min(limite, 100),
                "retmode": "json",
            }
        )

        ids = data.get("esearchresult", {}).get("idlist", [])

        if not ids:
            return []

        resumen = self._get_json(
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi",
            params={
                "db": "pubmed",
                "id": ",".join(ids),
                "retmode": "json",
            }
        )

        resultados = []

        datos = resumen.get("result", {})

        for identificador in ids:

            p = datos.get(identificador, {})

            if not p:
                continue

            autores = [
                a.get("name", "")
                for a in p.get("authors", [])
                if a.get("name")
            ]

            doi = ""

            for article_id in p.get("articleids", []):

                if article_id.get("idtype") == "doi":
                    doi = article_id.get("value", "")
                    break

            resultados.append({
                "titulo": p.get("title"),
                "autores": autores,
                "anio": p.get("pubdate", ""),
                "resumen": "",
                "doi": doi,
                "url": (
                    "https://pubmed.ncbi.nlm.nih.gov/"
                    + identificador
                    + "/"
                ),
                "revista": p.get("fulljournalname", ""),
                "tipo_fuente": "base_biomedica",
                "es_academica": True,
            })

        return resultados


    # =========================================================
    # 5. EUROPE PMC
    # =========================================================

    def _buscar_europe_pmc(self, tema, limite):

        data = self._get_json(
            "https://www.ebi.ac.uk/europepmc/webservices/rest/search",
            params={
                "query": tema,
                "format": "json",
                "pageSize": min(limite, 100),
            }
        )

        resultados = []

        for p in data.get("resultList", {}).get("result", []):

            autores = []

            if p.get("authorString"):
                autores = [
                    x.strip()
                    for x in p["authorString"].split(",")
                    if x.strip()
                ]

            resultados.append({
                "titulo": p.get("title"),
                "autores": autores,
                "anio": p.get("pubYear"),
                "resumen": p.get("abstractText", ""),
                "doi": p.get("doi", ""),
                "url": (
                    "https://europepmc.org/article/MED/"
                    + str(p.get("pmid"))
                    if p.get("pmid")
                    else ""
                ),
                "revista": p.get("journalTitle", ""),
                "tipo_fuente": "base_biomedica",
                "es_academica": True,
                "texto_completo_disponible": (
                    p.get("isOpenAccess") == "Y"
                ),
            })

        return resultados


    # =========================================================
    # 6. DOAJ
    # =========================================================

    def _buscar_doaj(self, tema, limite):

        data = self._get_json(
            "https://doaj.org/api/search/articles/" + quote(tema),
            params={
                "pageSize": min(limite, 100),
            }
        )

        resultados = []

        for registro in data.get("results", []):

            bib = registro.get("bibjson", {})

            autores = [
                a.get("name", "")
                for a in bib.get("author", [])
                if a.get("name")
            ]

            enlaces = bib.get("link", [])

            url = ""

            for enlace in enlaces:

                if enlace.get("type") == "fulltext":
                    url = enlace.get("url", "")
                    break

            journal = bib.get("journal", {})

            resultados.append({
                "titulo": bib.get("title"),
                "autores": autores,
                "anio": bib.get("year"),
                "resumen": bib.get("abstract", ""),
                "doi": bib.get("identifier", [{}])[0].get("id", "")
                if bib.get("identifier") else "",
                "url": url,
                "pdf_url": url,
                "revista": journal.get("title", ""),
                "tipo_fuente": "indice_revistas_acceso_abierto",
                "es_academica": True,
            })

        return resultados


    # =========================================================
    # 7. ARXIV
    # =========================================================

    def _buscar_arxiv(self, tema, limite):

        root = self._get_xml(
            "https://export.arxiv.org/api/query",
            params={
                "search_query": f"all:{tema}",
                "start": 0,
                "max_results": min(limite, 100),
            }
        )

        ns = {
            "atom": "http://www.w3.org/2005/Atom",
        }

        resultados = []

        for entry in root.findall("atom:entry", ns):

            titulo_el = entry.find("atom:title", ns)
            resumen_el = entry.find("atom:summary", ns)

            titulo = (
                titulo_el.text
                if titulo_el is not None
                else ""
            )

            resumen = (
                resumen_el.text
                if resumen_el is not None
                else ""
            )

            autores = []

            for a in entry.findall("atom:author", ns):

                nombre_el = a.find("atom:name", ns)

                if nombre_el is not None and nombre_el.text:
                    autores.append(nombre_el.text)

            url = ""

            for link in entry.findall("atom:link", ns):

                if link.get("type") == "application/pdf":
                    url = link.get("href", "")
                    break

            if not url:

                id_el = entry.find("atom:id", ns)

                if id_el is not None:
                    url = id_el.text or ""

            fecha_el = entry.find("atom:published", ns)

            anio = (
                fecha_el.text[:4]
                if fecha_el is not None and fecha_el.text
                else ""
            )

            resultados.append({
                "titulo": titulo,
                "autores": autores,
                "anio": anio,
                "resumen": resumen,
                "doi": "",
                "url": url,
                "pdf_url": url,
                "revista": "arXiv",
                "tipo_documento": "preprint",
                "tipo_fuente": "repositorio_preprints",
                "es_academica": True,
            })

        return resultados


    # =========================================================
    # 8. CORE
    # =========================================================

    def _buscar_core(self, tema, limite):

        data = self._get_json(
            "https://api.core.ac.uk/v3/search/works",
            params={
                "q": tema,
                "limit": min(limite, 100),
            }
        )

        resultados = []

        for p in data.get("results", []):

            autores = []

            for a in p.get("authors", []):

                if isinstance(a, dict):
                    nombre = a.get("name", "")
                else:
                    nombre = str(a)

                if nombre:
                    autores.append(nombre)

            resultados.append({
                "titulo": p.get("title"),
                "autores": autores,
                "anio": p.get("yearPublished"),
                "resumen": p.get("abstract", ""),
                "doi": p.get("doi", ""),
                "url": p.get("downloadUrl") or p.get("sourceFulltextUrls", [""])[0],
                "revista": p.get("publisher", ""),
                "tipo_fuente": "agregador_repositorios",
                "es_academica": True,
            })

        return resultados


    # =========================================================
    # 9. BASE
    # =========================================================

    def _buscar_base(self, tema, limite):

        # BASE puede restringir el acceso a su API.
        # Los errores se registran en ultimo_informe.

        data = self._get_json(
            "https://api.base-search.net/cgi-bin/BaseHttpSearchInterface.fcgi",
            params={
                "func": "PerformSearch",
                "query": tema,
                "format": "json",
                "hits": min(limite, 100),
            }
        )

        resultados = []

        documentos = data.get("response", {}).get("docs", [])

        for p in documentos:

            identificadores = p.get("dcidentifier", [])

            if isinstance(identificadores, str):
                identificadores = [identificadores]

            doi = ""

            for identificador in identificadores:

                if "doi.org/" in identificador.lower():
                    doi = identificador
                    break

                if identificador.lower().startswith("10."):
                    doi = identificador
                    break

            autores = p.get("dccreator", [])

            if isinstance(autores, str):
                autores = [autores]

            resultados.append({
                "titulo": p.get("dctitle", ""),
                "autores": autores,
                "anio": p.get("dcyear", ""),
                "resumen": p.get("dcdescription", ""),
                "doi": doi,
                "url": p.get("dclink", ""),
                "revista": p.get("dcsource", ""),
                "tipo_fuente": "agregador_repositorios",
                "es_academica": True,
            })

        return resultados


    # =========================================================
    # 10. OPEN LIBRARY
    # =========================================================

    def _buscar_open_library(self, tema, limite):

        data = self._get_json(
            "https://openlibrary.org/search.json",
            params={
                "q": tema,
                "limit": min(limite, 100),
            }
        )

        resultados = []

        for p in data.get("docs", []):

            autores = p.get("author_name", [])

            anio = p.get("first_publish_year", "")

            key = p.get("key", "")

            resultados.append({
                "titulo": p.get("title"),
                "autores": autores,
                "anio": anio,
                "resumen": "",
                "doi": "",
                "url": (
                    "https://openlibrary.org" + key
                    if key
                    else ""
                ),
                "revista": "",
                "tipo_documento": "libro",
                "tipo_fuente": "catalogo_bibliografico",
                "es_academica": False,
            })

        return resultados


    # =========================================================
    # 11. DUCKDUCKGO
    # =========================================================

    def _buscar_duckduckgo(self, tema, limite):

        data = self._get_json(
            "https://api.duckduckgo.com/",
            params={
                "q": tema,
                "format": "json",
                "no_html": 1,
                "skip_disambig": 1,
            }
        )

        resultados = []

        abstract = data.get("AbstractText", "")

        if abstract:

            resultados.append({
                "titulo": data.get("Heading") or tema,
                "autores": [],
                "anio": "",
                "resumen": abstract,
                "doi": "",
                "url": data.get("AbstractURL", ""),
                "revista": "",
                "tipo_documento": "contexto_web",
                "tipo_fuente": "web_general",
                "es_academica": False,
                "es_contexto": True,
            })

        return resultados[:limite]


    # =========================================================
    # 12-14. WIKIPEDIA: CONTEXTO, NO REFERENCIA ACADÉMICA
    # =========================================================

    def _buscar_wikipedia_es(self, tema, limite):
        return self._buscar_wikipedia(
            tema,
            limite,
            "es"
        )


    def _buscar_wikipedia_en(self, tema, limite):
        return self._buscar_wikipedia(
            tema,
            limite,
            "en"
        )


    def _buscar_wikipedia_pt(self, tema, limite):
        return self._buscar_wikipedia(
            tema,
            limite,
            "pt"
        )


    def _buscar_wikipedia(self, tema, limite, idioma):

        data = self._get_json(
            f"https://{idioma}.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "generator": "search",
                "gsrsearch": tema,
                "gsrlimit": min(limite, 10),
                "prop": "extracts|info",
                "exintro": 1,
                "explaintext": 1,
                "inprop": "url",
                "format": "json",
            }
        )

        paginas = data.get("query", {}).get("pages", {})

        resultados = []

        for p in paginas.values():

            resultados.append({
                "titulo": p.get("title"),
                "autores": [],
                "anio": "",
                "resumen": p.get("extract", ""),
                "doi": "",
                "url": p.get("fullurl", ""),
                "revista": "Wikipedia",
                "idioma": idioma,
                "tipo_documento": "contexto_enciclopedico",
                "tipo_fuente": "enciclopedia",
                "es_academica": False,
                "es_contexto": True,
            })

        return resultados


    # =========================================================
    # CIERRE
    # =========================================================

    def cerrar(self):

        if self.session:
            self.session.close()
