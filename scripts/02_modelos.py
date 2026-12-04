"""Paso 2: MDT, MDS y modelo de altura de la vegetación (CHM) a 1 m.

Entrada: datos/burgohondo_349-4471.copc.laz (PNOA-LiDAR 2025, EPSG:25830)
Salidas en resultados/:
  mdt_1m.tif   terreno: solo puntos de suelo (clase 2), triangulados (TIN)
  mds_1m.tif   superficie: el punto MÁS ALTO de cada celda (sin solape ni ruido)
  chm_1m.tif   altura de la vegetación sobre el suelo, calculada punto a punto
               (altura sobre el TIN del suelo) y tomando el máximo por celda

Por qué el CHM no es simplemente MDS - MDT: restar dos rásters mezcla errores de
los dos; normalizar cada punto contra el suelo antes de rasterizar es más preciso.
Igual conviene hacer la resta en QGIS para comparar (se parecen mucho).

Clases ASPRS del PNOA: 2 suelo, 3/4/5 vegetación baja/media/alta, 6 edificios,
7 ruido, 12 solape (puntos repetidos entre pasadas del avión).
"""
import json, subprocess, tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
NUBE = (RAIZ / "datos" / "burgohondo_349-4471.copc.laz").as_posix()
SAL = RAIZ / "resultados"; SAL.mkdir(exist_ok=True)
PDAL = r"C:\Program Files\QGIS 3.44.15\bin\pdal.exe"
GRILLA = dict(resolution=1, origin_x=349000, origin_y=4470000, width=1000, height=1000)
SIN_SOLAPE_NI_RUIDO = {"type": "filters.expression", "expression": "Classification != 7 && Classification != 12"}


def correr(nombre, etapas):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump([NUBE] + etapas, f)
    print(f"-> {nombre} ...", flush=True)
    subprocess.run([PDAL, "pipeline", f.name], check=True)
    Path(f.name).unlink()


# 1) MDT: triangulación de los puntos de suelo
correr("mdt_1m.tif", [
    {"type": "filters.range", "limits": "Classification[2:2]"},
    {"type": "filters.delaunay"},
    {"type": "filters.faceraster", **GRILLA},
    {"type": "writers.raster", "filename": (SAL / "mdt_1m.tif").as_posix(),
     "gdalopts": "COMPRESS=DEFLATE", "data_type": "float32"},
])

# 2) MDS: máximo por celda; window_size rellena celdas vacías con vecinos
correr("mds_1m.tif", [
    SIN_SOLAPE_NI_RUIDO,
    {"type": "writers.gdal", "filename": (SAL / "mds_1m.tif").as_posix(),
     "output_type": "max", "window_size": 3, "data_type": "float32",
     "gdalopts": "COMPRESS=DEFLATE", **GRILLA},
])

# 3) CHM: altura de cada punto sobre el suelo -> máximo por celda (0 a 60 m)
correr("chm_1m.tif", [
    {"type": "filters.expression", "expression": "Classification != 7 && Classification != 12"},
    {"type": "filters.hag_delaunay"},
    {"type": "filters.assign", "value": [
        "HeightAboveGround = 0 WHERE HeightAboveGround < 0",
        "HeightAboveGround = 60 WHERE HeightAboveGround > 60"]},
    {"type": "writers.gdal", "filename": (SAL / "chm_1m.tif").as_posix(),
     "dimension": "HeightAboveGround", "output_type": "max", "window_size": 3,
     "data_type": "float32", "gdalopts": "COMPRESS=DEFLATE", **GRILLA},
])
print("Listo:", SAL)
