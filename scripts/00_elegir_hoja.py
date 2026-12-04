"""Elige la hoja PNOA-LiDAR de 1x1 km más útil para la práctica.

Recorre la cuenca piloto del Alberche (Burgohondo-Navaluenga) en celdas de 1x1 km
alineadas a la cuadrícula UTM y calcula, para cada una:
  - % dentro de la cuenca piloto
  - NDVI medio antes del incendio (cuánta vegetación había)
  - % quemado (pérdida de NDVI >= 0,2 entre jul y sep 2026)
Lo ideal para aprender: mucho bosque y mitad quemado / mitad sano.
"""
import numpy as np
from osgeo import gdal, ogr

BASE = r"C:\Users\Usuario\Desktop\JAVI\riesgo-inundacion\resultados"
pre = gdal.Open(BASE + r"\fase8\ndvi_pre.tif")
post = gdal.Open(BASE + r"\fase8\ndvi_post.tif")
gt = pre.GetGeoTransform()
print("SRC:", pre.GetSpatialRef().GetAuthorityCode(None), "| píxel:", gt[1])

a_pre = pre.ReadAsArray().astype("float32")
a_post = post.ReadAsArray().astype("float32")
nd = pre.GetRasterBand(1).GetNoDataValue()
valido = np.isfinite(a_pre) & np.isfinite(a_post)
if nd is not None:
    valido &= a_pre != nd

# Máscara de la cuenca piloto rasterizada sobre la grilla del NDVI
ds = ogr.Open(BASE + r"\fase3\piloto.gpkg")
capa = ds.GetLayer(0)
mem = gdal.GetDriverByName("MEM").Create("", pre.RasterXSize, pre.RasterYSize, 1, gdal.GDT_Byte)
mem.SetGeoTransform(gt); mem.SetProjection(pre.GetProjection())
gdal.RasterizeLayer(mem, [1], capa, burn_values=[1])
cuenca = mem.ReadAsArray() == 1
xmin, xmax, ymin, ymax = capa.GetExtent()
print(f"Cuenca: X {xmin:.0f}-{xmax:.0f}  Y {ymin:.0f}-{ymax:.0f}")

quemado = (a_pre - a_post) >= 0.2
filas = []
for x0 in range(int(xmin // 1000) * 1000, int(xmax) + 1, 1000):
    for y0 in range(int(ymin // 1000) * 1000, int(ymax) + 1, 1000):
        c0 = int((x0 - gt[0]) / gt[1]); c1 = int((x0 + 1000 - gt[0]) / gt[1])
        f0 = int((y0 + 1000 - gt[3]) / gt[5]); f1 = int((y0 - gt[3]) / gt[5])
        c0, f0 = max(c0, 0), max(f0, 0)
        c1, f1 = min(c1, pre.RasterXSize), min(f1, pre.RasterYSize)
        if c1 <= c0 or f1 <= f0:
            continue
        v = valido[f0:f1, c0:c1]
        if v.sum() == 0:
            continue
        en_cuenca = cuenca[f0:f1, c0:c1][v].mean() * 100
        ndvi = a_pre[f0:f1, c0:c1][v].mean()
        q = quemado[f0:f1, c0:c1][v].mean() * 100
        filas.append((x0, y0, en_cuenca, ndvi, q))

filas.sort(key=lambda r: -(r[2] / 100 * r[3] * (1 - abs(r[4] - 50) / 50)))
print("\n esquina SO (x, y)   %cuenca  NDVIpre  %quemado")
for x0, y0, c, n, q in filas[:12]:
    print(f" {x0:>7} {y0:>8}   {c:6.0f}   {n:6.2f}   {q:6.0f}")

