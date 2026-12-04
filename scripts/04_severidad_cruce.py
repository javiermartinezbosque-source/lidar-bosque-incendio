"""Paso 4: ¿qué bosque se quemó y con qué severidad?

Severidad del incendio con Sentinel-2 (dNBR):
  NBR  = (NIR - SWIR) / (NIR + SWIR)       con B8A (NIR) y B12 (SWIR), 20 m
  dNBR = NBR antes - NBR después           16-07-2026 (antes) y 14-09-2026 (después)
  Clases (Key y Benson, USGS, simplificadas):
    < 0,10 no quemado · 0,10-0,27 baja · 0,27-0,66 moderada · >= 0,66 alta

Se lleva el dNBR a la grilla de 25 m de las métricas LiDAR (paso 3) y se cruza con:
  - tipos de masa (misma regla que en QGIS: p95 y FCC)
  - matorral bajo el arbolado (continuidad vertical de combustible)
El LiDAR es de julio de 2025: describe el bosque tal como estaba antes del fuego.
"""
from pathlib import Path
import numpy as np
import pandas as pd
from osgeo import gdal

gdal.UseExceptions()
gdal.SetConfigOption("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
RAIZ = Path(__file__).resolve().parents[1]
RES = RAIZ / "resultados"
S2 = RAIZ / "datos" / "sentinel2"; S2.mkdir(parents=True, exist_ok=True)
BASE = "https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/30/T/UK/2026"
ESCENAS = {"antes": f"{BASE}/7/S2A_30TUK_20260716_1_L2A",
           "despues": f"{BASE}/9/S2A_30TUK_20260914_1_L2A"}
LIM = (349000, 4470000, 350000, 4471000)     # la hoja LiDAR
ESCALA = 1e-4                                 # en estos COG el desplazamiento -0,1 ya viene aplicado

# 1) NBR antes y después, en la grilla de 25 m de las métricas
nbr = {}
for esc, url in ESCENAS.items():
    destino = S2 / f"b8a_b12_{esc}_25m.tif"
    if not destino.exists():
        print(f"-> leyendo Sentinel-2 {esc} de AWS ...", flush=True)
        vrt = gdal.BuildVRT("", [f"/vsicurl/{url}/{b}.tif" for b in ("B8A", "B12")], separate=True)
        gdal.Warp(str(destino), vrt, dstSRS="EPSG:25830", outputBounds=LIM, xRes=25, yRes=25,
                  resampleAlg="average", creationOptions=["COMPRESS=DEFLATE"])
    nir, swir = gdal.Open(str(destino)).ReadAsArray().astype("float32") * ESCALA
    nbr[esc] = (nir - swir) / np.maximum(nir + swir, 1e-6)
dnbr = nbr["antes"] - nbr["despues"]
sev = np.digitize(dnbr, [0.10, 0.27, 0.66])   # 0 no quemado, 1 baja, 2 moderada, 3 alta

# 2) Métricas LiDAR (paso 3)
leer = lambda n: gdal.Open(str(RES / f"{n}_25m.tif")).ReadAsArray().astype("float32")
p95, fcc, mat = leer("p95_m"), leer("fcc_pct"), leer("matorral_pct")
tipo = np.where(p95 < 5, 1, 2) + ((p95 >= 15) & (fcc >= 70))
NOMBRE_TIPO = {1: "Matorral / raso", 2: "Masa joven o abierta", 3: "Masa adulta cerrada"}
NOMBRE_SEV = {0: "No quemado", 1: "Baja", 2: "Moderada", 3: "Alta"}

# 3) Guardar rásters de severidad
ref = gdal.Open(str(RES / "p95_m_25m.tif"))
for nombre, arr, tipo_gdal in (("dnbr_25m", dnbr, gdal.GDT_Float32), ("severidad_25m", sev, gdal.GDT_Byte)):
    ds = gdal.GetDriverByName("GTiff").Create(str(RES / f"{nombre}.tif"), 40, 40, 1, tipo_gdal, ["COMPRESS=DEFLATE"])
    ds.SetGeoTransform(ref.GetGeoTransform()); ds.SetProjection(ref.GetProjection())
    ds.GetRasterBand(1).WriteArray(arr); ds = None

# 4) Cruces
t = pd.DataFrame({"tipo": tipo.ravel(), "sev": sev.ravel(), "dnbr": dnbr.ravel(),
                  "p95": p95.ravel(), "fcc": fcc.ravel(), "mat": mat.ravel()})
t["tipo_n"] = t.tipo.map(NOMBRE_TIPO)

print(f"\nHoja completa: dNBR medio {t.dnbr.mean():.2f} | quemado (dNBR >= 0,10): {(t.sev > 0).mean()*100:.0f} %")
print("\nSeveridad por tipo de masa (% de las celdas de cada tipo):")
tabla = pd.crosstab(t.tipo_n, t.sev.map(NOMBRE_SEV), normalize="index").mul(100).round(0)
tabla = tabla[[c for c in NOMBRE_SEV.values() if c in tabla.columns]]
tabla["celdas"] = t.tipo_n.value_counts()
tabla["dNBR medio"] = t.groupby("tipo_n").dnbr.mean().round(2)
print(tabla.to_string())

# Escalera de combustible: dentro del arbolado (p95 >= 5 m), ¿más matorral bajo = más severidad?
arb = t[t.p95 >= 5].copy()
arb["matorral"] = pd.cut(arb.mat, [-0.1, 5, 15, 100], labels=["< 5 %", "5-15 %", "> 15 %"])
print("\nDentro del arbolado (p95 >= 5 m), según el matorral bajo las copas:")
g = arb.groupby("matorral", observed=True)
print(pd.DataFrame({"celdas": g.size(), "dNBR medio": g.dnbr.mean().round(2),
                    "% severidad alta": g.sev.apply(lambda s: (s == 3).mean() * 100).round(0)}).to_string())
print("\nCorrelación de Spearman con el dNBR (todas las celdas):")
for c, n in (("p95", "altura dominante"), ("fcc", "FCC"), ("mat", "matorral")):
    print(f"  {n:17s} {t[c].corr(t.dnbr, method='spearman'):+.2f}")
tabla.to_csv(RES / "severidad_por_tipo.csv", encoding="utf-8-sig")

# 5) Control estacional: mismas fechas en 2025, año SIN incendio.
# Entre julio y septiembre el pasto y el matorral se secan aunque no ardan, y eso
# también sube el dNBR. Este "dNBR de un verano normal" es el piso a descontar.
B25 = "https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/30/T/UK/2025"
# Fechas lo más parecidas posible que cubren la hoja y sin nubes (otras pasadas del
# satélite dejan esta esquina del tile vacía): 21-07-2025 y 17-09-2025.
CONTROL = {"antes": f"{B25}/7/S2A_30TUK_20250721_1_L2A", "despues": f"{B25}/9/S2C_30TUK_20250917_0_L2A"}
nbr25 = {}
for esc, url in CONTROL.items():
    destino = S2 / f"b8a_b12_{esc}_2025_25m.tif"
    if not destino.exists():
        print(f"-> leyendo Sentinel-2 {esc} 2025 (control) ...", flush=True)
        vrt = gdal.BuildVRT("", [f"/vsicurl/{url}/{b}.tif" for b in ("B8A", "B12")], separate=True)
        gdal.Warp(str(destino), vrt, dstSRS="EPSG:25830", outputBounds=LIM, xRes=25, yRes=25,
                  resampleAlg="average", creationOptions=["COMPRESS=DEFLATE"])
    nir, swir = gdal.Open(str(destino)).ReadAsArray().astype("float32") * ESCALA
    assert (nir > 0).all(), f"La escena {esc} 2025 no cubre la hoja"
    nbr25[esc] = (nir - swir) / np.maximum(nir + swir, 1e-6)
t["dnbr_2025"] = (nbr25["antes"] - nbr25["despues"]).ravel()
t["dnbr_corr"] = t.dnbr - t.dnbr_2025
print("\nControl estacional (mismas fechas, 2025 sin incendio), dNBR medio por tipo:")
print(t.groupby("tipo_n")[["dnbr_2025", "dnbr", "dnbr_corr"]].mean().round(2)
      .rename(columns={"dnbr_2025": "verano 2025", "dnbr": "2026 (incendio)", "dnbr_corr": "corregido"}).to_string())
g = t[t.p95 >= 5].assign(matorral=lambda x: pd.cut(x.mat, [-0.1, 5, 15, 100], labels=["< 5 %", "5-15 %", "> 15 %"]))
print("\nArbolado según matorral, dNBR corregido:", g.groupby("matorral", observed=True).dnbr_corr.mean().round(2).to_dict())
print(f"Spearman matorral vs dNBR corregido: {t.mat.corr(t.dnbr_corr, method='spearman'):+.2f} | "
      f"altura: {t.p95.corr(t.dnbr_corr, method='spearman'):+.2f}")
corr = (t.dnbr_corr.values.reshape(40, 40)).astype("float32")
ds = gdal.GetDriverByName("GTiff").Create(str(RES / "dnbr_corregido_25m.tif"), 40, 40, 1, gdal.GDT_Float32, ["COMPRESS=DEFLATE"])
ds.SetGeoTransform(ref.GetGeoTransform()); ds.SetProjection(ref.GetProjection())
ds.GetRasterBand(1).WriteArray(corr); ds = None
