"""Población por distrito de Amazonas en 2000 y 2020 con rasters de WorldPop.

1. Recorta los dos rasters al departamento (datos/amazonas_ppp_AAAA.tif).
2. Suma los píxeles de cada distrito (un píxel pertenece al distrito que contiene
   su centro) y calcula cambio porcentual y densidad (mapas/indicadores.csv).
3. Dibuja el cambio porcentual por distrito (mapas/mapa3_raster.png).

Los valores de WorldPop "ppp" son personas por píxel y son estimaciones modeladas.
"""

import re
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import pandas as pd
import rasterio
from matplotlib.patches import Patch
from rasterio.mask import mask
from rasterstats import zonal_stats

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"
MAPAS = RAIZ / "mapas"
DEPARTAMENTO = "Amazonas"
ANIOS = (2000, 2020)

# Escala divergente: rojo = baja, gris = casi sin cambio, azul = sube
CORTES = [-30, -15, -5, 5, 15, 30]
COLORES = ["#8f2425", "#e0585a", "#f7bcbc", "#e6e6e6", "#b6d5f8", "#519ced", "#1757ac"]
ETIQUETAS = [
    "Baja más de 30 %",
    "Baja 15 a 30 %",
    "Baja 5 a 15 %",
    "Entre -5 y +5 %",
    "Sube 5 a 15 %",
    "Sube 15 a 30 %",
    "Sube más de 30 %",
]
TINTA = "#191919"
TINTA_SUAVE = "#666666"

# Desplazamiento (en puntos) de las etiquetas que se sacan con una línea
AJUSTES = {
    "Corosha": (80, 24),
    "Chiliquin": (104, 18),
    "VistaAlegre": (84, 10),
    "Omia": (80, -10),
    "Montevideo": (90, -28),
    "Inguilpata": (-115, 0),
}


def recortar(anio, contorno):
    origen = DATOS / f"per_ppp_{anio}_1km_Aggregated.tif"
    destino = DATOS / f"{DEPARTAMENTO.lower()}_ppp_{anio}.tif"
    with rasterio.open(origen) as src:
        datos, transform = mask(src, contorno.to_crs(src.crs).geometry, crop=True)
        perfil = src.profile
    perfil.update(
        height=datos.shape[1], width=datos.shape[2], transform=transform, compress="lzw"
    )
    with rasterio.open(destino, "w", **perfil) as dst:
        dst.write(datos)
    total = float(datos[datos != perfil["nodata"]].sum())
    print(f"Recorte {anio}: {destino.name}, {datos.shape[2]} x {datos.shape[1]} px")
    return destino, total


def calcular():
    contorno = gpd.read_file(DATOS / "gadm41_PER_1.json")
    contorno = contorno[contorno["NAME_1"] == DEPARTAMENTO]
    distritos = gpd.read_file(DATOS / "gadm41_PER_3.json")
    distritos = distritos[distritos["NAME_1"] == DEPARTAMENTO].reset_index(drop=True)
    if contorno.empty or distritos.empty:
        raise ValueError(f"no se encontró {DEPARTAMENTO} en GADM")

    distritos["area_km2"] = distritos.to_crs(6933).area / 1e6  # proyección equivalente

    for anio in ANIOS:
        ruta, total_recorte = recortar(anio, contorno)
        resumen = zonal_stats(distritos, str(ruta), stats="sum count")
        if any(r["count"] == 0 for r in resumen):
            raise ValueError("hay distritos sin ningún píxel")
        distritos["pixeles"] = [r["count"] for r in resumen]
        distritos[f"poblacion_{anio}"] = [r["sum"] for r in resumen]
        suma = distritos[f"poblacion_{anio}"].sum()
        print(
            f"  población {anio}: distritos {suma:,.0f} | recorte {total_recorte:,.0f}"
        )

    distritos["cambio_pct"] = (
        distritos["poblacion_2020"] / distritos["poblacion_2000"] - 1
    ) * 100
    for anio in ANIOS:
        distritos[f"densidad_{anio}"] = (
            distritos[f"poblacion_{anio}"] / distritos["area_km2"]
        )
    return contorno, distritos


def guardar_tabla(distritos):
    tabla = pd.DataFrame(
        {
            "codigo": distritos["GID_3"],
            "provincia": distritos["NAME_2"],
            "distrito": distritos["NAME_3"],
            "area_km2": distritos["area_km2"].round(2),
            "pixeles": distritos["pixeles"],
            "poblacion_2000": distritos["poblacion_2000"].round().astype(int),
            "poblacion_2020": distritos["poblacion_2020"].round().astype(int),
            "cambio_pct": distritos["cambio_pct"].round(2),
            "densidad_2000_hab_km2": distritos["densidad_2000"].round(2),
            "densidad_2020_hab_km2": distritos["densidad_2020"].round(2),
        }
    ).sort_values(["provincia", "distrito"])
    # utf-8-sig para que Excel muestre bien las tildes
    tabla.to_csv(MAPAS / "indicadores.csv", index=False, encoding="utf-8-sig")


