
import streamlit as st
import pandas as pd

from research.buscador import BuscadorAcademico

st.set_page_config(
    page_title="Prueba del buscador V2",
    page_icon="🔎",
    layout="wide"
)

st.title("🔎 MonografiasBot1 V2")
st.subheader("Prueba del motor de búsqueda académica")

st.write(
    "Esta aplicación comprueba la recuperación, "
    "normalización y deduplicación de documentos."
)

tema = st.text_input(
    "Tema de investigación",
    value="inteligencia artificial en educación superior"
)

cantidad = st.slider(
    "Cantidad máxima de resultados",
    min_value=5,
    max_value=50,
    value=15
)

if st.button("Ejecutar búsqueda", type="primary"):

    if not tema.strip():
        st.warning("Escribe un tema de investigación.")

    else:

        buscador = BuscadorAcademico()

        with st.spinner("Consultando las fuentes disponibles..."):

            try:
                resultados = buscador.buscar(
                    tema,
                    max_resultados=cantidad
                )

                st.session_state["resultados_prueba"] = resultados
                st.session_state["informe_prueba"] = buscador.ultimo_informe

            except Exception as e:
                st.error(f"Error durante la prueba: {e}")

            finally:
                buscador.cerrar()


if "resultados_prueba" in st.session_state:

    resultados = st.session_state["resultados_prueba"]
    informe = st.session_state["informe_prueba"]

    st.divider()

    st.subheader("1. Resumen de la búsqueda")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Documentos recuperados", informe["total_recuperado"])

    with col2:
        st.metric("Documentos finales", informe["total_final"])

    with col3:
        st.metric(
            "Fuentes consultadas",
            sum(
                1 for f in informe["fuentes"].values()
                if f["estado"] == "consultada"
            )
        )

    st.subheader("2. Estado de las fuentes")

    filas = []

    for nombre, datos in informe["fuentes"].items():

        filas.append({
            "Fuente": nombre,
            "Estado": datos["estado"],
            "Resultados": datos["resultados"],
            "Error": datos["error"] or ""
        })

    st.dataframe(
        pd.DataFrame(filas),
        use_container_width=True,
        hide_index=True
    )

    st.subheader("3. Documentos encontrados")

    if resultados:

        for i, documento in enumerate(resultados, 1):

            with st.expander(
                f"{i}. {documento['titulo']}"
            ):

                st.write("**Autores:**", documento["autores"] or "No disponibles")
                st.write("**Año:**", documento["anio"] or "No disponible")
                st.write("**Fuente:**", documento["fuente"])
                st.write("**Revista:**", documento["revista"] or "No disponible")
                st.write("**DOI:**", documento["doi"] or "No disponible")
                st.write("**URL:**", documento["url"] or "No disponible")
                st.write("**Estado:**", documento["estado_verificacion"])
                st.write("**Tipo de fuente:**", documento["tipo_fuente"])
                st.write("**Académica:**", documento["es_academica"])
                st.write("**Orígenes:**", ", ".join(documento["origenes"]))

                if documento["resumen"]:
                    st.write("**Resumen:**")
                    st.write(documento["resumen"])

    else:
        st.warning("No se recuperaron documentos.")

    st.subheader("4. Informe técnico")

    st.json(informe)
