"""Genera el tablero index.html (en la raíz del repositorio) con folium.

Reutiliza los datos y cálculos de mapa1_puntos, mapa2_coropleta y mapa3_raster.
"""

import html

import branca
import folium
import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from branca.element import Element, MacroElement
from folium.plugins import HeatMap
from jinja2 import Template
from rasterio.warp import Resampling, calculate_default_transform, reproject, transform_bounds

import mapa1_puntos as m1
import mapa2_coropleta as m2
import mapa3_raster as m3

SALIDA = m1.RAIZ / "index.html"
ALTO = 560  # alto de cada mapa en píxeles
CAPA_GRILLA = "Población 2020 (grilla de 1 km)"
CAPA_CAMBIO = "Cambio por distrito 2000-2020"

# Tema rosa del tablero
PUNTO = "#d6246e"
PUNTO_DUDOSO = "#333333"  # gris oscuro: el rojo se confundiría con el rosa
CALOR = {0.2: "#f9bdd7", 0.4: "#f18cbb", 0.65: "#dd3d8b", 1.0: "#8a0f50"}
COROPLETA = ["#fad1e3", "#f29ac2", "#e5609f", "#c2307a", "#80154d"]
# Cambio por distrito: verde = baja, gris = casi sin cambio, rosa = sube
CAMBIO = ["#3f7d1e", "#8bc653", "#d3ecb6", "#e6e6e6", "#f9cde3", "#e57fb8", "#b8166f"]

# Grilla de población: personas por celda (un solo tono, de claro a oscuro)
GRILLA_CORTES = [2, 5, 10, 30, 100]
GRILLA_COLORES = ["#fde6f0", "#f9bdd7", "#f18cbb", "#dd559a", "#ad2a72", "#6d1146"]
GRILLA_ETIQUETAS = ["menos de 2", "2 a 5", "5 a 10", "10 a 30", "30 a 100", "100 o más"]

NOMBRES_SIN_DATO = {
    "AMAZONAS": "Amazonas",
    "AREQUIPA": "Arequipa",
    "AYACUCHO": "Ayacucho",
    "CAJAMARCA": "Cajamarca",
    "CALLAO": "Callao",
    "JUNIN": "Junín",
    "LIMA": "Lima",
    "MADREDEDIOS": "Madre de Dios",
    "TUMBES": "Tumbes",
}

PEGADOS = {
    "Franciscode ": "Francisco de ",
    "Franciscodel ": "Francisco del ",
    "Isidrode ": "Isidro de ",
    "Juande ": "Juan de ",
    "Rodríguezde ": "Rodríguez de ",
}

ESTILO = """
<style>
  html, body { height: auto !important; }
  body { font-family: "Segoe UI", system-ui, sans-serif; color: #191919;
         background: #fffafc; padding-bottom: 32px !important; }
  a { color: #ad1f68; }
  .caja, .folium-map { max-width: 1100px; margin-left: auto !important;
                       margin-right: auto !important; }
  .caja { padding: 0 8px; }
  .caja h1 { font-size: 28px; font-weight: 700; margin: 28px 0 4px; color: #ad1f68; }
  .caja h2 { font-size: 20px; font-weight: 600; margin: 36px 0 4px; color: #ad1f68; }
  p { color: #555; margin-bottom: 8px; }
  .cifras { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
            gap: 12px; margin-top: 16px; }
  .cifra { background: #fdeef5; border: 1px solid #f4bcd7; border-radius: 8px;
           padding: 14px 16px; }
  .cifra b { display: block; font-size: 30px; font-weight: 700; color: #ad1f68; }
  .cifra span { color: #555; font-size: 14px; }
  .leyenda-mapa { background: rgba(255,255,255,.95); border-radius: 6px;
                  box-shadow: 0 1px 5px rgba(0,0,0,.3); padding: 8px 12px;
                  font-size: 13px; line-height: 19px; color: #191919; }
  .leyenda-mapa strong { display: block; margin-bottom: 2px; }
  .leyenda-mapa div { white-space: nowrap; }
  .leyenda-mapa i { display: inline-block; width: 12px; height: 12px; margin-right: 6px;
                    vertical-align: -1px; border: 1px solid rgba(0,0,0,.15); }
  footer { margin-top: 36px; font-size: 14px; border-top: 1px solid #f4bcd7;
           padding-top: 12px; }
  #aviso { background: #fff3cd; border: 1px solid #e8cf7a; border-radius: 8px;
           padding: 10px 14px; margin-top: 16px; }
</style>
"""


