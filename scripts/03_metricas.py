"""Paso 3: métricas de masa forestal por celda de 25 x 25 m (como un inventario).

Cada punto se normaliza contra el suelo (altura sobre el TIN de suelo), se
descartan el solape (clase 12), el ruido (clase 7) y alturas imposibles (> 40 m),
y por celda se calcula:

  p95_m      altura dominante aproximada (percentil 95 de los retornos > 2 m)
  hmed_m     altura media de los retornos > 2 m
  fcc_pct    fracción de cabida cubierta: % de primeros retornos > 2 m
  matorral_pct  % de primeros retornos entre 0,5 y 2 m (sotobosque / combustible)
  cv_alt     coeficiente de variación de alturas > 2 m (estructura: regular vs. irregular)
  dens_ptos  puntos por m² usados en la celda (control de calidad)

Salidas: resultados/metricas_25m.tif (multibanda) y un .tif por métrica.
"""
import json, subprocess, tempfile
from pathlib import Path
import numpy as np
import pandas as pd
from osgeo import gdal, osr

gdal.UseExceptions()
RAIZ = Path(__file__).resolve().parents[1]
NUBE = (RAIZ / "datos" / "burgohondo_349-4471.copc.laz").as_posix()
SAL = RAIZ / "resultados"; SAL.mkdir(exist_ok=True)
PDAL = r"C:\Program Files\QGIS 3.44.15\bin\pdal.exe"
X0, Y1, LADO, CEL = 349000, 4471000, 1000, 25
N = LADO // CEL

# 1) Normalizar alturas con PDAL y exportar a CSV
csv = Path(tempfile.gettempdir()) / "puntos_hag.csv"
pipe = [NUBE,
        {"type": "filters.expression", "expression": "Classification != 7 && Classification != 12"},
        {"type": "filters.hag_delaunay"},
        {"type": "writers.text", "filename": csv.as_posix(), "format": "csv",
         "order": "X,Y,HeightAboveGround,ReturnNumber", "keep_unspecified": False,
         "precision": 2}]
with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
    json.dump(pipe, f)
print("-> normalizando alturas con PDAL ...", flush=True)
subprocess.run([PDAL, "pipeline", f.name], check=True)

d = pd.read_csv(csv)
d.columns = ["x", "y", "h", "ret"]
d = d[d.h <= 40]                                     # fuera alturas imposibles (pájaros, reflejos)
d["col"] = ((d.x - X0) // CEL).clip(0, N - 1).astype(int)
d["fil"] = ((Y1 - d.y) // CEL).clip(0, N - 1).astype(int)
d["celda"] = d.fil * N + d.col
print(f"   {len(d):,} puntos válidos")

# 2) Métricas por celda
g = d.groupby("celda")
dens = g.size() / CEL**2
prim = d[d.ret == 1].groupby("celda")
fcc = prim.h.apply(lambda h: (h > 2).mean() * 100)
mat = prim.h.apply(lambda h: ((h > 0.5) & (h <= 2)).mean() * 100)
alto = d[d.h > 2].groupby("celda").h
p95, hmed, std = alto.quantile(0.95), alto.mean(), alto.std()
cv = std / hmed

capas = {"p95_m": p95, "hmed_m": hmed, "fcc_pct": fcc, "matorral_pct": mat,
         "cv_alt": cv, "dens_ptos": dens}

# 3) Guardar GeoTIFF
srs = osr.SpatialReference(); srs.ImportFromEPSG(25830)
def grilla(serie, relleno):
    a = np.full(N * N, relleno, dtype="float32")
    a[serie.index.values] = serie.values
    return a.reshape(N, N)

drv = gdal.GetDriverByName("GTiff")
multi = drv.Create(str(SAL / "metricas_25m.tif"), N, N, len(capas), gdal.GDT_Float32,
                   ["COMPRESS=DEFLATE"])
multi.SetGeoTransform((X0, CEL, 0, Y1, 0, -CEL)); multi.SetProjection(srs.ExportToWkt())
for i, (nom, s) in enumerate(capas.items(), 1):
    # sin vegetación > 2 m: altura 0, no "vacío"
    relleno = 0 if nom in ("p95_m", "hmed_m", "fcc_pct", "matorral_pct") else -9999
    a = grilla(s.fillna(0) if relleno == 0 else s, relleno)
    b = multi.GetRasterBand(i); b.WriteArray(a); b.SetDescription(nom); b.SetNoDataValue(-9999)
    uno = drv.Create(str(SAL / f"{nom}_25m.tif"), N, N, 1, gdal.GDT_Float32, ["COMPRESS=DEFLATE"])
    uno.SetGeoTransform(multi.GetGeoTransform()); uno.SetProjection(multi.GetProjection())
    uno.GetRasterBand(1).WriteArray(a); uno.GetRasterBand(1).SetNoDataValue(-9999); uno = None
multi = None
csv.unlink(); Path(f.name).unlink()

# 4) Resumen
t = pd.DataFrame(capas)
print("\nResumen por celda de 25 m (1.600 celdas):")
print(t.describe(percentiles=[.1, .5, .9]).round(1).to_string())
print(f"\nCeldas con FCC >= 70 %: {(t.fcc_pct >= 70).mean()*100:.0f} %  |  "
      f"con FCC < 20 % (raso/matorral): {(t.fcc_pct < 20).mean()*100:.0f} %")
