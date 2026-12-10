
"""
MonografiasBot1 V2
==================
Prueba independiente del motor de investigación documental.

Ejecutar:
    streamlit run prueba_buscador.py
"""

import streamlit as st
import pandas as pd
import traceback

from research.buscador import BuscadorAcademico


# ============================================================
# CONFIGURACIÓN
# ============================================================

st.set_page_config(
    page_title="Prueba del buscador académico | MonografiasBot1",
    page_icon="🔎",
    layout="wide"
)

st.title("🔎 MonografiasBot1 V2")
st.subheader("Prueba del motor de búsqueda académica")

st.markdown(
    "Esta aplicación comprueba la recuperación, normalización, "
    "deduplicación y clasificación de documentos."
)

st.divider()


# ============================================================
# ENTRADAS
# ============================================================

tema = st.text_input(
    "Tema de investigación",
    value="inteligencia artificial en educación superior"
)

max_resultados = st.slider(
    "Cantidad máxima de resultados",
    min_value=5,
    max_value=50,
    value=15,
    step=5
)

ejecutar = st.button(
    "🔍 Ejecutar búsqueda",
    type="primary",
    use_container_width=True
)


# ============================================================
# FUNCIONES AUXILIARES
# ============================================================

def obtener(diccionario, clave, defecto=""):
    """Obtiene una clave sin provocar KeyError."""
    if not isinstance(diccionario, dict):
        return defecto

    valor = diccionario.get(clave, defecto)

    return defecto if valor is None else valor


def convertir_a_dataframe(resultados):
    """Convierte resultados a una tabla compatible."""

    filas = []

    for documento in resultados:

        if not isinstance(documento, dict):
            continue

        filas.append({
            "Título": obtener(documento, "titulo"),
            "Autores": obtener(
                documento,
                "autores",
                obtener(documento, "autores_lista", "")
            ),
            "Año": obtener(documento, "anio"),
            "Fuente": obtener(documento, "fuente"),
            "DOI": obtener(documento, "doi"),
            "Pertinencia": obtener(
                documento,
                "puntuacion_pertinencia",
                obtener(documento, "pertinencia", "")
            ),
            "Clasificación": obtener(
                documento,
                "clasificacion",
                obtener(documento, "tipo_documento", "")
            ),
            "Verificación": obtener(
                documento,
                "estado_verificacion"
            ),
            "Texto completo": obtener(
                documento,
                "texto_completo_disponible",
                False
            ),
            "URL": obtener(documento, "url")
        })

    return pd.DataFrame(filas)


# ============================================================
# EJECUCIÓN
# ============================================================

