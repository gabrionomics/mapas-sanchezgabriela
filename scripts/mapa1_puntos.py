"""Mapa interactivo con un punto por compromiso (mapas/mapa1_puntos.html).

Las coordenadas son las del CSV, que no se modifica. Ajustes solo para el mapa:
- se quita el "?" inicial de algunas latitudes (p. ej. "?-14.8818");
- las latitudes positivas pasan a negativas: todo el Perú está al sur del ecuador;
- los compromisos que comparten coordenada se abren en espiral para que se vean todos.
Los puntos que no caen en la región que declara el CSV se pintan en rojo.
"""

import html
import math
import unicodedata
from pathlib import Path

import folium
import geopandas as gpd
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
CSV = RAIZ / "datos" / "Compromisos Abiertos en Espacios de Dialogo_Jun2026.csv"
REGIONES = RAIZ / "datos" / "gadm41_PER_1.json"
SALIDA = RAIZ / "mapas" / "mapa1_puntos.html"

PASO = 0.004  # grados (unos 440 m) de separación entre puntos repetidos
ANGULO = math.pi * (3 - math.sqrt(5))  # ángulo áureo


def normalizar(texto):
    sin_tildes = unicodedata.normalize("NFKD", str(texto).upper())
    return "".join(c for c in sin_tildes if c.isalnum())


def cargar():
    """Lee el CSV, corrige coordenadas y marca las dudosas.

    Devuelve (tabla, resumen). Cada fila trae LATITUD y LONGITUD corregidas, y
    lat_mapa y lon_mapa, que además separan los puntos repetidos.
    """
    df = pd.read_csv(CSV, sep=";", encoding="cp1252", dtype=str)
    resumen = {"filas": len(df)}

    # Corrección 1: "?" delante de la latitud
    resumen["con_interrogacion"] = int(df["LATITUD"].str.startswith("?", na=False).sum())
    df["LATITUD"] = df["LATITUD"].str.lstrip("?")
    for columna in ("LATITUD", "LONGITUD"):
        df[columna] = pd.to_numeric(df[columna], errors="coerce")

    # Corrección 2: latitud sin el signo menos
    df["signo_corregido"] = df["LATITUD"] > 0
    df.loc[df["signo_corregido"], "LATITUD"] *= -1
    resumen["signo_corregido"] = int(df["signo_corregido"].sum())

    resumen["sin_coordenadas"] = int(
        df[["LATITUD", "LONGITUD"]].isna().any(axis=1).sum()
    )
    df = df.dropna(subset=["LATITUD", "LONGITUD"]).reset_index(drop=True)

    # ¿Cae cada punto dentro de la región que declara?
    regiones = gpd.read_file(REGIONES)[["NAME_1", "geometry"]]
    puntos = gpd.GeoDataFrame(
        df, geometry=gpd.points_from_xy(df.LONGITUD, df.LATITUD), crs=regiones.crs
    )
    unidos = gpd.sjoin(puntos, regiones, how="left", predicate="within")
    unidos = unidos[~unidos.index.duplicated()]
    df["dudoso"] = [
        normalizar(a) != normalizar(b) for a, b in zip(df["REGIÓN"], unidos["NAME_1"])
    ]
    resumen["dudosos"] = int(df["dudoso"].sum())

    # Posición dentro del grupo de compromisos con la misma coordenada
    orden = df.groupby(["LATITUD", "LONGITUD"]).cumcount()
    radio = PASO * orden**0.5
    df["lat_mapa"] = df["LATITUD"] + radio * (orden * ANGULO).map(math.sin)
    df["lon_mapa"] = df["LONGITUD"] + radio * (orden * ANGULO).map(math.cos)
    resumen["ubicaciones"] = len(df.groupby(["LATITUD", "LONGITUD"]))
    return df, resumen


def agregar_puntos(mapa, df, color="#2b5c8a", color_dudoso="#d7191c"):
    """Añade un círculo con popup por compromiso y encuadra el mapa."""
    for fila in df.to_dict("records"):
        texto = (
            f"<b>Caso:</b> {html.escape(fila['NOMBRE DEL CASO'])}<br>"
            f"<b>Región:</b> {html.escape(fila['REGIÓN'])}<br>"
            f"<b>Tipo de compromiso:</b> {html.escape(fila['TIPO DE COMPROMISO'])}"
        )
        if fila["signo_corregido"]:
            texto += "<br><i>Latitud corregida: en el CSV figura sin el signo menos.</i>"
        if fila["dudoso"]:
            texto += (
                "<br><i>Ubicación dudosa: la coordenada del CSV no cae en esta región.</i>"
            )
        tono = color_dudoso if fila["dudoso"] else color
        folium.CircleMarker(
            location=(fila["lat_mapa"], fila["lon_mapa"]),
            radius=5,
            color=tono,
            weight=1,
            fill=True,
            fill_opacity=0.8,
            popup=folium.Popup(texto, max_width=350),
        ).add_to(mapa)
    encuadrar(mapa, df)


def encuadrar(mapa, df):
    mapa.fit_bounds(
        [
            [df["lat_mapa"].min(), df["lon_mapa"].min()],
            [df["lat_mapa"].max(), df["lon_mapa"].max()],
        ]
    )


def main():
    df, resumen = cargar()
    mapa = folium.Map(tiles="OpenStreetMap")
    agregar_puntos(mapa, df)
    SALIDA.parent.mkdir(exist_ok=True)
    mapa.save(str(SALIDA))

    print(f"Latitudes con '?' corregidas: {resumen['con_interrogacion']}")
    print(f"Latitudes con signo corregido: {resumen['signo_corregido']}")
    print(f"Filas del CSV: {resumen['filas']}")
    print(f"Puntos en el mapa: {len(df)}")
    print(f"Sin coordenadas: {resumen['sin_coordenadas']}")
    print(f"Ubicaciones distintas: {resumen['ubicaciones']}")
    print(f"Puntos dudosos (rojo): {resumen['dudosos']}")


if __name__ == "__main__":
    main()