class Bloque(MacroElement):
    """HTML que queda en el lugar en que se añade, entre un mapa y otro."""

    _template = Template(
        "{% macro html(this, kwargs) %}{{ this.contenido }}{% endmacro %}"
    )

    def __init__(self, contenido):
        super().__init__()
        self.contenido = contenido


def numero(valor, decimales=0):
    """437850 -> '437 850'; 23.77 -> '23,8'."""
    return f"{valor:,.{decimales}f}".replace(",", " ").replace(".", ",")


class Leyenda(MacroElement):
    """Leyenda dentro del mapa, arriba a la izquierda (debajo del zoom).

    Si se indica una capa, la leyenda aparece y desaparece junto con ella.
    """

    _template = Template(
        """
        {% macro script(this, kwargs) %}
        (function () {
          var mapa = {{ this._parent.get_name() }};
          var control = L.control({position: "topleft"});
          var caja = L.DomUtil.create("div", "leyenda-mapa");
          caja.innerHTML = {{ this.contenido|tojson }};
          control.onAdd = function () {
            L.DomEvent.disableClickPropagation(caja);
            return caja;
          };
          control.addTo(mapa);
          var capa = {{ this.capa|tojson }};
          if (capa) {
            caja.style.display = {{ this.visible|tojson }} ? "" : "none";
            mapa.on("overlayadd", function (e) {
              if (e.name === capa) caja.style.display = "";
            });
            mapa.on("overlayremove", function (e) {
              if (e.name === capa) caja.style.display = "none";
            });
          }
        })();
        {% endmacro %}
        """
    )

    def __init__(self, titulo, pares, capa=None, visible=True):
        super().__init__()
        self.contenido = f"<strong>{titulo}</strong>" + "".join(
            f'<div><i style="background:{color}"></i>{html.escape(texto)}</div>'
            for color, texto in pares
        )
        self.capa = capa
        self.visible = visible


def seccion(titulo, texto):
    return Bloque(f'<div class="caja"><h2>{titulo}</h2><p>{texto}</p></div>')


def nuevo_mapa(**opciones):
    mapa = folium.Map(
        location=[-9.2, -75.0], zoom_start=5, tiles=None, height=ALTO, **opciones
    )
    folium.TileLayer("OpenStreetMap", name="OpenStreetMap").add_to(mapa)
    return mapa


def nombre_distrito(nombre):
    """Como m3.separar, y además despega el 'de' que GADM deja unido."""
    texto = m3.separar(nombre)
    for pegado, suelto in PEGADOS.items():
        texto = texto.replace(pegado, suelto)
    return texto


def encabezado(puntos, departamentos, distritos):
    conteo = departamentos.dropna(subset=["compromisos"])
    mayor = conteo.loc[conteo["compromisos"].idxmax()]
    total = len(puntos)
    pob_2000 = distritos["poblacion_2000"].sum()
    pob_2020 = distritos["poblacion_2020"].sum()
    cifras = [
        (numero(total), f"compromisos abiertos, en {puntos['NOMBRE DEL CASO'].nunique()} casos"),
        (
            f"{len(conteo)} de {len(departamentos)}",
            "departamentos con compromisos (24 departamentos y el Callao)",
        ),
        (
            numero(mayor["compromisos"]),
            f"en {m2.nombre_visible(mayor['region'])}, el departamento con más "
            f"({numero(mayor['compromisos'] / total * 100)} %)",
        ),
        (
            numero(pob_2020),
            "habitantes estimados en Amazonas en 2020 "
            f"({(pob_2020 / pob_2000 - 1) * 100:+.1f} % desde 2000)".replace(".", ","),
        ),
    ]
    tarjetas = "".join(
        f'<div class="cifra"><b>{valor}</b><span>{texto}</span></div>'
        for valor, texto in cifras
    )
    return Bloque(
        '<div class="caja"><h1>Compromisos de diálogo y población en el Perú</h1>'
        "<p>Compromisos abiertos en espacios de diálogo (junio 2026) y población de "
        "Amazonas, 2000 a 2020.</p>"
        '<div id="aviso" hidden>El fondo de OpenStreetMap no carga si este archivo se '
        "abre con doble clic. Ábrelo con <b>ver_tablero.bat</b>.</div>"
        "<script>if (location.protocol === 'file:') "
        "document.getElementById('aviso').hidden = false;</script>"
        f'<div class="cifras">{tarjetas}</div></div>'
    )


def mapa_puntos(puntos):
    mapa = nuevo_mapa()
    m1.agregar_puntos(mapa, puntos, color=PUNTO, color_dudoso=PUNTO_DUDOSO)
    return mapa