def separar(nombre):
    """'VistaAlegre' -> 'Vista Alegre' (GADM escribe los nombres sin espacios)."""
    return re.sub(r"(?<=[a-záéíóúñ])(?=[A-ZÁÉÍÓÚÑ])", " ", nombre)


def dibujar(contorno, distritos):
    total_2000 = distritos["poblacion_2000"].sum()
    total_2020 = distritos["poblacion_2020"].sum()
    cambio_total = (total_2020 / total_2000 - 1) * 100

    mapa = distritos.to_crs(32718)
    clase = pd.cut(
        mapa["cambio_pct"], [-float("inf"), *CORTES, float("inf")], labels=False
    )

    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
    fig = plt.figure(figsize=(8, 10), facecolor="white")
    ax = fig.add_axes([0.02, 0.07, 0.96, 0.80])
    mapa.plot(
        ax=ax, color=[COLORES[c] for c in clase], edgecolor="white", linewidth=0.6
    )
    mapa.dissolve(by="NAME_2").boundary.plot(ax=ax, color="#404040", linewidth=1.1)
    ax.set_axis_off()

    # Solo se rotulan los tres mayores aumentos y las tres mayores caídas
    orden = mapa.sort_values("cambio_pct")
    for fila in pd.concat([orden.head(3), orden.tail(3)]).itertuples():
        punto = fila.geometry.representative_point()
        ax.annotate(
            f"{separar(fila.NAME_3)}\n{fila.cambio_pct:+,.0f} %".replace(",", " "),
            xy=(punto.x, punto.y),
            xytext=AJUSTES.get(fila.NAME_3, (0, 0)),
            textcoords="offset points",
            arrowprops=(
                dict(arrowstyle="-", color=TINTA, linewidth=0.7)
                if fila.NAME_3 in AJUSTES
                else None
            ),
            ha="center",
            va="center",
            fontsize=8,
            color=TINTA,
            linespacing=1.05,
            path_effects=[pe.withStroke(linewidth=2.5, foreground="white")],
        )

    manijas = [
        Patch(facecolor=color, label=f"{texto} ({int((clase == i).sum())})")
        for i, (color, texto) in enumerate(zip(COLORES, ETIQUETAS))
    ]
    manijas.append(Patch(facecolor="none", edgecolor="#404040", label="Límite de provincia"))
    fig.legend(
        handles=manijas[:-1][::-1] + manijas[-1:],
        title="Cambio 2000-2020 (n.º de distritos)",
        loc="upper left",
        bbox_to_anchor=(0.04, 0.88),
        frameon=False,
        fontsize=9,
        title_fontsize=9,
        alignment="left",
    )

    fig.text(
        0.05, 0.95, f"{DEPARTAMENTO}: cambio de población por distrito",
        fontsize=17, fontweight="bold", color=TINTA,
    )
    fig.text(
        0.05, 0.92,
        f"2000 a 2020. Departamento: {total_2000:,.0f} a {total_2020:,.0f} habitantes "
        f"({cambio_total:+.1f} %)".replace(",", " "),
        fontsize=11, color=TINTA_SUAVE,
    )
    fig.text(
        0.05, 0.025,
        "Fuente: WorldPop (worldpop.org), población 1 km, 2000 y 2020 (estimaciones "
        "modeladas).\nLímites: GADM 4.1.",
        fontsize=8, color=TINTA_SUAVE,
    )
    fig.savefig(MAPAS / "mapa3_raster.png", dpi=200)
    plt.close(fig)


def main():
    MAPAS.mkdir(exist_ok=True)
    contorno, distritos = calcular()
    guardar_tabla(distritos)
    dibujar(contorno, distritos)

    total_2000 = distritos["poblacion_2000"].sum()
    total_2020 = distritos["poblacion_2020"].sum()
    area = distritos["area_km2"].sum()
    print(f"Distritos: {len(distritos)} | área: {area:,.0f} km2")
    print(f"Cambio departamental: {(total_2020 / total_2000 - 1) * 100:+.1f} %")
    print(f"Densidad: {total_2000 / area:.2f} -> {total_2020 / area:.2f} hab/km2")
    print(
        f"Suben: {(distritos['cambio_pct'] > 0).sum()} | "
        f"bajan: {(distritos['cambio_pct'] < 0).sum()} | "
        f"mediana: {distritos['cambio_pct'].median():+.1f} %"
    )


if __name__ == "__main__":
    main()
