
"""
MonografiasBot1 V2.1 — Buscador académico
==========================================

- Recuperación de documentos en múltiples fuentes.
- Normalización de metadatos.
- Estimación de pertinencia temática.
- Separación de fuentes académicas y de contexto.
- Deduplicación por DOI o título y año.
- Registro de errores por fuente.
- Compatibilidad con versiones anteriores.

IMPORTANTE:
La recuperación de un registro no significa que esté
verificado bibliográficamente ni que sea científicamente pertinente.
"""

import re
import time
import hashlib
import logging
import xml.etree.ElementTree as ET

from collections import Counter

import requests


logger = logging.getLogger(__name__)


class BuscadorAcademico:

    def __init__(self, timeout=15):

        self.timeout = timeout

        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "MonografiasBot1/2.1",
            "Accept": "application/json, application/xml, text/html",
        })

        self.ultimo_informe = {}
        self.resultados_recuperados = []

        self._errores = {}
        self._consultadas = {}
        self._conteo_fuentes = Counter()

    # ======================================================
    # MÉTODO PRINCIPAL
    # ======================================================

    def buscar(self, tema, max_resultados=50):

        tema = str(tema or "").strip()

        if not tema:
            self.ultimo_informe = {
                "tema": "",
                "estado": "consulta_vacia",
                "total_recuperado": 0,
                "total_recuperados": 0,
                "total_final": 0,
                "fuentes_consultadas": 0,
                "fuentes": {},
                "errores": {},
            }
            return []

        try:
            max_resultados = int(max_resultados)
        except (TypeError, ValueError):
            max_resultados = 50

        max_resultados = max(1, min(max_resultados, 200))

        self._errores = {}
        self._consultadas = {}
        self._conteo_fuentes = Counter()

        recuperados = []

        conectores = [
            ("Crossref", self._buscar_crossref),
            ("Europe PMC", self._buscar_europe_pmc),
            ("PubMed", self._buscar_pubmed),
            ("OpenAlex", self._buscar_openalex),
            ("Semantic Scholar", self._buscar_semantic_scholar),
            ("DOAJ", self._buscar_doaj),
            ("arXiv", self._buscar_arxiv),
            ("CORE", self._buscar_core),
            ("Open Library", self._buscar_open_library),
            ("DuckDuckGo", self._buscar_duckduckgo),
            ("Wikipedia ES", self._buscar_wikipedia_es),
            ("Wikipedia EN", self._buscar_wikipedia_en),
            ("Wikipedia PT", self._buscar_wikipedia_pt),
        ]

        for nombre, funcion in conectores:
            self._ejecutar_fuente(
                nombre, funcion, tema, recuperados
            )

        # BASE no se consulta mediante scraping inestable.
        self._consultadas["BASE"] = {
            "estado": "no_consultada",
            "resultados": 0,
            "detalle": (
                "No se utiliza un endpoint público estable "
                "en esta versión."
            ),
        }

        # Normalización y pertinencia.
        normalizados = []

        for documento in recuperados:
            try:
                doc = self._normalizar(documento)
                self._calcular_pertinencia(doc, tema)
                normalizados.append(doc)
            except Exception as exc:
                logger.warning(
                    "Error al normalizar documento: %s", exc
                )

        # Deduplicación.
        unicos = self._deduplicar(normalizados)

        pertinentes = [
            d for d in unicos
            if d["relevancia_tematica"] > 0
        ]

        academicos = [
            d for d in pertinentes if d["es_academica"]
        ]

        contexto = [
            d for d in pertinentes if d["es_contexto"]
        ]

        academicos.sort(
            key=lambda x: (
                x["relevancia_tematica"],
                x["anio"] or 0
            ),
            reverse=True
        )

        contexto.sort(
            key=lambda x: (
                x["relevancia_tematica"],
                x["anio"] or 0
            ),
            reverse=True
        )

        # Prioridad a documentos académicos.
        seleccionados = academicos[:max_resultados]

        restante = max_resultados - len(seleccionados)

        if restante > 0:
            seleccionados.extend(contexto[:restante])

        self.resultados_recuperados = seleccionados

        total_academicos = sum(
            1 for d in seleccionados if d["es_academica"]
        )

        total_contexto = sum(
            1 for d in seleccionados if d["es_contexto"]
        )

        fuentes_consultadas = sum(
            1 for x in self._consultadas.values()
            if x.get("estado") != "no_consultada"
        )

        # INFORME: se conservan claves compatibles.
        self.ultimo_informe = {

            "tema": tema,
            "estado": "completado",

            # Claves antiguas y nuevas.
            "total_recuperado": len(recuperados),
            "total_recuperados": len(recuperados),

            "total_normalizados": len(normalizados),
            "total_deduplicados": len(unicos),
            "total_pertinentes": len(pertinentes),

            "total_final": len(seleccionados),
            "resultados_finales": len(seleccionados),

            "resultados_academicos": total_academicos,
            "resultados_contexto": total_contexto,

            "fuentes_consultadas": fuentes_consultadas,

            "fuentes": self._consultadas,
            "errores": self._errores,

            "nota_metodologica": (
                "La pertinencia temática es una estimación "
                "léxica inicial. No equivale a calidad científica "
                "ni a verificación bibliográfica."
            ),
        }

        return seleccionados

    # ======================================================
    # EJECUCIÓN CONTROLADA DE FUENTES
    # ======================================================

    def _ejecutar_fuente(
        self, nombre, funcion, tema, recuperados
    ):

        inicio = time.time()

        try:

            resultados = funcion(tema) or []

            if not isinstance(resultados, list):
                resultados = []

            recuperados.extend(resultados)

            self._conteo_fuentes[nombre] += len(resultados)

            self._consultadas[nombre] = {
                "estado": (
                    "correcto" if resultados else "sin_resultados"
                ),
                "resultados": len(resultados),
                "duracion_segundos": round(
                    time.time() - inicio, 2
                ),
            }

        except requests.exceptions.HTTPError as exc:

            codigo = (
                exc.response.status_code
                if exc.response is not None else None
            )

            if codigo == 429:
                detalle = "Límite de solicitudes alcanzado (HTTP 429)."
            elif codigo == 403:
                detalle = "Acceso denegado por la fuente (HTTP 403)."
            else:
                detalle = str(exc)

            self._errores[nombre] = detalle

            self._consultadas[nombre] = {
                "estado": "error_http",
                "codigo_http": codigo,
                "resultados": 0,
                "detalle": detalle,
            }

        except requests.exceptions.Timeout:

            detalle = "Tiempo de espera agotado."

            self._errores[nombre] = detalle
            self._consultadas[nombre] = {
                "estado": "timeout",
                "resultados": 0,
                "detalle": detalle,
            }

        except requests.exceptions.RequestException as exc:

            detalle = str(exc)

            self._errores[nombre] = detalle
            self._consultadas[nombre] = {
                "estado": "error_conexion",
                "resultados": 0,
                "detalle": detalle,
            }

        except Exception as exc:

            detalle = str(exc)

            self._errores[nombre] = detalle
            self._consultadas[nombre] = {
                "estado": "error",
                "resultados": 0,
                "detalle": detalle,
            }

    # ======================================================
    # PETICIONES HTTP
    # ======================================================

    def _get_json(self, url, params=None):

        response = self.session.get(
            url,
            params=params,
            timeout=self.timeout
        )

        response.raise_for_status()
        return response.json()

    def _get_text(self, url, params=None):

        response = self.session.get(
            url,
            params=params,
            timeout=self.timeout
        )

        response.raise_for_status()
        return response.text

    # ======================================================
    # NORMALIZACIÓN
    # ======================================================

    def _normalizar(self, documento):

        documento = documento or {}

        titulo = self._limpiar(
            documento.get("titulo")
            or documento.get("title")
        )

        autores_lista = documento.get("autores_lista")

        if not autores_lista:

            autores = documento.get("autores", [])

            if isinstance(autores, str):
                autores_lista = [
                    a.strip()
                    for a in autores.split(";")
                    if a.strip()
                ]

            elif isinstance(autores, list):
                autores_lista = [
                    self._nombre_autor(a)
                    for a in autores
                    if self._nombre_autor(a)
                ]

            else:
                autores_lista = []

        autores_lista = [
            str(a).strip()
            for a in autores_lista
            if str(a).strip()
        ]

        autores_texto = "; ".join(autores_lista)

        anio = (
            documento.get("anio")
            or documento.get("year")
        )

        try:
            anio = int(str(anio)[:4]) if anio else None

            if anio and (anio < 1400 or anio > 2100):
                anio = None

        except (ValueError, TypeError):
            anio = None

        resumen = self._limpiar(
            documento.get("resumen")
            or documento.get("abstract")
        )

        doi = self._limpiar(
            documento.get("doi")
        ).lower()

        doi = re.sub(
            r"^https?://(dx\.)?doi\.org/",
            "",
            doi
        )

        url = self._limpiar(
            documento.get("url")
            or documento.get("link")
        )

        fuente = self._limpiar(
            documento.get("fuente")
            or documento.get("source")
            or "Fuente desconocida"
        )

        revista = self._limpiar(
            documento.get("revista")
            or documento.get("venue")
        )

        idioma = self._limpiar(
            documento.get("idioma") or "desconocido"
        )

        tipo_fuente = documento.get("tipo_fuente")

        if not tipo_fuente:

            if fuente in (
                "Wikipedia ES",
                "Wikipedia EN",
                "Wikipedia PT",
                "DuckDuckGo"
            ):
                tipo_fuente = "contexto"

            elif fuente == "Open Library":
                tipo_fuente = "catalogo"

            else:
                tipo_fuente = "academica"

        es_academica = tipo_fuente == "academica"

        es_contexto = tipo_fuente in (
            "contexto", "catalogo"
        )

        texto_completo = bool(
            documento.get("texto_completo_disponible", False)
        )

        if not texto_completo:
            texto_completo = bool(
                documento.get("pdf_url")
                or documento.get("open_access_url")
            )

        identificador = (
            doi
            or documento.get("documento_id")
            or self._hash_documento(titulo, anio, fuente)
        )

        return {
            "documento_id": str(identificador),
            "titulo": titulo,
            "autores": autores_texto,
            "autores_lista": autores_lista,
            "anio": anio,
            "resumen": resumen,
            "doi": doi,
            "url": url,
            "revista": revista,
            "fuente": fuente,
            "idioma": idioma,
            "tipo_documento": documento.get(
                "tipo_documento", "documento"
            ),
            "tipo_fuente": tipo_fuente,
            "es_academica": es_academica,
            "es_contexto": es_contexto,
            "estado_verificacion": "registro_recuperado",
            "texto_completo_disponible": texto_completo,
            "origenes": documento.get(
                "origenes", [fuente]
            ),
            "relevancia_tematica": 0.0,
            "motivos_pertinencia": [],
        }

    def _nombre_autor(self, autor):

        if isinstance(autor, str):
            return autor.strip()

        if isinstance(autor, dict):

            nombre = (
                autor.get("name")
                or autor.get("display_name")
            )

            if nombre:
                return str(nombre).strip()

            given = autor.get("given", "")
            family = autor.get("family", "")

            return f"{given} {family}".strip()

        return ""

    def _limpiar(self, valor):

        if valor is None:
            return ""

        if isinstance(valor, list):
            valor = " ".join(str(x) for x in valor)

        valor = str(valor)
        valor = re.sub(r"<[^>]+>", " ", valor)
        valor = re.sub(r"\s+", " ", valor)

        return valor.strip()

    def _hash_documento(self, titulo, anio, fuente):

        base = f"{titulo}|{anio}|{fuente}".lower()

        return hashlib.sha256(
            base.encode("utf-8")
        ).hexdigest()[:20]

    # ======================================================
    # PERTINENCIA TEMÁTICA
    # ======================================================

    def _tokens(self, texto):

        tokens = re.findall(
            r"[a-záéíóúüñ]{3,}",
            str(texto or "").lower()
        )

        stopwords = {
            "que", "con", "por", "para", "del", "las",
            "los", "una", "uno", "unos", "unas", "sobre",
            "entre", "desde", "hasta", "como", "este",
            "esta", "estos", "estas", "the", "and", "for",
            "with", "from", "into", "using", "based",
            "through", "das", "dos", "uma"
        }

        return [t for t in tokens if t not in stopwords]

    def _calcular_pertinencia(self, documento, tema):

        tokens_tema = set(self._tokens(tema))

        if not tokens_tema:

            documento["relevancia_tematica"] = 0.0

            documento["motivos_pertinencia"] = [
                "Tema sin términos suficientes para evaluar."
            ]

            return

        tokens_titulo = set(
            self._tokens(documento["titulo"])
        )

        tokens_resumen = set(
            self._tokens(documento["resumen"])
        )

        coincidencias_titulo = (
            tokens_tema & tokens_titulo
        )

        coincidencias_resumen = (
            tokens_tema & tokens_resumen
        )

        proporcion_titulo = (
            len(coincidencias_titulo) / len(tokens_tema)
        )

        proporcion_resumen = (
            len(coincidencias_resumen) / len(tokens_tema)
        )

        puntuacion = (
            0.75 * proporcion_titulo
            + 0.25 * proporcion_resumen
        )

        frase_tema = " ".join(self._tokens(tema))
        frase_titulo = " ".join(
            self._tokens(documento["titulo"])
        )

        if frase_tema and frase_tema in frase_titulo:
            puntuacion += 0.15

        puntuacion = min(1.0, puntuacion)

        motivos = []

        if coincidencias_titulo:
            motivos.append(
                "Coincidencias en título: "
                + ", ".join(sorted(coincidencias_titulo))
            )

        if coincidencias_resumen:
            motivos.append(
                "Coincidencias en resumen: "
                + ", ".join(sorted(coincidencias_resumen))
            )

        if not motivos:
            motivos.append(
                "No se encontraron coincidencias léxicas."
            )

        documento["relevancia_tematica"] = round(
            puntuacion, 3
        )

        documento["motivos_pertinencia"] = motivos

    # ======================================================
    # DEDUPLICACIÓN
    # ======================================================

    def _deduplicar(self, documentos):

        unicos = {}
        orden = []

        for doc in documentos:

            doi = doc.get("doi", "").lower().strip()

            if doi:
                clave = "doi:" + doi

            else:
                titulo = self._normalizar_titulo(
                    doc.get("titulo", "")
                )

                anio = doc.get("anio") or ""

                clave = f"titulo:{titulo}|{anio}"

            if clave == "titulo:|":
                continue

            if clave not in unicos:
                unicos[clave] = doc
                orden.append(clave)
                continue

            existente = unicos[clave]

            if self._completitud(doc) > self._completitud(
                existente
            ):

                origenes = set(
                    existente.get("origenes", [])
                    + doc.get("origenes", [])
                )

                doc["origenes"] = sorted(origenes)
                unicos[clave] = doc

            else:

                origenes = set(
                    existente.get("origenes", [])
                    + doc.get("origenes", [])
                )

                existente["origenes"] = sorted(origenes)

        return [unicos[k] for k in orden]

    def _normalizar_titulo(self, titulo):

        titulo = str(titulo or "").lower()

        titulo = re.sub(
            r"[^a-záéíóúüñ0-9 ]",
            " ",
            titulo
        )

        return re.sub(r"\s+", " ", titulo).strip()

    def _completitud(self, doc):

        campos = [
            "titulo", "autores", "anio", "resumen",
            "doi", "url", "revista"
        ]

        return sum(
            1 for campo in campos if doc.get(campo)
        )

    # ======================================================
    # CROSSREF
    # ======================================================

    def _buscar_crossref(self, tema):

        data = self._get_json(
            "https://api.crossref.org/works",
            params={
                "query": tema,
                "rows": 15,
                "select": (
                    "title,author,published,created,abstract,"
                    "DOI,URL,container-title,type"
                ),
            }
        )

        resultados = []

        for item in data.get("message", {}).get("items", []):

            titulo = (item.get("title") or [""])[0]

            autores = [
                self._nombre_autor(a)
                for a in item.get("author", [])
            ]

            fecha = (
                item.get("published", {}).get("date-parts")
                or item.get("created", {}).get("date-parts")
                or []
            )

            anio = fecha[0][0] if fecha and fecha[0] else None

            resultados.append({
                "titulo": titulo,
                "autores_lista": autores,
                "anio": anio,
                "resumen": item.get("abstract", ""),
                "doi": item.get("DOI", ""),
                "url": item.get("URL", ""),
                "revista": (
                    item.get("container-title") or [""]
                )[0],
                "fuente": "Crossref",
                "tipo_documento": item.get("type", "artículo"),
                "tipo_fuente": "academica",
            })

        return resultados

    # ======================================================
    # OPENALEX
    # ======================================================

    def _buscar_openalex(self, tema):

        data = self._get_json(
            "https://api.openalex.org/works",
            params={
                "search": tema,
                "per-page": 15,
                "select": (
                    "id,doi,title,publication_year,authorships,"
                    "abstract_inverted_index,primary_location,type"
                ),
            }
        )

        resultados = []

        for item in data.get("results", []):

            autores = []

            for autoria in item.get("authorships", []):

                autor = autoria.get("author", {})
                nombre = autor.get("display_name")

                if nombre:
                    autores.append(nombre)

            ubicacion = item.get("primary_location") or {}
            fuente = ubicacion.get("source") or {}

            resultados.append({
                "titulo": item.get("title", ""),
                "autores_lista": autores,
                "anio": item.get("publication_year"),
                "resumen": self._reconstruir_abstract(
                    item.get("abstract_inverted_index")
                ),
                "doi": item.get("doi", ""),
                "url": item.get("id", ""),
                "revista": fuente.get("display_name", ""),
                "fuente": "OpenAlex",
                "tipo_documento": item.get("type", "work"),
                "tipo_fuente": "academica",
            })

        return resultados

    def _reconstruir_abstract(self, indice):

        if not isinstance(indice, dict):
            return ""

        palabras = {}

        for palabra, posiciones in indice.items():
            for posicion in posiciones:
                palabras[posicion] = palabra

        return " ".join(
            palabras[i] for i in sorted(palabras)
        )

    # ======================================================
    # SEMANTIC SCHOLAR
    # ======================================================

    def _buscar_semantic_scholar(self, tema):

        data = self._get_json(
            "https://api.semanticscholar.org/graph/v1/paper/search",
            params={
                "query": tema,
                "limit": 15,
                "fields": (
                    "title,authors,year,abstract,externalIds,"
                    "url,venue,openAccessPdf"
                ),
            }
        )

        resultados = []

        for item in data.get("data", []):

            external = item.get("externalIds") or {}
            pdf = item.get("openAccessPdf") or {}

            resultados.append({
                "titulo": item.get("title", ""),
                "autores_lista": [
                    a.get("name", "")
                    for a in item.get("authors", [])
                ],
                "anio": item.get("year"),
                "resumen": item.get("abstract", ""),
                "doi": external.get("DOI", ""),
                "url": item.get("url", ""),
                "pdf_url": pdf.get("url", ""),
                "revista": item.get("venue", ""),
                "fuente": "Semantic Scholar",
                "tipo_fuente": "academica",
                "texto_completo_disponible": bool(pdf.get("url")),
            })

        return resultados

    # ======================================================
    # EUROPE PMC
    # ======================================================

    def _buscar_europe_pmc(self, tema):

        data = self._get_json(
            "https://www.ebi.ac.uk/europepmc/webservices/rest/search",
            params={
                "query": tema,
                "format": "json",
                "pageSize": 15,
                "resultType": "core",
            }
        )

        resultados = []

        for item in data.get("resultList", {}).get("result", []):

            autores = []

            for autor in item.get(
                "authorList", {}
            ).get("author", []):

                nombre = autor.get("fullName")

                if nombre:
                    autores.append(nombre)

            resultados.append({
                "titulo": item.get("title", ""),
                "autores_lista": autores,
                "anio": item.get("pubYear"),
                "resumen": item.get("abstractText", ""),
                "doi": item.get("doi", ""),
                "url": (
                    "https://europepmc.org/article/"
                    + str(item.get("source", "MED"))
                    + "/"
                    + str(item.get("id", ""))
                ),
                "revista": item.get("journalTitle", ""),
                "fuente": "Europe PMC",
                "tipo_documento": item.get(
                    "pubType", "artículo"
                ),
                "tipo_fuente": "academica",
            })

        return resultados

    # ======================================================
    # PUBMED
    # ======================================================

    def _buscar_pubmed(self, tema):

        busqueda = self._get_json(
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi",
            params={
                "db": "pubmed",
                "term": tema,
                "retmax": 10,
                "retmode": "json",
            }
        )

        ids = (
            busqueda.get("esearchresult", {}).get("idlist", [])
        )

        if not ids:
            return []

        xml = self._get_text(
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi",
            params={
                "db": "pubmed",
                "id": ",".join(ids),
                "retmode": "xml",
            }
        )

        root = ET.fromstring(xml)
        resultados = []

        for articulo in root.findall(".//PubmedArticle"):

            titulo = articulo.findtext(
                ".//ArticleTitle", default=""
            )

            resumenes = [
                x.text or ""
                for x in articulo.findall(
                    ".//Abstract/AbstractText"
                )
            ]

            autores = []

            for autor in articulo.findall(".//Author"):

                apellido = autor.findtext("LastName", "")
                nombre = autor.findtext("ForeName", "")
                colectivo = autor.findtext(
                    "CollectiveName", ""
                )

                nombre_completo = (
                    colectivo or f"{nombre} {apellido}".strip()
                )

                if nombre_completo:
                    autores.append(nombre_completo)

            doi = ""

            for identificador in articulo.findall(
                ".//ArticleId"
            ):

                if identificador.attrib.get("IdType") == "doi":
                    doi = identificador.text or ""
                    break

            anio = articulo.findtext(
                ".//PubDate/Year", default=""
            )

            revista = articulo.findtext(
                ".//Journal/Title", default=""
            )

            pmid = articulo.findtext(
                ".//PMID", default=""
            )

            resultados.append({
                "titulo": titulo,
                "autores_lista": autores,
                "anio": anio,
                "resumen": " ".join(resumenes),
                "doi": doi,
                "url": (
                    "https://pubmed.ncbi.nlm.nih.gov/"
                    + str(pmid) + "/"
                ),
                "revista": revista,
                "fuente": "PubMed",
                "tipo_fuente": "academica",
            })

        return resultados

    # ======================================================
    # DOAJ
    # ======================================================

    def _buscar_doaj(self, tema):

        data = self._get_json(
            "https://doaj.org/api/search/articles/",
            params={
                "q": tema,
                "pageSize": 10,
            }
        )

        resultados = []

        for registro in data.get("results", []):

            bib = registro.get("bibjson") or {}

            autores = [
                a.get("name", "")
                for a in bib.get("author", [])
            ]

            enlace = ""

            for link in bib.get("link", []):

                if link.get("type") == "fulltext":
                    enlace = link.get("url", "")
                    break

            doi = ""

            for identificador in bib.get("identifier", []):

                if identificador.get("type") == "doi":
                    doi = identificador.get("id", "")
                    break

            resultados.append({
                "titulo": bib.get("title", ""),
                "autores_lista": autores,
                "anio": bib.get("year"),
                "resumen": bib.get("abstract", ""),
                "doi": doi,
                "url": enlace,
                "revista": (
                    bib.get("journal") or {}
                ).get("title", ""),
                "fuente": "DOAJ",
                "tipo_fuente": "academica",
            })

        return resultados

    # ======================================================
    # ARXIV
    # ======================================================

    def _buscar_arxiv(self, tema):

        texto = self._get_text(
            "https://export.arxiv.org/api/query",
            params={
                "search_query": "all:" + tema,
                "start": 0,
                "max_results": 10,
            }
        )

        root = ET.fromstring(texto)

        ns = {
            "atom": "http://www.w3.org/2005/Atom"
        }

        resultados = []

        for item in root.findall("atom:entry", ns):

            titulo = item.findtext(
                "atom:title", default="", namespaces=ns
            )

            resumen = item.findtext(
                "atom:summary", default="", namespaces=ns
            )

            publicado = item.findtext(
                "atom:published", default="", namespaces=ns
            )

            autores = [
                a.findtext(
                    "atom:name", default="", namespaces=ns
                )
                for a in item.findall("atom:author", ns)
            ]

            url = item.findtext(
                "atom:id", default="", namespaces=ns
            )

            resultados.append({
                "titulo": titulo,
                "autores_lista": autores,
                "anio": publicado[:4] if publicado else None,
                "resumen": resumen,
                "doi": "",
                "url": url,
                "revista": "arXiv",
                "fuente": "arXiv",
                "tipo_documento": "preprint",
                "tipo_fuente": "academica",
            })

        return resultados

    # ======================================================
    # CORE
    # ======================================================

    def _buscar_core(self, tema):

        data = self._get_json(
            "https://api.core.ac.uk/v3/search/works",
            params={
                "q": tema,
                "limit": 10,
            }
        )

        resultados = []

        for item in data.get("results", []):

            autores = []

            for autor in item.get("authors", []):

                nombre = autor.get("name")

                if nombre:
                    autores.append(nombre)

            # Evita el error de lista vacía.
            urls = item.get("sourceFulltextUrls") or []

            url = (
                urls[0]
                if urls
                else item.get("downloadUrl")
                or item.get("doi")
                or ""
            )

            resultados.append({
                "titulo": item.get("title", ""),
                "autores_lista": autores,
                "anio": item.get("yearPublished"),
                "resumen": item.get("abstract", ""),
                "doi": item.get("doi", ""),
                "url": url,
                "revista": "",
                "fuente": "CORE",
                "tipo_fuente": "academica",
            })

        return resultados

    # ======================================================
    # OPEN LIBRARY
    # ======================================================

    def _buscar_open_library(self, tema):

        data = self._get_json(
            "https://openlibrary.org/search.json",
            params={
                "q": tema,
                "limit": 10,
            }
        )

        resultados = []

        for item in data.get("docs", []):

            resultados.append({
                "titulo": item.get("title", ""),
                "autores_lista": item.get("author_name", []),
                "anio": item.get("first_publish_year"),
                "resumen": "",
                "doi": "",
                "url": (
                    "https://openlibrary.org"
                    + item.get("key", "")
                ),
                "revista": "",
                "fuente": "Open Library",
                "tipo_documento": "libro",
                "tipo_fuente": "catalogo",
            })

        return resultados

    # ======================================================
    # DUCKDUCKGO
    # ======================================================

    def _buscar_duckduckgo(self, tema):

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
                "titulo": data.get("Heading", tema),
                "autores_lista": [],
                "anio": None,
                "resumen": abstract,
                "doi": "",
                "url": data.get("AbstractURL", ""),
                "revista": "",
                "fuente": "DuckDuckGo",
                "tipo_documento": "contexto web",
                "tipo_fuente": "contexto",
            })

        for item in data.get("RelatedTopics", []):

            if not isinstance(item, dict):
                continue

            subitems = (
                item.get("Topics", [])
                if "Topics" in item
                else [item]
            )

            for subitem in subitems:

                texto = subitem.get("Text", "")
                url = subitem.get("FirstURL", "")

                if not texto or not url:
                    continue

                resultados.append({
                    "titulo": texto[:180],
                    "autores_lista": [],
                    "anio": None,
                    "resumen": texto,
                    "doi": "",
                    "url": url,
                    "revista": "",
                    "fuente": "DuckDuckGo",
                    "tipo_documento": "contexto web",
                    "tipo_fuente": "contexto",
                })

        return resultados[:8]

    # ======================================================
    # WIKIPEDIA
    # ======================================================

    def _buscar_wikipedia(self, tema, idioma):

        endpoint = (
            f"https://{idioma}.wikipedia.org/w/api.php"
        )

        data = self._get_json(
            endpoint,
            params={
                "action": "query",
                "list": "search",
                "srsearch": tema,
                "srlimit": 5,
                "format": "json",
            }
        )

        resultados = []

        for item in (
            data.get("query", {}).get("search", [])
        ):

            titulo = item.get("title", "")
            pageid = item.get("pageid")

            resultados.append({
                "titulo": titulo,
                "autores_lista": [],
                "anio": None,
                "resumen": item.get("snippet", ""),
                "doi": "",
                "url": (
                    f"https://{idioma}.wikipedia.org/"
                    f"?curid={pageid}"
                ),
                "revista": "",
                "fuente": {
                    "es": "Wikipedia ES",
                    "en": "Wikipedia EN",
                    "pt": "Wikipedia PT",
                }.get(idioma, "Wikipedia"),
                "tipo_documento": "enciclopedia",
                "tipo_fuente": "contexto",
                "idioma": idioma,
            })

        return resultados

    def _buscar_wikipedia_es(self, tema):
        return self._buscar_wikipedia(tema, "es")

    def _buscar_wikipedia_en(self, tema):
        return self._buscar_wikipedia(tema, "en")

    def _buscar_wikipedia_pt(self, tema):
        return self._buscar_wikipedia(tema, "pt")

    # ======================================================
    # CIERRE DE SESIÓN
    # ======================================================

    def cerrar(self):

        if self.session:
            self.session.close()
