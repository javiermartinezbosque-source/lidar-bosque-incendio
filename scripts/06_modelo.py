"""Paso B: ¿el efecto del matorral se mantiene si se descuenta el relieve?

Duda del paso 4: el matorral abunda en las zonas altas y secas, que también arden más.
Aquí se ajusta un modelo de regresión del dNBR corregido (severidad) con la estructura
del bosque (LiDAR) Y el relieve, y se mira cuánto cambia el efecto del matorral.

Variables por celda de 25 m:
  estructura (LiDAR 2025): matorral_pct, p95_m (altura dominante), fcc_pct
  relieve: altitud, pendiente, orientación (norte-sur y este-oeste, como cos/sen),
           TPI = posición topográfica (altitud de la celda menos la media en 250 m
           alrededor: + loma / cumbre, - vaguada), del MDT 10 m regional para tener contexto
Modelos (regresión lineal, variables estandarizadas: coeficiente = cambio de dNBR por
cada desviación típica de la variable, comparables entre sí):
  M1 solo matorral · M2 solo relieve · M3 estructura + relieve
Incertidumbre: las celdas vecinas se parecen (autocorrelación espacial), así que los
intervalos se calculan con bootstrap POR BLOQUES de 125 x 125 m, no celda a celda.
Se informa además el I de Moran de los residuos.
"""
from pathlib import Path
import numpy as np
import pandas as pd
from osgeo import gdal
from scipy import ndimage

gdal.UseExceptions()
RAIZ = Path(__file__).resolve().parents[1]
RES = RAIZ / "resultados"
MDT10 = Path(r"C:\Users\Usuario\Desktop\JAVI\riesgo-inundacion\resultados\fase2\mdt_10m.tif")
LIM = (349000, 4470000, 350000, 4471000)
N, CEL = 40, 25
rng = np.random.default_rng(42)
leer = lambda n: gdal.Open(str(RES / n)).ReadAsArray().astype("float64")

# ---------- 1. Relieve a 25 m ----------
mdt5 = gdal.Warp("", str(RES / "mdt_1m.tif"), format="MEM", xRes=5, yRes=5, resampleAlg="average")
pend5 = gdal.DEMProcessing("", mdt5, "slope", format="MEM").ReadAsArray()
asp5 = gdal.DEMProcessing("", mdt5, "aspect", format="MEM", zeroForFlat=True).ReadAsArray()
a25 = lambda x: x.reshape(N, 5, N, 5).mean(axis=(1, 3))           # 5 m -> 25 m
rad = np.deg2rad(asp5)
pend = a25(pend5); norte = a25(np.cos(rad)); este = a25(np.sin(rad))
alt = gdal.Warp("", str(RES / "mdt_1m.tif"), format="MEM", xRes=25, yRes=25,
                resampleAlg="average").ReadAsArray().astype("float64")
# TPI con contexto regional: MDT 10 m, ventana de 51 x 51 celdas (~250 m de radio)
m10 = gdal.Warp("", str(MDT10), format="MEM", outputBounds=(LIM[0] - 600, LIM[1] - 600,
                LIM[2] + 600, LIM[3] + 600), xRes=10, yRes=10).ReadAsArray().astype("float64")
tpi10 = (m10 - ndimage.uniform_filter(m10, size=51, mode="nearest"))[60:-60, 60:-60]
tpi = ndimage.zoom(tpi10, 0.4, order=1)                             # 100x100 (10 m) -> 40x40 (25 m)
assert tpi.shape == (N, N)

for nombre, arr in (("pendiente_25m", pend), ("tpi_25m", tpi)):
    ref = gdal.Open(str(RES / "p95_m_25m.tif"))
    ds = gdal.GetDriverByName("GTiff").Create(str(RES / f"{nombre}.tif"), N, N, 1, gdal.GDT_Float32)
    ds.SetGeoTransform(ref.GetGeoTransform()); ds.SetProjection(ref.GetProjection())
    ds.GetRasterBand(1).WriteArray(arr.astype("float32")); ds = None

# ---------- 2. Tabla de celdas ----------
fil, col = np.indices((N, N))
t = pd.DataFrame({
    "dnbr": leer("dnbr_corregido_25m.tif").ravel(),
    "matorral": leer("matorral_pct_25m.tif").ravel(), "altura": leer("p95_m_25m.tif").ravel(),
    "fcc": leer("fcc_pct_25m.tif").ravel(),
    "altitud": alt.ravel(), "pendiente": pend.ravel(), "norte": norte.ravel(), "este": este.ravel(),
    "tpi": tpi.ravel(), "fil": fil.ravel(), "col": col.ravel()})