if ejecutar:

    if not tema.strip():
        st.warning("Escribe un tema de investigación.")
        st.stop()

    try:

        with st.spinner(
            "Consultando fuentes académicas y procesando resultados..."
        ):

            buscador = BuscadorAcademico()

            resultados = buscador.buscar(
                tema,
                max_resultados=max_resultados
            )

            informe = getattr(
                buscador,
                "ultimo_informe",
                {}
            )

        if not isinstance(informe, dict):
            informe = {}

        if not isinstance(resultados, list):
            resultados = []

        st.success("Búsqueda finalizada.")

        # ----------------------------------------------------
        # 1. RESUMEN
        # ----------------------------------------------------

        st.header("1. Resumen de la búsqueda")

        total_recuperado = obtener(
            informe,
            "total_recuperado",
            obtener(informe, "total_recuperados", len(resultados))
        )

        total_final = obtener(
            informe,
            "total_final",
            len(resultados)
        )

        fuentes_consultadas = obtener(
            informe,
            "fuentes_consultadas",
            0
        )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Documentos recuperados",
            total_recuperado
        )

        col2.metric(
            "Documentos finales",
            total_final
        )

        col3.metric(
            "Fuentes consultadas",
            fuentes_consultadas
        )

        # ----------------------------------------------------
        # 2. ESTADO DE LAS FUENTES
        # ----------------------------------------------------

        st.header("2. Estado de las fuentes")

        fuentes = obtener(informe, "fuentes", {})

        if isinstance(fuentes, dict) and fuentes:

            filas_fuentes = []

            for nombre, datos in fuentes.items():

                if not isinstance(datos, dict):
                    datos = {}

                filas_fuentes.append({
                    "Fuente": nombre,
                    "Estado": obtener(datos, "estado", "sin_estado"),
                    "Resultados": obtener(datos, "resultados", 0),
                    "Duración (segundos)": obtener(
                        datos,
                        "duracion_segundos",
                        ""
                    ),
                    "Error": obtener(
                        datos,
                        "error",
                        obtener(datos, "detalle", "")
                    )
                })

            st.dataframe(
                pd.DataFrame(filas_fuentes),
                use_container_width=True,
                hide_index=True
            )

        else:
            st.info("El buscador no proporcionó información de las fuentes.")

        # ----------------------------------------------------
        # 3. ERRORES
        # ----------------------------------------------------

        st.header("3. Incidencias de conexión")

        errores = obtener(informe, "errores", {})

        if isinstance(errores, dict) and errores:

            for fuente, detalle in errores.items():

                st.warning(
                    f"**{fuente}:** {detalle}"
                )

        else:
            st.success("No se registraron errores de conexión.")

        # ----------------------------------------------------
        # 4. RESULTADOS
        # ----------------------------------------------------

        st.header("4. Documentos recuperados")

        if resultados:

            df = convertir_a_dataframe(resultados)

            st.dataframe(
                df.drop(columns=["URL"], errors="ignore"),
                use_container_width=True,
                hide_index=True
            )

            # -----------------------------------------------
            # DETALLE DE DOCUMENTOS
            # -----------------------------------------------

            st.subheader("Detalle de los documentos")

            for i, documento in enumerate(resultados, start=1):

                if not isinstance(documento, dict):
                    continue

                titulo = obtener(
                    documento,
                    "titulo",
                    f"Documento {i}"
                )

                with st.expander(f"{i}. {titulo}"):

                    st.write(
                        "**Autores:**",
                        obtener(documento, "autores", "No informados")
                    )

                    st.write(
                        "**Año:**",
                        obtener(documento, "anio", "No informado")
                    )

                    st.write(
                        "**Fuente:**",
                        obtener(documento, "fuente", "No informada")
                    )

                    st.write(
                        "**DOI:**",
                        obtener(documento, "doi", "No disponible")
                    )

                    st.write(
                        "**Estado de verificación:**",
                        obtener(
                            documento,
                            "estado_verificacion",
                            "No informado"
                        )
                    )

                    resumen = obtener(
                        documento,
                        "resumen",
                        obtener(documento, "abstract", "")
                    )

                    if resumen:
                        st.markdown("**Resumen:**")
                        st.write(resumen)

                    url = obtener(documento, "url")

                    if url:
                        st.markdown(f"[Consultar documento]({url})")

        else:

            st.warning(
                "La búsqueda terminó, pero no se recuperaron documentos."
            )

        # ----------------------------------------------------
        # 5. NOTA METODOLÓGICA
        # ----------------------------------------------------

        st.header("5. Nota metodológica")

        nota = obtener(
            informe,
            "nota_metodologica",
            "La recuperación de un registro no implica que "
            "su contenido haya sido verificado ni que sea "
            "pertinente para la investigación."
        )

        st.info(nota)

        st.caption(
            "La recuperación, pertinencia temática, calidad "
            "científica y verificación bibliográfica son "
            "criterios diferentes."
        )

    except Exception as exc:

        st.error("Se produjo un error durante la prueba.")

        st.code(
            f"{type(exc).__name__}: {exc}",
            language="text"
        )

        with st.expander("Ver detalles técnicos"):

            st.code(
                traceback.format_exc(),
                language="python"
            )


else:

    st.info(
        "Introduce un tema y pulsa «Ejecutar búsqueda» "
        "para comenzar."
    )
