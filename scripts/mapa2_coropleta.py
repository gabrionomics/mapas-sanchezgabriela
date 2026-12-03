"""Mapa del Perú coloreado por número de compromisos (mapas/mapa2_coropleta.png).

El departamento es el que declara la columna REGIÓN del CSV, no el que resulta de
las coordenadas. En GADM, "Lima" es Lima Provincias y "LimaProvince" es Lima
Metropolitana (la provincia de Lima); se unen en un solo departamento.
"""

import unicodedata
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import Patch

RAIZ = Path(__file__).resolve().parent.parent
CSV = RAIZ / "datos" / "Compromisos Abiertos en Espacios de Dialogo_Jun2026.csv"
LIMITES = RAIZ / "datos" / "gadm41_PER_1.json"
SALIDA = RAIZ / "mapas" / "mapa2_coropleta.png"

# Intervalos fijos (mínimo, máximo) y un solo tono, de claro a oscuro
CLASES = [(1, 5), (6, 15), (16, 40), (41, 60), (61, None)]
COLORES = ["#b6d5f8", "#6aabf1", "#257de0", "#1757ac", "#0e3d7e"]
GRIS = "#dcdcdc"
TINTA = "#191919"
TINTA_SUAVE = "#666666"

# Etiquetas que no caben: se sacan al mar con una linea (desplazamiento en puntos)
AJUSTES = {"LAMBAYEQUE": (-48, -12)}


def clave(nombre):
    """'SAN MARTIN' y 'SanMartín' -> 'SANMARTIN'."""
    sin_tildes = unicodedata.normalize("NFKD", str(nombre).upper())
    return "".join(c for c in sin_tildes if c.isalnum())


def nombre_visible(region):
    """'LA LIBERTAD' -> 'La Libertad'; recupera la tilde de San Martín."""
    return "San Martín" if clave(region) == "SANMARTIN" else region.title()


def color_de(n):
    if pd.isna(n):
        return GRIS
    for (minimo, maximo), color in zip(CLASES, COLORES):
        if n >= minimo and (maximo is None or n <= maximo):
            return color
    raise ValueError(f"valor fuera de las clases: {n}")


def contar():
    """Devuelve (límites por departamento con su conteo, total de filas del CSV)."""
    df = pd.read_csv(CSV, sep=";", encoding="cp1252", dtype=str)
    df["clave"] = df["REGIÓN"].map(clave)
    conteo = (
        df.groupby("clave")
        .agg(region=("REGIÓN", "first"), compromisos=("ID", "size"))
        .reset_index()
    )

    limites = gpd.read_file(LIMITES)
    limites["clave"] = limites["NAME_1"].map(clave).replace({"LIMAPROVINCE": "LIMA"})
    limites = limites[["clave", "geometry"]].dissolve(by="clave", as_index=False)

    sin_limite = set(conteo["clave"]) - set(limites["clave"])
    if sin_limite:
        raise ValueError(f"regiones del CSV sin límite en GADM: {sorted(sin_limite)}")

    unido = limites.merge(conteo, on="clave", how="left", validate="one_to_one")
    if int(unido["compromisos"].sum()) != len(df):
        raise ValueError("la suma por departamento no coincide con las filas del CSV")
    return unido, len(df)


def main():
    mapa, total = contar()
    mapa = mapa.to_crs(32718)

    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
    fig = plt.figure(figsize=(8, 10), facecolor="white")
    ax = fig.add_axes([0.02, 0.07, 0.96, 0.82])
    mapa.plot(
        ax=ax,
        color=[color_de(n) for n in mapa["compromisos"]],
        edgecolor="white",
        linewidth=0.8,
    )
    ax.set_axis_off()

    con_datos = mapa.dropna(subset=["compromisos"])
    for fila in con_datos.itertuples():
        punto = fila.geometry.representative_point()
        ax.annotate(
            f"{nombre_visible(fila.region)}\n{int(fila.compromisos)}",
            xy=(punto.x, punto.y),
            xytext=AJUSTES.get(fila.clave, (0, 0)),
            textcoords="offset points",
            arrowprops=(
                dict(arrowstyle="-", color=TINTA_SUAVE, linewidth=0.7)
                if fila.clave in AJUSTES
                else None
            ),
            ha="center",
            va="center",
            fontsize=8,
            color=TINTA,
            linespacing=1.05,
            path_effects=[pe.withStroke(linewidth=2.5, foreground="white")],
        )

    manijas = []
    for (minimo, maximo), color in zip(CLASES, COLORES):
        texto = f"{minimo} a {maximo}" if maximo else f"{minimo} o más"
        manijas.append(Patch(facecolor=color, label=texto))
    manijas.append(Patch(facecolor=GRIS, label="Sin datos"))
    ax.legend(
        handles=manijas,
        title="Compromisos",
        loc="lower left",
        frameon=False,
        fontsize=10,
        title_fontsize=10,
        alignment="left",
    )

    fig.text(
        0.05, 0.955, "Compromisos abiertos en espacios de diálogo",
        fontsize=17, fontweight="bold", color=TINTA,
    )
    fig.text(
        0.05, 0.928,
        f"Número de compromisos por departamento, Perú, junio 2026 (total: {total})",
        fontsize=11, color=TINTA_SUAVE,
    )
    fig.text(
        0.05, 0.025,
        "Fuente: Plataforma Nacional de Datos Abiertos (datosabiertos.gob.pe), "
        "Compromisos Abiertos\nen Espacios de Diálogo, Jun2026. Límites: GADM 4.1. "
        "Departamento según la columna REGIÓN.",
        fontsize=8, color=TINTA_SUAVE,
    )

    SALIDA.parent.mkdir(exist_ok=True)
    fig.savefig(SALIDA, dpi=200)
    plt.close(fig)

    print(
        con_datos.sort_values("compromisos", ascending=False)[["region", "compromisos"]]
        .astype({"compromisos": int})
        .to_string(index=False)
    )
    print(f"Total: {total}")
    sin = sorted(mapa.loc[mapa["compromisos"].isna(), "clave"])
    print(f"Con datos: {len(con_datos)} | Sin datos: {len(sin)}: {', '.join(sin)}")


if __name__ == "__main__":
    main()