def mapa_calor(puntos):
    mapa = nuevo_mapa()
    HeatMap(
        puntos[["LATITUD", "LONGITUD"]].values.tolist(),
        radius=22,
        blur=18,
        min_opacity=0.35,
        max_zoom=7,
        gradient=CALOR,
    ).add_to(mapa)
    m1.encuadrar(mapa, puntos)
    return mapa


def rosa_de(n):
    """Mismos intervalos que el mapa 2, en tonos rosa."""
    if pd.isna(n):
        return m2.GRIS
    return COROPLETA[m2.COLORES.index(m2.color_de(n))]


def mapa_coropleta(departamentos):
    datos = departamentos.copy()
    datos["departamento"] = [
        NOMBRES_SIN_DATO[c] if pd.isna(r) else m2.nombre_visible(r)
        for c, r in zip(datos["clave"], datos["region"])
    ]
    datos["dato"] = [
        "Sin datos" if pd.isna(n) else str(int(n)) for n in datos["compromisos"]
    ]
    datos["color"] = [rosa_de(n) for n in datos["compromisos"]]
    datos["geometry"] = datos.geometry.simplify(0.003)

    mapa = nuevo_mapa()
    folium.GeoJson(
        datos[["departamento", "dato", "color", "geometry"]],
        style_function=lambda f: {
            "fillColor": f["properties"]["color"],
            "color": "#ffffff",
            "weight": 1,
            "fillOpacity": 0.8,
        },
        highlight_function=lambda f: {"color": "#191919", "weight": 2.5},
        tooltip=folium.GeoJsonTooltip(
            fields=["departamento", "dato"], aliases=["Departamento:", "Compromisos:"]
        ),
    ).add_to(mapa)
    oeste, sur, este, norte = datos.total_bounds
    mapa.fit_bounds([[sur, oeste], [norte, este]])
    return mapa


def imagen_grilla(ruta):
    """Raster de población como imagen RGBA en la proyección del mapa web."""
    with rasterio.open(ruta) as src:
        transform, ancho, alto = calculate_default_transform(
            src.crs, "EPSG:3857", src.width, src.height, *src.bounds
        )
        datos = np.full((alto, ancho), src.nodata, dtype="float32")
        reproject(
            rasterio.band(src, 1),
            datos,
            dst_transform=transform,
            dst_crs="EPSG:3857",
            dst_nodata=src.nodata,
            resampling=Resampling.nearest,
        )
        sin_dato = datos == src.nodata
    colores = np.array(
        [[int(c[i : i + 2], 16) for i in (1, 3, 5)] + [215] for c in GRILLA_COLORES],
        dtype="uint8",
    )
    imagen = colores[np.digitize(datos, GRILLA_CORTES)]
    imagen[sin_dato, 3] = 0

    izquierda, abajo = transform * (0, alto)
    derecha, arriba = transform * (ancho, 0)
    oeste, sur, este, norte = transform_bounds(
        "EPSG:3857", "EPSG:4326", izquierda, abajo, derecha, arriba
    )
    return imagen, [[sur, oeste], [norte, este]]


def mapa_region(contorno, distritos):
    mapa = nuevo_mapa(zoom_snap=0.25)
    # La grilla va en un panel propio, debajo de los polígonos
    folium.map.CustomPane("grilla", z_index=350).add_to(mapa)
    imagen, limites = imagen_grilla(m3.DATOS / f"{m3.DEPARTAMENTO.lower()}_ppp_2020.tif")
    folium.raster_layers.ImageOverlay(
        imagen,
        bounds=limites,
        name=CAPA_GRILLA,
        pane="grilla",
        overlay=True,
        show=True,
    ).add_to(mapa)

    folium.GeoJson(
        contorno[["geometry"]],
        style_function=lambda f: {"fill": False, "color": "#191919", "weight": 2},
        control=False,
        interactive=False,
    ).add_to(mapa)

    datos = distritos.copy()
    clases = pd.cut(
        datos["cambio_pct"], [-float("inf"), *m3.CORTES, float("inf")], labels=False
    )
    datos["color"] = [CAMBIO[c] for c in clases]
    datos["distrito"] = datos["NAME_3"].map(nombre_distrito)
    datos["provincia"] = datos["NAME_2"].map(nombre_distrito)
    datos["p2000"] = datos["poblacion_2000"].map(numero)
    datos["p2020"] = datos["poblacion_2020"].map(numero)
    datos["cambio"] = [f"{c:+.1f} %".replace(".", ",") for c in datos["cambio_pct"]]
    datos["geometry"] = datos.geometry.simplify(0.001)
    campos = ["distrito", "provincia", "p2000", "p2020", "cambio"]

    capa = folium.FeatureGroup(name=CAPA_CAMBIO, show=False)
    folium.GeoJson(
        datos[campos + ["color", "geometry"]],
        style_function=lambda f: {
            "fillColor": f["properties"]["color"],
            "color": "#404040",
            "weight": 0.7,
            "fillOpacity": 0.8,
        },
        highlight_function=lambda f: {"color": "#000000", "weight": 2.5},
        tooltip=folium.GeoJsonTooltip(
            fields=campos,
            aliases=["Distrito:", "Provincia:", "Población 2000:", "Población 2020:", "Cambio:"],
        ),
    ).add_to(capa)
    capa.add_to(mapa)
    folium.LayerControl(collapsed=False).add_to(mapa)

    oeste, sur, este, norte = contorno.total_bounds
    mapa.fit_bounds([[sur, oeste], [norte, este]])
    return mapa