t["bloque"] = (t.fil // 5) * 8 + t.col // 5                     # 64 bloques de 125 m
ESTR, REL = ["matorral", "altura", "fcc"], ["altitud", "pendiente", "norte", "este", "tpi"]
NOMBRES = {"matorral": "Matorral bajo copas (%)", "altura": "Altura dominante (m)", "fcc": "Cabida cubierta (%)",
           "altitud": "Altitud (m)", "pendiente": "Pendiente (°)", "norte": "Orientación norte (+) / sur (−)",
           "este": "Orientación este (+) / oeste (−)", "tpi": "Posición: loma (+) / vaguada (−)"}

print("Correlación del matorral con el relieve (Spearman):",
      {v: round(t.matorral.corr(t[v], method="spearman"), 2) for v in REL})

def ajustar(d, X):
    Z = (d[X] - d[X].mean()) / d[X].std()
    A = np.column_stack([np.ones(len(d)), Z.values])
    b, *_ = np.linalg.lstsq(A, d.dnbr.values, rcond=None)
    pred = A @ b
    r2 = 1 - ((d.dnbr - pred) ** 2).sum() / ((d.dnbr - d.dnbr.mean()) ** 2).sum()
    return b[1:], r2, d.dnbr.values - pred

def boot(d, X, n=2000):
    bloques = d.bloque.unique(); grupos = {k: g for k, g in d.groupby("bloque")}
    out = np.empty((n, len(X)))
    for i in range(n):
        m = pd.concat([grupos[k] for k in rng.choice(bloques, len(bloques))])
        out[i] = ajustar(m, X)[0]
    return np.percentile(out, [2.5, 97.5], axis=0)

def moran(res, d):
    g = np.full((N, N), np.nan); g[d.fil, d.col] = res - res.mean()
    num = den = w = 0.0
    for dy, dx in ((0, 1), (1, 0)):
        a, b = g[:N - dy, :N - dx], g[dy:, dx:]
        ok = ~np.isnan(a) & ~np.isnan(b); num += 2 * (a[ok] * b[ok]).sum(); w += 2 * ok.sum()
    den = np.nansum(g ** 2)
    return (len(res) / w) * num / den

def vif(d, X):
    Z = ((d[X] - d[X].mean()) / d[X].std()).values
    return {x: round(1 / (1 - ajustar(d.assign(dnbr=Z[:, i]), [y for y in X if y != x])[1]), 1)
            for i, x in enumerate(X)}

for etiqueta, d in (("ARBOLADO (altura dominante >= 5 m)", t[t.altura >= 5]), ("TODAS LAS CELDAS", t)):
    print(f"\n================ {etiqueta}: {len(d)} celdas ================")
    filas = []
    for nombre_m, X in (("M1 solo matorral", ["matorral"]), ("M2 solo relieve", REL),
                        ("M2b matorral + relieve", ["matorral"] + REL),
                        ("M3 estructura + relieve", ESTR + REL)):
        b, r2, res = ajustar(d, X)
        ic = boot(d, X)
        print(f"\n{nombre_m}:  R² = {r2:.2f}   I de Moran de los residuos = {moran(res, d):.2f}")
        for x, bi, lo, hi in zip(X, b, ic[0], ic[1]):
            sig = "  *" if lo > 0 or hi < 0 else ""
            print(f"   {NOMBRES[x]:34s} {bi:+.3f}   IC95 [{lo:+.3f}, {hi:+.3f}]{sig}")
            filas.append((etiqueta, nombre_m, x, bi, lo, hi, r2))
    print("\n   VIF (colinealidad, M3):", vif(d, ESTR + REL))
    # Sensibilidad: bloques de 250 m (16 bloques) en lugar de 125 m
    d250 = d.assign(bloque=(d.fil // 10) * 4 + d.col // 10)
    ic = boot(d250, ESTR + REL)
    print(f"   Sensibilidad, bloques de 250 m: matorral IC95 [{ic[0][0]:+.3f}, {ic[1][0]:+.3f}]")
    # Efecto en unidades reales: matorral 2 % vs 25 %, resto en su media (M3, sin estandarizar)
    X = ESTR + REL
    A = np.column_stack([np.ones(len(d)), d[X].values])
    beta, *_ = np.linalg.lstsq(A, d.dnbr.values, rcond=None)
    base = d[X].mean().values
    p = lambda m: beta[0] + beta[1:] @ np.where(np.array(X) == "matorral", m, base)
    print(f"   Predicción M3 con el resto en su media: matorral 2 % -> dNBR {p(2):.2f} | 25 % -> {p(25):.2f}")
    if etiqueta.startswith("ARB"):
        pd.DataFrame(filas, columns=["grupo", "modelo", "variable", "coef_est", "ic95_inf", "ic95_sup", "r2"]) \
          .to_csv(RES / "modelo_coeficientes.csv", index=False, encoding="utf-8-sig")
