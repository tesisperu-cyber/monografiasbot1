"""Auditoría determinista de calidad académica para MonografiasBot1.

Este módulo NO reescribe contenidos ni valida la verdad de afirmaciones. Detecta
señales que requieren revisión humana y conserva evidencias breves para cada alerta.
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from typing import Any


class AgenteControlCalidad:
    """Revisa estructura, coherencia, citas y afirmaciones sin editar el texto."""

    SECCIONES_REQUERIDAS = {
        "introduccion": "Introducción",
        "desarrollo": "Desarrollo",
        "conclusiones": "Conclusiones",
        "referencias": "Referencias",
    }

    PATRON_CAPITULO = re.compile(
        r"(?im)^\s*CAP[IÍ]TULO\s+(\d+)\s*[:.\-–]?\s*(.*\S)?\s*$"
    )
    PATRON_SUBCAPITULO = re.compile(r"(?m)^\s*(?:#{1,6}\s*)?(\d+\.\d+)\s+\S.+$")
    PATRON_CITA_PAREN = re.compile(
        r"\(([^()\n]{2,100}?),\s*((?:19|20)\d{2}[a-z]?)\)")
    PATRON_CITA_NARRATIVA = re.compile(
        r"([A-ZÁÉÍÓÚÑ][A-Za-zÁÉÍÓÚÑáéíóúñÜü'’\-]+"
        r"(?:[ \t]+[A-ZÁÉÍÓÚÑ][A-Za-zÁÉÍÓÚÑáéíóúñÜü'’\-]+){0,2}"
        r"(?:[ \t]+et[ \t]+al\.)?)[ \t]+"
        r"\(((?:19|20)\d{2}[a-z]?)\)"
    )
    PATRON_MUESTRA = re.compile(
        r"\b(?:muestra(?:\s+de|\s*,?\s+compuesta\s+por)?|"
        r"participaron|participantes|encuestados|encuestadas|"
        r"se\s+encuest[oó]|n\s*=)\s*(\d{1,6})\b"
        r"|\b(\d{1,6})\s+(?:empleados|trabajadores|estudiantes|"
        r"docentes|participantes|personas|encuestados|encuestadas)\b",
        re.IGNORECASE,
    )
    PATRON_AFIRMACION_CUANT = re.compile(
        r"\b(?:coeficientes?|correlaci[oó]n|significativ[oa]s?|"
        r"regresi[oó]n|mediaci[oó]n|efecto\s+mediador|"
        r"estad[ií]sticamente|hip[oó]tesis\s+(?:se\s+)?(?:confirm[oó]|acept[oó]))\b"
        r"|\b(?:p\s*[<=>]\s*0?\.\d+|R[²2]\s*=\s*\d|"
        r"r\s*=\s*-?\d|β\s*=\s*-?\d)",
        re.IGNORECASE,
    )
    PATRON_NUMERO_PORCENTAJE = re.compile(r"\b\d+(?:[.,]\d+)?\s*%")
    PATRON_SECTOR = re.compile(
        r"\bsector(?:es)?\s+(manufactur\w*|servicios?|educativ\w*|"
        r"financier\w*|agr[ií]col\w*|agroindustriales?|industriales?|"
        r"comerciales?|salud|tur[ií]stic\w*|p[uú]blic\w*|privad\w*|"
        r"textiles?|mineros?|tecnol[oó]gic\w*)\b",
        re.IGNORECASE,
    )

    def auditar(self, secciones: dict[str, str], contexto: dict[str, Any]) -> dict[str, Any]:
        """Devuelve hallazgos auditables; nunca modifica secciones ni contexto."""
        hallazgos: list[dict[str, str]] = []
        textos = {
            nombre: str(secciones.get(nombre, "") or "")
            for nombre in self.SECCIONES_REQUERIDAS
        }

        def agregar(categoria: str, severidad: str, codigo: str,
                    observacion: str, evidencia: str, accion: str) -> None:
            hallazgos.append({
                "categoria": categoria,
                "severidad": severidad,
                "codigo": codigo,
                "observacion": observacion,
                "evidencia": evidencia[:500],
                "accion_sugerida": accion,
                "estado": "Pendiente de revisión humana",
            })

        # A. Integridad mínima de las cuatro secciones.
        for clave, etiqueta in self.SECCIONES_REQUERIDAS.items():
            contenido = textos[clave].strip()
            if not contenido:
                agregar(
                    "Estructura", "Crítica", f"SECCION_VACIA_{clave.upper()}",
                    f"La sección {etiqueta} está vacía.", "(sin contenido)",
                    f"Generar o incorporar la sección {etiqueta} antes de aprobar el documento.",
                )
            elif re.search(r"\[Error en [^\]]+\]", contenido, re.IGNORECASE):
                agregar(
                    "Estructura", "Crítica", f"ERROR_AGENTE_{clave.upper()}",
                    f"La sección {etiqueta} contiene un mensaje de error de un agente.",
                    self._fragmento(contenido, r"\[Error en [^\]]+\]"),
                    "Resolver el error de generación y volver a producir esta sección.",
                )

        # B. Capítulos planificados en la introducción frente a los redactados.
        desarrollo = textos["desarrollo"]
        titulos_cap = list(self.PATRON_CAPITULO.finditer(desarrollo))
        numeros_desarrollo = [int(m.group(1)) for m in titulos_cap]
        if not titulos_cap and desarrollo.strip():
            agregar(
                "Estructura", "Alta", "SIN_TITULOS_CAPITULOS",
                "No se identificaron encabezados con el formato CAPÍTULO N en el desarrollo.",
                self._primeras_lineas(desarrollo),
                "Comprobar que los capítulos estén claramente titulados y numerados.",
            )
        if len(numeros_desarrollo) != len(set(numeros_desarrollo)):
            repetidos = sorted({n for n in numeros_desarrollo if numeros_desarrollo.count(n) > 1})
            agregar(
                "Estructura", "Alta", "NUMERACION_CAPITULOS_REPETIDA",
                f"Se repiten números de capítulo: {repetidos}.",
                "; ".join(m.group(0).strip() for m in titulos_cap),
                "Renumerar los capítulos en orden consecutivo, sin duplicados.",
            )

        intro = textos["introduccion"]
        capitulos_anunciados = self._capitulos_anunciados(intro)
        if capitulos_anunciados and numeros_desarrollo:
            if len(capitulos_anunciados) != len(numeros_desarrollo):
                agregar(
                    "Coherencia", "Alta", "CAPITULOS_INTRO_DESARROLLO",
                    "La introducción anuncia una cantidad de capítulos distinta de la desarrollada.",
                    f"Anunciados en introducción: {len(capitulos_anunciados)}; "
                    f"encabezados detectados en desarrollo: {len(numeros_desarrollo)}.",
                    "Alinear la descripción de la estructura en la introducción con los capítulos realmente incluidos.",
                )

        # C. Numeración de subcapítulos. Alerta solo si el mismo número aparece más de una vez.
        subcaps = self.PATRON_SUBCAPITULO.findall(desarrollo)
        repetidos_sub = sorted({n for n in subcaps if subcaps.count(n) > 1})
        if repetidos_sub:
            agregar(
                "Estructura", "Media", "SUBCAPITULOS_REPETIDOS",
                f"Hay numeración de subcapítulos repetida: {', '.join(repetidos_sub[:12])}.",
                ", ".join(repetidos_sub[:12]),
                "Revisar la jerarquía numérica para que cada subcapítulo corresponda a su capítulo.",
            )

        # D. Inconsistencias de tamaño muestral declaradas en distintas secciones.
        muestras_por_seccion: dict[str, set[int]] = {}
        for clave in ("introduccion", "conclusiones"):
            valores = set()
            for m in self.PATRON_MUESTRA.finditer(textos[clave]):
                valor = m.group(1) or m.group(2)
                if valor:
                    valores.add(int(valor))
            if valores:
                muestras_por_seccion[clave] = valores
        valores_globales = set().union(*muestras_por_seccion.values()) if muestras_por_seccion else set()
        if len(valores_globales) > 1:
            evidencia = "; ".join(
                f"{self.SECCIONES_REQUERIDAS[k]}: {sorted(v)}"
                for k, v in muestras_por_seccion.items()
            )
            agregar(
                "Coherencia", "Crítica", "TAMANOS_MUESTRA_DIVERGENTES",
                "Se detectan cantidades de muestra diferentes entre secciones. Debe confirmarse si describen la misma población o estudios distintos.",
                evidencia,
                "Verificar cada cifra con la fuente o los datos originales; unificar únicamente si se refiere al mismo estudio.",
            )

        # E. Cambios de país explícitos entre introducción y conclusiones.
        paises = [
            "Perú", "Colombia", "México", "Chile", "Argentina", "Brasil",
            "Ecuador", "Bolivia", "España", "Estados Unidos", "Venezuela",
            "Uruguay", "Paraguay", "Costa Rica", "Panamá", "Guatemala",
        ]
        paises_por_seccion = {}
        for clave in ("introduccion", "conclusiones"):
            hallados = {p for p in paises if re.search(rf"\b{re.escape(p)}\b", textos[clave], re.IGNORECASE)}
            if len(hallados) == 1:
                paises_por_seccion[clave] = next(iter(hallados))
        if len(paises_por_seccion) == 2 and len(set(paises_por_seccion.values())) == 2:
            agregar(
                "Coherencia", "Media", "CONTEXTO_GEOGRAFICO_DIVERGENTE",
                "La introducción y las conclusiones parecen situar el estudio en países distintos.",
                f"Introducción: {paises_por_seccion['introduccion']}; conclusiones: {paises_por_seccion['conclusiones']}.",
                "Confirmar el país y el ámbito geográfico del trabajo; conservar variaciones solo cuando se expliquen como comparación.",
            )

        # F. Posibles cambios de sector entre el planteamiento, desarrollo y cierre.
        sectores_por_seccion = {}
        for clave in ("introduccion", "desarrollo", "conclusiones"):
            sectores = set()
            # Solo se consideran frases que sitúan una empresa o una muestra;
            # se excluyen menciones generales a sectores como líneas futuras.
            oraciones = re.split(r"(?<=[.!?])\s+", textos[clave])
            for oracion in oraciones:
                if re.search(r"\b(empresa|empresas|muestra)\b", oracion, re.IGNORECASE):
                    for m in self.PATRON_SECTOR.finditer(oracion):
                        sector = self._normalizar(m.group(1))
                        if sector.startswith("manufactur"):
                            sector = "manufacturero"
                        elif sector.startswith("educativ"):
                            sector = "educativo"
                        elif sector.startswith("financier"):
                            sector = "financiero"
                        elif sector.startswith("agricol"):
                            sector = "agrícola"
                        elif sector.startswith("agroindustrial"):
                            sector = "agroindustrial"
                        elif sector.startswith("industrial"):
                            sector = "industrial"
                        elif sector.startswith("comercial"):
                            sector = "comercial"
                        elif sector.startswith("turistic"):
                            sector = "turístico"
                        elif sector.startswith("public"):
                            sector = "público"
                        elif sector.startswith("privad"):
                            sector = "privado"
                        elif sector.startswith("tecnologic"):
                            sector = "tecnológico"
                        elif sector.startswith("textil"):
                            sector = "textil"
                        elif sector.startswith("minero"):
                            sector = "minero"
                        sectores.add(sector)
            if sectores:
                sectores_por_seccion[clave] = sectores
        sectores_todos = set().union(*sectores_por_seccion.values()) if sectores_por_seccion else set()
        sectores_distintos = len(sectores_todos) > 1
        if sectores_distintos:
            evidencia = "; ".join(
                f"{self.SECCIONES_REQUERIDAS[k]}: {', '.join(sorted(v))}"
                for k, v in sectores_por_seccion.items()
            )
            agregar(
                "Coherencia", "Media", "CONTEXTO_SECTORIAL_DIVERGENTE",
                "Se mencionan sectores distintos en frases que describen empresas o muestras a lo largo del documento. Puede ser una comparación válida, pero debe explicitarse.",
                evidencia,
                "Confirmar cuál es el sector objeto de la monografía y diferenciarlo de los sectores citados solo como antecedentes o ejemplos.",
            )

        # G. Citas del texto frente a la lista de referencias.
        ref_text = textos["referencias"]
        citas = self._extraer_citas("\n".join(textos[k] for k in ("introduccion", "desarrollo", "conclusiones")))
        entradas_ref = self._agrupar_entradas_referencias(ref_text)
        citas_sin_ref = []
        for autor, anio in citas:
            autor_clave = self._normalizar(autor)
            apellido = autor_clave.split()[0] if autor_clave else ""
            coincidencia = any(
                anio in entrada
                and (autor_clave in self._normalizar(entrada)
                     or (apellido and apellido in self._normalizar(entrada)))
                for entrada in entradas_ref
            )
            if not coincidencia:
                citas_sin_ref.append(f"{autor} ({anio})")
        if citas_sin_ref:
            agregar(
                "Referencias", "Alta", "CITAS_SIN_REFERENCIA_DETECTADA",
                "Algunas citas del texto no encuentran una coincidencia clara por autor y año en la lista de referencias.",
                "; ".join(citas_sin_ref[:15]),
                "Comprobar cada cita contra la referencia completa; añadir la fuente faltante o corregir autor/año si corresponde.",
            )

        # H. Referencias aparentemente incompletas (regla orientativa, no validación APA exhaustiva).
        lineas_ref = [ln.strip(" -*\t") for ln in ref_text.splitlines() if ln.strip()]
        lineas_ref = [
            ln for ln in lineas_ref
            if not ln.lower().startswith(("referencias", "bibliografía", "fin del documento"))
            and "formato apa" not in ln.lower()
            and not re.fullmatch(r"[=─_\-\s]{5,}", ln)
        ]
        refs_incompletas = [
            ln for ln in lineas_ref
            if len(ln) < 45 or not re.search(r"\((?:19|20)\d{2}|\(s\.\s*f\.?\)", ln, re.IGNORECASE)
        ]
        if refs_incompletas:
            agregar(
                "Referencias", "Media", "REFERENCIAS_METADATOS_INCOMPLETOS",
                "Hay entradas bibliográficas muy breves o sin año identificable; la regla es orientativa y requiere revisión manual.",
                " | ".join(refs_incompletas[:8]),
                "Completar autor, fecha, título, fuente editorial o revista y DOI/URL cuando corresponda; verificar la ficha original.",
            )

        # I. Afirmaciones empíricas o estadísticas que requieren respaldo identificable.
        conclusiones = textos["conclusiones"]
        rangos_empiricos = []
        for patron in (self.PATRON_AFIRMACION_CUANT, self.PATRON_NUMERO_PORCENTAJE, self.PATRON_MUESTRA):
            rangos_empiricos.extend((m.start(), m.end()) for m in patron.finditer(conclusiones))
        alertas_empiricas = self._unir_ventanas(conclusiones, rangos_empiricos)
        if alertas_empiricas:
            agregar(
                "Afirmaciones y evidencia", "Alta", "RESULTADOS_REQUIEREN_RESPALDO",
                "Las conclusiones contienen cifras, tamaños muestrales o afirmaciones de resultados estadísticos. El sistema no puede confirmar su veracidad con el texto generado solamente.",
                " | ".join(alertas_empiricas[:8]),
                "Verificar que cada afirmación esté respaldada por datos suministrados o por una fuente identificable. Si no existe respaldo, retirar o reformular como propuesta teórica.",
            )

        # J. Resumen del control.
        orden = {"Crítica": 0, "Alta": 1, "Media": 2, "Baja": 3}
        hallazgos.sort(key=lambda x: (orden.get(x["severidad"], 9), x["categoria"], x["codigo"]))
        conteo = defaultdict(int)
        for h in hallazgos:
            conteo[h["severidad"]] += 1

        return {
            "version": "1.0",
            "estado": "Requiere revisión humana" if hallazgos else "Sin alertas automáticas detectadas",
            "aprobacion_humana_requerida": True,
            "correcciones_automaticas": False,
            "limitacion": (
                "La auditoría aplica reglas deterministas. Detecta señales y no demuestra que una afirmación sea falsa; "
                "tampoco sustituye la verificación de fuentes, DOI, datos ni el juicio académico."
            ),
            "resumen": {
                "total_hallazgos": len(hallazgos),
                "criticos": conteo["Crítica"],
                "altos": conteo["Alta"],
                "medios": conteo["Media"],
                "bajos": conteo["Baja"],
            },
            "hallazgos": hallazgos,
        }

    @staticmethod
    def _agrupar_entradas_referencias(texto: str) -> list[str]:
        """Agrupa líneas de una misma referencia para cotejar autor y año juntos."""
        entradas = []
        actual = ""
        for linea in texto.splitlines():
            limpia = linea.strip(" -*\t")
            if not limpia:
                continue
            if limpia.lower().startswith(("referencias", "bibliografía", "fin del documento")):
                continue
            if "formato apa" in limpia.lower() or re.fullmatch(r"[=─_\-\s]{5,}", limpia):
                continue
            if re.search(r"\((?:19|20)\d{2}|\(s\.\s*f\.?\)", limpia, re.IGNORECASE):
                if actual:
                    entradas.append(actual)
                actual = limpia
            elif actual:
                actual += " " + limpia
            else:
                actual = limpia
        if actual:
            entradas.append(actual)
        return entradas

    @staticmethod
    def _normalizar(texto: str) -> str:
        texto = unicodedata.normalize("NFKD", texto or "")
        texto = "".join(c for c in texto if not unicodedata.combining(c))
        return re.sub(r"\s+", " ", texto.lower()).strip()

    @classmethod
    def _extraer_citas(cls, texto: str) -> list[tuple[str, str]]:
        encontradas: set[tuple[str, str]] = set()
        for m in cls.PATRON_CITA_PAREN.finditer(texto):
            autor = re.split(r"\s+(?:&|y|and)\s+|,", m.group(1).strip(), maxsplit=1)[0]
            autor = re.sub(r"\bet\s+al\.?$", "", autor, flags=re.IGNORECASE).strip()
            if autor:
                encontradas.add((autor, m.group(2)))
        for m in cls.PATRON_CITA_NARRATIVA.finditer(texto):
            autor = re.sub(r"\bet\s+al\.?$", "", m.group(1), flags=re.IGNORECASE).strip()
            if autor:
                encontradas.add((autor, m.group(2)))
        return sorted(encontradas)

    @staticmethod
    def _capitulos_anunciados(intro: str) -> set[int]:
        numeros = {int(n) for n in re.findall(r"\bcap[ií]tulo\s+(\d+)\b", intro, re.IGNORECASE)}
        ordinales = {
            1: r"\b(?:primer|primero)\s+cap[ií]tulo\b",
            2: r"\bsegundo\s+cap[ií]tulo\b",
            3: r"\btercer(?:o)?\s+cap[ií]tulo\b",
            4: r"\bcuarto\s+cap[ií]tulo\b",
            5: r"\bquinto\s+cap[ií]tulo\b",
            6: r"\bsexto\s+cap[ií]tulo\b",
            7: r"\bs[eé]ptimo\s+cap[ií]tulo\b",
            8: r"\boctavo\s+cap[ií]tulo\b",
        }
        for n, patron in ordinales.items():
            if re.search(patron, intro, re.IGNORECASE):
                numeros.add(n)
        return numeros

    @staticmethod
    def _fragmento(texto: str, patron: str) -> str:
        m = re.search(patron, texto, re.IGNORECASE)
        return m.group(0) if m else texto[:250]

    @staticmethod
    def _primeras_lineas(texto: str, max_lineas: int = 5) -> str:
        lineas = [ln.strip() for ln in texto.splitlines() if ln.strip()]
        return " | ".join(lineas[:max_lineas])[:500]


    @staticmethod
    def _unir_ventanas(texto: str, rangos: list[tuple[int, int]], separacion: int = 150) -> list[str]:
        """Une alertas próximas para mostrar fragmentos legibles y no repetidos."""
        if not rangos:
            return []
        ordenados = sorted(rangos)
        unidos = []
        inicio, fin = ordenados[0]
        for siguiente_inicio, siguiente_fin in ordenados[1:]:
            if siguiente_inicio <= fin + separacion:
                fin = max(fin, siguiente_fin)
            else:
                unidos.append(AgenteControlCalidad._ventana(texto, inicio, fin, radio=100))
                inicio, fin = siguiente_inicio, siguiente_fin
        unidos.append(AgenteControlCalidad._ventana(texto, inicio, fin, radio=100))
        return unidos

    @staticmethod
    def _ventana(texto: str, inicio: int, fin: int, radio: int = 90) -> str:
        a = max(0, inicio - radio)
        b = min(len(texto), fin + radio)
        return re.sub(r"\s+", " ", texto[a:b]).strip()
