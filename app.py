import io
import pandas as pd
import streamlit as st
import folium
from streamlit_folium import st_folium
from branca.colormap import linear

from branca.element import Template, MacroElement

def agregar_barra_color(mapa, vmin, vmax, titulo):
    vmid = (vmin + vmax) / 2

    html = f"""
    {{% macro html(this, kwargs) %}}
    <div style="
        position: fixed;
        bottom: 30px;
        left: 30px;
        width: 480px;
        height: 70px;
        z-index: 9999;
        background-color: white;
        border: 2px solid black;
        border-radius: 6px;
        padding: 10px;
        font-size: 11px;
        color: black;
        box-shadow: 2px 2px 6px rgba(0,0,0,0.3);
    ">
        <div style="font-weight: bold; margin-bottom: 6px;">{titulo}</div>

        <div style="
            width: 440px;
            height: 16px;
            background: linear-gradient(to right, #440154, #3b528b, #21918c, #5ec962, #fde725);
            border-radius: 3px;
            margin-bottom: 4px;
        "></div>

        <div style="
            display: flex;
            justify-content: space-between;
            width: 440px;
        ">
            <span>{vmin:.2f}</span>
            <span>{vmid:.2f}</span>
            <span>{vmax:.2f}</span>
        </div>
    </div>
    {{% endmacro %}}
    """

    macro = MacroElement()
    macro._template = Template(html)
    mapa.get_root().add_child(macro)

st.set_page_config(page_title="Quality water map", layout="wide")
st.image("Logo_FullColor.png", width=300)
st.title("Quality water map")
st.write(
    "Load a CSV file with the columns: "
    "`Tiempo_s`, `pH`, `TDS_ppm`, `Latitud`, `Longitud`."
)

REQUIRED_COLUMNS = ["Tiempo_s", "pH", "TDS_ppm", "Latitud", "Longitud"]


def leer_csv_automatico(uploaded_file) -> pd.DataFrame:
    content = uploaded_file.getvalue()

    try:
        df = pd.read_csv(io.BytesIO(content), sep=None, engine="python")
        return df
    except Exception:
        pass

    for sep in ["\t", ";", ","]:
        try:
            df = pd.read_csv(io.BytesIO(content), sep=sep)
            if df.shape[1] > 1:
                return df
        except Exception:
            continue

    raise ValueError("The file could not be read. Check the CSV delimiter.")


def validar_dataframe(df: pd.DataFrame):
    faltantes = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if faltantes:
        raise ValueError(f"Required columns are missing: {', '.join(faltantes)}")


def limpiar_datos(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    for col in REQUIRED_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=REQUIRED_COLUMNS).reset_index(drop=True)
    return df


def crear_mapa(df: pd.DataFrame, variable: str, radio: int = 6):
    centro_lat = df["Latitud"].mean()
    centro_lon = df["Longitud"].mean()

    mapa = folium.Map(
        location=[centro_lat, centro_lon],
        zoom_start=18,
        tiles=None,
        control_scale=True
    )

    # Fondo satelital
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Esri World Imagery",
        name="Satélite",
        overlay=False,
        control=True
    ).add_to(mapa)

    # Opcional: mapa de calles para alternar
    folium.TileLayer(
        tiles="OpenStreetMap",
        name="Calles",
        overlay=False,
        control=True
    ).add_to(mapa)

    vmin = float(df[variable].min())
    vmax = float(df[variable].max())

    if variable == "pH":
        titulo_leyenda = "pH scale"
    else:
        titulo_leyenda = "TDS (ppm) scale"

    colormap = linear.viridis.scale(vmin, vmax)
#    colormap.caption = titulo_leyenda
#    colormap.format = "%.2f"
#
#    colormap.style = {
#        "font-size": "4px",
#        "background-color": "white",
#        "padding": "5px",
#        "border-radius": "5px"
#    }
#
#    colormap.add_to(mapa)
    
    agregar_barra_color(mapa, vmin, vmax, titulo_leyenda)


    for _, row in df.iterrows():
        valor = float(row[variable])
        color = colormap(valor)

        popup_html = f"""
        <b>Tiempo (s):</b> {row['Tiempo_s']}<br>
        <b>pH:</b> {row['pH']}<br>
        <b>TDS (ppm):</b> {row['TDS_ppm']}<br>
        <b>Latitud:</b> {row['Latitud']}<br>
        <b>Longitud:</b> {row['Longitud']}
        """

        folium.CircleMarker(
            location=[row["Latitud"], row["Longitud"]],
            radius=radio,
            popup=folium.Popup(popup_html, max_width=300),
            tooltip=f"{variable}: {valor:.2f}",
            color=None,
            fill=True,
            fill_color=color,
            fill_opacity=0.85
        ).add_to(mapa)

    folium.LayerControl().add_to(mapa)
    return mapa, vmin, vmax


uploaded_file = st.file_uploader(
    "Drag your CSV file here",
    type=["csv", "txt"]
)

if uploaded_file is not None:
    try:
        df = leer_csv_automatico(uploaded_file)
        validar_dataframe(df)
        df = limpiar_datos(df)

        if df.empty:
            st.warning("No valid data to plot.")
            st.stop()

        st.success(f"File uploaded successfully. Valid records: {len(df)}")

        with st.expander("Data preview"):
            st.dataframe(df, use_container_width=True)

        col1, col2 = st.columns([1, 3])

        with col1:
            st.subheader("Options")
            radio = st.slider("Point size", min_value=3, max_value=12, value=6)

            st.subheader("Summary")
            st.write(f"**Minimum pH:** {df['pH'].min():.2f}")
            st.write(f"**Maximum pH:** {df['pH'].max():.2f}")
            st.write(f"**Minimum TDS:** {df['TDS_ppm'].min():.2f} ppm")
            st.write(f"**Maximum TDS:** {df['TDS_ppm'].max():.2f} ppm")

        with col2:
            tab_ph, tab_tds = st.tabs(["pH", "TDS"])

            with tab_ph:
                mapa_ph, vmin_ph, vmax_ph = crear_mapa(df, "pH", radio=radio)
                st_folium(mapa_ph, use_container_width=True, height=600)
                st.caption(f"pH range: {vmin_ph:.2f} - {vmax_ph:.2f}")

            with tab_tds:
                mapa_tds, vmin_tds, vmax_tds = crear_mapa(df, "TDS_ppm", radio=radio)
                st_folium(mapa_tds, use_container_width=True, height=600)
                st.caption(f"TDS range: {vmin_tds:.2f} - {vmax_tds:.2f} ppm")

    except Exception as e:
        st.error(f"Error processing the file: {e}")

else:
    st.info("Upload a CSV file to visualize the data on the satellite image.")