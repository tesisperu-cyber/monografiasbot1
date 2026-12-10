
"""
MonografiasBot1 — Interfaz Streamlit
=====================================
Versión FREE + anuncio de versión PRO

Ejecutar:
streamlit run app.py
"""

import streamlit as st
import os
import tempfile
import json
from datetime import date

# ── Configuración ─────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="MonografiasBot1",
    page_icon="📚",
    layout="centered"
)

# ── Diseño visual ─────────────────────────────────────────────────────────────

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Syne:wght@700;800&display=swap');

.stApp {
    background: #0a0a0f;
}

header[data-testid="stHeader"] {
    background: transparent;
}

.stTextInput input,
.stTextArea textarea,
.stSelectbox select,
.stNumberInput input {
    background: #12121a !important;
    color: #e8e8f0 !important;
    border: 1px solid #2a2a3d !important;
}

.stButton > button,
.stFormSubmitButton > button {
    background: linear-gradient(135deg,#7c6aff,#ff6a9a);
    color: white;
    border: none;
    border-radius: 10px;
    font-weight: 700;
    font-size: 16px;
    padding: 12px 24px;
    width: 100%;
}

.stButton > button:hover,
.stFormSubmitButton > button:hover {
    opacity: 0.85;
}

.stDownloadButton > button {
    background: linear-gradient(135deg,#22c55e,#16a34a);
    color: white;
    border: none;
    border-radius: 10px;
    font-weight: 700;
    width: 100%;
}
</style>

<div style="text-align:center;padding:20px 0 8px">
  <h1 style="font-family:'Syne',sans-serif;font-weight:800;color:#e8e8f0;
             font-size:36px;margin:0;letter-spacing:-1px;">
    📚 MonografiasBot1
  </h1>
  <p style="color:#7878a0;font-family:monospace;font-size:12px;margin-top:6px;">
    Multi-Agente IA · Groq + LLaMA · 10 Bases de Datos Académicas
  </p>
  <p style="color:#22c55e;font-weight:700;font-size:13px;">
    VERSIÓN GRATUITA · FREE
  </p>
</div>
""", unsafe_allow_html=True)

# ── Anuncio de versión PRO ────────────────────────────────────────────────────

st.markdown("---")

st.markdown("""
<div style="
    background:linear-gradient(135deg,#19152c,#21162a);
    border:1px solid #7c6aff;
    border-radius:14px;
    padding:20px;
    text-align:center;
">
    <h3 style="color:#e8e8f0;margin-top:0;">
        🚀 MonografiasBot1 PRO
    </h3>
    <p style="color:#c5bddf;font-size:14px;">
        Estamos preparando una versión profesional con nuevas
        funcionalidades y herramientas avanzadas para la
        investigación académica.
    </p>
    <span style="
        display:inline-block;
        background:#7c6aff;
        color:white;
        padding:7px 18px;
        border-radius:8px;
        font-weight:bold;
        font-size:13px;
    ">
        PRÓXIMAMENTE
    </span>
</div>
""", unsafe_allow_html=True)

st.markdown("")

if st.button("⭐ Conocer MonografiasBot1 PRO", use_container_width=True):
    st.info(
        "MonografiasBot1 PRO estará disponible próximamente "
        "en PYBOT Store. ¡Gracias por tu interés!"
    )

st.markdown("---")

# ── Estado de sesión ─────────────────────────────────────────────────────────

if "resultado" not in st.session_state:
    st.session_state.resultado = None

# ── Formulario FREE ───────────────────────────────────────────────────────────

st.markdown("### 📝 Genera tu monografía")

with st.form("formulario"):

    st.markdown("#### 🔑 API Key de Groq")

    api_key = st.text_input(
        "API Key",
        type="password",
        placeholder="gsk_..."
    )

    st.caption("Obtén tu clave en https://console.groq.com")

    st.markdown("---")
    st.markdown("### Datos de la Monografía")

    tema = st.text_input(
        "📌 Tema",
        placeholder="Ej: Impacto de la Inteligencia Artificial en la Educación Superior"
    )

    col1, col2 = st.columns(2)

    with col1:
        curso = st.text_input(
            "📖 Curso",
            placeholder="Ej: Metodología de la Investigación"
        )

    with col2:
        especialidad = st.text_input(
            "🎓 Especialidad",
            placeholder="Ej: Ciencias de la Educación"
        )

    col3, col4 = st.columns(2)

    with col3:
        nivel = st.selectbox(
            "📊 Nivel Académico",
            ["PREGRADO", "MAESTRIA", "DOCTORADO"]
        )

    with col4:
        paginas = st.number_input(
            "📄 Cantidad de Páginas",
            min_value=5,
            max_value=200,
            value=20,
            step=5
        )

    st.markdown("---")

    submitted = st.form_submit_button(
        "🚀 Generar Monografía",
        use_container_width=True
    )

# ── Generación de la monografía ───────────────────────────────────────────────

if submitted:

    if not api_key.strip():
        st.error("⚠️ Ingresa tu API Key de Groq.")
        st.stop()

    if not tema.strip():
        st.error("⚠️ Ingresa el tema de la monografía.")
        st.stop()

    if not curso.strip():
        st.error("⚠️ Ingresa el nombre del curso.")
        st.stop()

    if not especialidad.strip():
        st.error("⚠️ Ingresa la especialidad.")
        st.stop()

    datos = {
        "tema": tema.strip(),
        "curso": curso.strip(),
        "especialidad": especialidad.strip(),
        "nivel": nivel,
        "paginas": paginas,
    }

    st.markdown("---")
    st.markdown("### ⚙️ Agentes trabajando...")

    barra = st.progress(0, text="Iniciando...")
    log_box = st.empty()
    logs = []

    def actualizar(msg):

        logs.append(str(msg))

        log_box.markdown(
            "<div style='background:#12121a;border:1px solid #2a2a3d;"
            "border-radius:8px;padding:12px;font-family:monospace;"
            "font-size:12px;color:#a0a0c0'>"
            + "<br>".join(logs)
            + "</div>",
            unsafe_allow_html=True
        )

        etapas = {
            "Buscando": 10,
            "encontradas": 20,
            "Introducción": 35,
            "Introducción completada": 50,
            "Desarrollo": 65,
            "Desarrollo completado": 75,
            "Conclusiones": 82,
            "Conclusiones completadas": 88,
            "Referencias": 92,
            "Referencias completadas": 96,
            "Ensamblando": 98,
        }

        for clave, porcentaje in etapas.items():
            if clave.lower() in str(msg).lower():
                barra.progress(porcentaje, text=str(msg))
                break

    try:

        from orchestrator import Orchestrator

        orquestador = Orchestrator(api_key=api_key.strip())

        resultado = orquestador.ejecutar(
            datos,
            callback=actualizar
        )

        barra.progress(100, text="✅ ¡Completado!")

        st.session_state.resultado = {
            "monografia": resultado["monografia"],
            "secciones": resultado["secciones"],
            "contexto": resultado["contexto"],
            "fuentes": resultado["fuentes_encontradas"],
            "datos": datos,
            "control_calidad": resultado.get("control_calidad", {}),
        }

        st.success("Monografía generada correctamente.")

    except Exception as e:

        st.error(f"❌ Error durante la generación: {str(e)}")
        st.stop()

# ── Resultados y descargas ────────────────────────────────────────────────────

if st.session_state.resultado:

    r = st.session_state.resultado

    monografia = r["monografia"]
    fuentes = r["fuentes"]
    datos = r["datos"]
    secciones = r["secciones"]
    contexto = r["contexto"]

    st.markdown("---")

    st.success(
        f"✅ Monografía generada — {fuentes} fuentes académicas consultadas"
    )

    # ── Auditoría académica ──────────────────────────────────────────────────
    control_calidad = r.get("control_calidad", {})
    if control_calidad:
        st.markdown("### 🔎 Control de calidad académica")
        resumen_qc = control_calidad.get("resumen", {})
        total_qc = resumen_qc.get("total_hallazgos", 0)

        if total_qc:
            st.warning(
                f"Se detectaron {total_qc} observaciones. "
                "No se aplicaron correcciones automáticas; requieren revisión humana."
            )
        else:
            st.success(
                "No se detectaron alertas mediante las reglas automáticas. "
                "Esto no sustituye la revisión académica humana."
            )

        met1, met2, met3, met4 = st.columns(4)
        met1.metric("Críticas", resumen_qc.get("criticos", 0))
        met2.metric("Altas", resumen_qc.get("altos", 0))
        met3.metric("Medias", resumen_qc.get("medios", 0))
        met4.metric("Total", total_qc)

        for indice, hallazgo in enumerate(control_calidad.get("hallazgos", []), start=1):
            titulo_h = (
                f"{hallazgo.get('severidad', 'Observación')} · "
                f"{hallazgo.get('categoria', 'General')} · "
                f"{hallazgo.get('codigo', 'SIN_CODIGO')}"
            )
            with st.expander(titulo_h, expanded=(indice <= 3)):
                st.write(hallazgo.get("observacion", ""))
                st.caption("Evidencia detectada")
                st.code(hallazgo.get("evidencia", "Sin fragmento"), language="text")
                st.markdown("**Acción sugerida:** " + hallazgo.get("accion_sugerida", "Revisar manualmente."))
                st.caption(hallazgo.get("estado", "Pendiente de revisión humana"))

        st.caption(control_calidad.get("limitacion", "La auditoría automática no sustituye la revisión humana."))
        st.download_button(
            label="📥 Descargar informe de control de calidad (JSON)",
            data=json.dumps(control_calidad, ensure_ascii=False, indent=2).encode("utf-8"),
            file_name="control_calidad_monografia.json",
            mime="application/json",
            use_container_width=True,
        )

        st.markdown("---")

    fecha = date.today().strftime("%Y%m%d")

    nombre_base = datos["tema"][:40].replace(" ", "_")

    nombre_base = "".join(
        c for c in nombre_base
        if c.isalnum() or c in ("_", "-")
    )

    col_a, col_b = st.columns(2)

    # ── Descarga TXT ──────────────────────────────────────────────────────────

    with col_a:

        st.download_button(
            label="📄 Descargar TXT",
            data=monografia.encode("utf-8"),
            file_name=f"monografia_{nombre_base}_{fecha}.txt",
            mime="text/plain",
            use_container_width=True
        )

    # ── Descarga Word ─────────────────────────────────────────────────────────

    with col_b:

        try:

            from utils.docx_generator import generar_docx

            with tempfile.NamedTemporaryFile(
                suffix=".docx",
                delete=False
            ) as f:
                ruta_docx = f.name

            try:

                exito = generar_docx(
                    secciones,
                    contexto,
                    ruta_docx
                )

                if exito and os.path.exists(ruta_docx):

                    with open(ruta_docx, "rb") as f:
                        docx_bytes = f.read()

                    st.download_button(
                        label="📝 Descargar Word (.docx)",
                        data=docx_bytes,
                        file_name=f"monografia_{nombre_base}_{fecha}.docx",
                        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        use_container_width=True
                    )

                else:
                    st.warning("⚠️ No se pudo generar el documento Word.")

            finally:

                if os.path.exists(ruta_docx):
                    os.unlink(ruta_docx)

        except Exception as e:

            st.warning(
                f"⚠️ DOCX no disponible: {str(e)[:150]}"
            )

    # ── Vista previa ──────────────────────────────────────────────────────────

    with st.expander("👁️ Vista previa de la monografía"):

        st.text_area(
            "Contenido de la monografía",
            monografia,
            height=500,
            label_visibility="collapsed"
        )

# ── Pie de página ─────────────────────────────────────────────────────────────

st.markdown("---")

st.markdown("""
<div style="text-align:center;color:#7878a0;font-size:12px;padding:10px;">
    Desarrollado por <b style="color:#a99aff;">PYBOT</b><br>
    Inteligencia humana + agentes inteligentes
</div>
""", unsafe_allow_html=True)