def pie(resumen):
    return Bloque(
        '<div class="caja"><footer><strong>Fuentes</strong><ul>'
        '<li>Compromisos: <a href="https://www.datosabiertos.gob.pe">Plataforma Nacional de '
        "Datos Abiertos</a>, Compromisos Abiertos en Espacios de Diálogo, Jun2026.</li>"
        '<li>Límites: <a href="https://gadm.org">GADM 4.1</a>, niveles 1 y 3.</li>'
        '<li>Población: <a href="https://www.worldpop.org">WorldPop</a>, 1 km, 2000 y 2020 '
        "(estimaciones modeladas).</li>"
        '<li>Mapa base: © <a href="https://www.openstreetmap.org/copyright">colaboradores '
        "de OpenStreetMap</a>.</li></ul>"
        f"<p>Ajustes a las coordenadas: se quitó un «?» en {resumen['con_interrogacion']} "
        f"latitudes y se puso el signo menos en {resumen['signo_corregido']}. "
        f"{resumen['dudosos']} puntos siguen sin coincidir con su región declarada.</p>"
        "</footer></div>"
    )


def main():
    puntos, resumen = m1.cargar()
    departamentos, _ = m2.contar()
    contorno, distritos = m3.calcular()

    pagina = branca.element.Figure(title="Compromisos de diálogo y población en el Perú")
    pagina.header.add_child(Element(ESTILO), name="estilo_tablero")
    pagina.add_child(encabezado(puntos, departamentos, distritos))

    pagina.add_child(
        seccion(
            "1. Dónde están los compromisos",
            "Un punto por compromiso; haz clic para ver el caso. Los que comparten "
            "coordenada se separaron un poco para que se vean.",
        )
    )
    mapa = mapa_puntos(puntos)
    Leyenda(
        "Puntos",
        [(PUNTO, "ubicación coherente"), (PUNTO_DUDOSO, "ubicación dudosa")],
    ).add_to(mapa)
    pagina.add_child(mapa)

    pagina.add_child(
        seccion(
            "2. Dónde se concentran",
            "Mapa de calor de los mismos puntos: del rosa claro (pocos) al fucsia oscuro (muchos). "
            "La intensidad cambia al acercar o alejar.",
        )
    )
    pagina.add_child(mapa_calor(puntos))

    pares = [
        (color, f"{a} a {b}" if b else f"{a} o más")
        for (a, b), color in zip(m2.CLASES, COROPLETA)
    ]
    pagina.add_child(
        seccion(
            "3. Compromisos por departamento",
            "Pasa el cursor sobre un departamento para ver su dato. El departamento es "
            "el que declara el CSV.",
        )
    )
    mapa = mapa_coropleta(departamentos)
    Leyenda("Compromisos", pares + [(m2.GRIS, "sin datos")]).add_to(mapa)
    pagina.add_child(mapa)

    pagina.add_child(
        seccion(
            "4. Mi región: Amazonas",
            "Activa o desactiva las capas en el recuadro de la derecha. El cambio por "
            "distrito empieza apagado; con él encendido, pasa el cursor para ver las cifras.",
        )
    )
    mapa = mapa_region(contorno, distritos)
    Leyenda(
        "Personas por celda (2020)",
        zip(GRILLA_COLORES, GRILLA_ETIQUETAS),
        capa=CAPA_GRILLA,
    ).add_to(mapa)
    Leyenda(
        "Cambio 2000-2020",
        zip(CAMBIO, m3.ETIQUETAS),
        capa=CAPA_CAMBIO,
        visible=False,
    ).add_to(mapa)
    pagina.add_child(mapa)
    pagina.add_child(pie(resumen))

    pagina.save(str(SALIDA))
    print(f"Tablero: {SALIDA.name}, {SALIDA.stat().st_size / 1024:,.0f} KB")


if __name__ == "__main__":
    main()
