# Mapas: compromisos de diálogo y población en el Perú

Mapas de los compromisos abiertos en espacios de diálogo (corte junio 2026) y del cambio de población en el departamento de Amazonas entre 2000 y 2020.

**Tablero en línea:** <https://gabrionomics.github.io/mapas-sanchezgabriela/>

## El tablero

[`index.html`](index.html) es una sola página, hecha con folium, con cuatro cifras clave, las fuentes al pie y cuatro mapas interactivos sobre OpenStreetMap:

1. Un punto por compromiso, con el caso, la región y el tipo.
2. Mapa de calor de esos mismos puntos.
3. Coropleta por departamento, con el dato al pasar el cursor.
4. Amazonas, con dos capas que se prenden y apagan: la grilla de población 2020 y el cambio por distrito.

| Cifra clave | Valor |
|---|---|
| Compromisos abiertos | 506, en 27 casos |
| Departamentos con compromisos | 16 de 25 (24 departamentos y el Callao) |
| Departamento con más compromisos | Apurímac: 141 (28 %) |
| Población estimada de Amazonas en 2020 | 437 850 (+23,8 % desde 2000) |

## Los tres mapas

### Mapa 1: puntos

[Ver mapa interactivo](https://gabrionomics.github.io/mapas-sanchezgabriela/mapas/mapa1_puntos.html) (`mapas/mapa1_puntos.html`). Un punto por cada una de las 506 filas del CSV. Hay solo 61 coordenadas distintas, así que los puntos repetidos se separan en espiral y su posición es aproximada. En rojo, los de ubicación dudosa.

### Mapa 2: coropleta por departamento

![Compromisos por departamento](mapas/mapa2_coropleta.png)

El departamento es el que declara la columna `REGIÓN`, no el que resulta de las coordenadas.

### Mapa 3: cambio de población por distrito en Amazonas

![Cambio de población en Amazonas](mapas/mapa3_raster.png)

Las cifras por distrito (población 2000 y 2020, cambio porcentual y densidad) están en [`mapas/indicadores.csv`](mapas/indicadores.csv). Cada celda del raster se asigna al distrito que contiene su centro.

## Fuentes

Todos los archivos se descargaron el **2 de diciembre de 2026** con `scripts/descargar_datos.py`.

| Dato | Dirección |
|---|---|
| Compromisos Abiertos en Espacios de Diálogo, Jun2026 (Plataforma Nacional de Datos Abiertos) | <https://www.datosabiertos.gob.pe/sites/default/files/Compromisos%20Abiertos%20en%20Espacios%20de%20Dialogo_Jun2026.csv> |
| Límites GADM 4.1, nivel 1 (departamentos) | <https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_1.json.zip> |
| Límites GADM 4.1, nivel 3 (distritos) | <https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_3.json.zip> |
| WorldPop, población 2000, 1 km | <https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2000/PER/per_ppp_2000_1km_Aggregated.tif> |
| WorldPop, población 2020, 1 km | <https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2020/PER/per_ppp_2020_1km_Aggregated.tif> |

Mapa base: © [colaboradores de OpenStreetMap](https://www.openstreetmap.org/copyright). Los límites pertenecen a [GADM](https://gadm.org/license.html), que permite el uso académico y no comercial. Los datos de población son de [WorldPop](https://www.worldpop.org).

La carpeta `datos/` no se versiona.

## Errores encontrados al verificar

### En las coordenadas del CSV

| Problema | Filas | Qué se hizo |
|---|---|---|
| 29 latitudes con un `?` delante (`?-14.8818`), que no se leen como número. Puno, Melgar. IDs 374, 376, 377, 381, 384, 385, 388, 402 y 411 a 431 | 29 | Se quitó el `?` |
| 13 latitudes positivas (`3.48972`): los puntos caían en Colombia. Loreto, Tigre. IDs 13, 20, 24 a 33 y 47 | 13 | Se puso el signo menos |
| Declaran Ucayali (Atalaya) y caen en Junín, a unos 8,5 km del límite | 20 | Sin corregir |
| Declaran Puno (Asillo) y caen en Áncash. IDs 387, 390 y 399 | 3 | Sin corregir |
| Declara Cusco (Coporaque) y cae en Arequipa. ID 149 | 1 | Sin corregir |

Las correcciones se hacen en los scripts; el CSV original no se modifica. Solo se comprobó la región, no la provincia ni el distrito.

### En la lectura y la unión de tablas

- El CSV se lee con codificación `cp1252` y separador `;`. Con `latin-1` las tildes se ven bien, pero se dañan comillas y guiones especiales.
- `LA LIBERTAD`, `ÁNCASH` y `SAN MARTIN` no coinciden con los nombres de GADM (`LaLibertad`, `Ancash`, `SanMartín`). Sin normalizarlos, 42 compromisos quedaban fuera del mapa.
- En GADM, `Lima` es Lima Provincias y `LimaProvince` es Lima Metropolitana. Se unen en un solo departamento.
- GADM escribe muchos nombres de distrito sin espacios (`VistaAlegre`) y algunos sin tilde.

### En la población

- Los límites distritales de GADM se solapan un poco: en Amazonas, 18 celdas se cuentan dos veces y 20 no caen en ningún distrito. Los distritos suman 36 personas más que el recorte en 2000 y 1 más en 2020.
- El total de 2020 (437 850) es 2,6 % mayor que la [proyección del INEI](https://www.inei.gob.pe/media/MenuRecursivo/publicaciones_digitales/Est/Lib1758/cap03/cap03.pdf) (426 806; cifra tomada de resúmenes de búsqueda, falta confirmarla en la tabla original).
- El cambio 2000-2020 según WorldPop (+23,8 %) contrasta con el de los censos de 2007 y 2017 (+0,9 %). Los periodos son distintos, pero conviene leer el cambio por distrito con cautela.
- Vista Alegre pasa de 619 a 9 057 habitantes (+1 364 %). Es un valor atípico que falta verificar.

### Al abrir los mapas

Si un HTML se abre con doble clic (`file://`), OpenStreetMap bloquea el fondo con el error 403 *Access blocked*. Se ve bien desde GitHub Pages o con un servidor local (`ver_tablero.bat` y `ver_mapa.bat`).

## Cómo reproducirlo

En Windows PowerShell, con Python 3.9:

```powershell
py -3.9 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\descargar_datos.py
.\.venv\Scripts\python.exe scripts\mapa1_puntos.py
.\.venv\Scripts\python.exe scripts\mapa2_coropleta.py
.\.venv\Scripts\python.exe scripts\mapa3_raster.py
.\.venv\Scripts\python.exe scripts\tablero.py
.\ver_tablero.bat
```

## Contenido del repositorio

| Ruta | Qué es |
|---|---|
| `index.html` | El tablero |
| `mapas/` | Los tres mapas y la tabla de indicadores |
| `scripts/` | Descarga de datos, un script por mapa, el tablero y el servidor local |
| `requirements.txt` | Versiones de las librerías |
| `ver_tablero.bat`, `ver_mapa.bat` | Abren el tablero o el mapa 1 en el navegador |
