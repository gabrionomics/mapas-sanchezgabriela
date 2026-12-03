"""Descarga los datos del proyecto en datos/ y descomprime los .zip.

Usa solo la biblioteca estándar. urllib verifica los certificados con el almacén
de Windows, así que funciona aunque un antivirus inspeccione las conexiones HTTPS.
"""

import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

DATOS = Path(__file__).resolve().parent.parent / "datos"

URLS = [
    "https://www.datosabiertos.gob.pe/sites/default/files/Compromisos%20Abiertos%20en%20Espacios%20de%20Dialogo_Jun2026.csv",
    "https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_1.json.zip",
    "https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_3.json.zip",
    "https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2000/PER/per_ppp_2000_1km_Aggregated.tif",
    "https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2020/PER/per_ppp_2020_1km_Aggregated.tif",
]


def descargar(url, destino):
    """Baja url a destino. Escribe en un .part para no dejar archivos a medias."""
    parcial = destino.with_name(destino.name + ".part")
    peticion = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(peticion, timeout=120) as respuesta:
            tipo = respuesta.headers.get("Content-Type", "")
            if "text/html" in tipo:
                raise OSError("el servidor devolvió una página web, no el archivo")
            esperado = respuesta.headers.get("Content-Length")
            with open(parcial, "wb") as salida:
                shutil.copyfileobj(respuesta, salida)
        recibido = parcial.stat().st_size
        if esperado and recibido != int(esperado):
            raise OSError(f"descarga incompleta: {recibido} de {esperado} bytes")
        parcial.replace(destino)
    finally:
        if parcial.exists():
            parcial.unlink()


def tamano(ruta):
    n = ruta.stat().st_size
    if n >= 1024 ** 2:
        return f"{n / 1024 ** 2:.2f} MB ({n:,} bytes)"
    return f"{n / 1024:.1f} KB ({n:,} bytes)"


def main():
    DATOS.mkdir(exist_ok=True)
    fallos = []

    for url in URLS:
        nombre = unquote(Path(urlsplit(url).path).name)
        destino = DATOS / nombre
        try:
            if destino.exists():
                print(f"Ya existe: {nombre} - {tamano(destino)}")
            else:
                descargar(url, destino)
                print(f"Descargado: {nombre} - {tamano(destino)}")
            if destino.suffix == ".zip":
                with zipfile.ZipFile(destino) as z:
                    z.extractall(DATOS)
                    for miembro in z.namelist():
                        print(f"  descomprimido: {miembro} - {tamano(DATOS / miembro)}")
        except (OSError, zipfile.BadZipFile) as error:
            fallos.append((nombre, error))
            print(f"FALLÓ: {nombre} - {type(error).__name__}: {error}")

    print(f"\n{len(URLS) - len(fallos)} de {len(URLS)} archivos correctos")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
