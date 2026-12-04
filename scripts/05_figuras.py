"""Figuras para el README y LinkedIn (PNG, 200 ppp) en figuras/.

  1_chm.png               altura de la vegetación a 1 m sobre el sombreado del MDT
  2_tipos_y_severidad.png tipos de masa (LiDAR 2025) | severidad del incendio (Sentinel-2 2026)
  3_escalera.png          severidad según el matorral bajo las copas (escalera de combustible)
"""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Patch
from osgeo import gdal

gdal.UseExceptions()
RAIZ = Path(__file__).resolve().parents[1]
RES, FIG = RAIZ / "resultados", RAIZ / "figuras"
FIG.mkdir(exist_ok=True)
EXT = (0, 1000, 0, 1000)                       # metros dentro de la hoja
TINTA, TINTA2, FONDO = "#191919", "#666666", "#ffffff"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": TINTA,
                     "axes.labelcolor": TINTA2, "xtick.color": TINTA2, "ytick.color": TINTA2,
                     "axes.edgecolor": "#cccccc", "figure.facecolor": FONDO})
leer = lambda n: gdal.Open(str(RES / n)).ReadAsArray().astype("float32")
FUENTE = ("LiDAR-PNOA 2025 y Sentinel-2 (Copernicus). Obra derivada de LiDAR-PNOA-cob3 2022-2025 "
          "CC-BY 4.0 scne.es")

somb = gdal.DEMProcessing("", str(RES / "mdt_1m.tif"), "hillshade", format="MEM",
                          azimuth=315, altitude=40, zFactor=1.5).ReadAsArray()

def mapa(ax, titulo):
    ax.imshow(somb, cmap="gray", extent=EXT, vmin=60, vmax=255)
    ax.set_title(titulo, loc="left", fontsize=11, fontweight="bold", pad=8)
    ax.set_xticks([]); ax.set_yticks([])
    ax.plot([60, 260], [50, 50], color=TINTA, lw=3, solid_capstyle="butt")
    ax.text(160, 70, "200 m", ha="center", va="bottom", fontsize=8.5,
            bbox=dict(fc="white", ec="none", alpha=.75, pad=1.5))

# ---------- 1. CHM ----------
chm = leer("chm_1m.tif")
fig, ax = plt.subplots(figsize=(6.4, 6.6))
mapa(ax, "Altura de la vegetación (LiDAR, julio 2025)")
verdes = plt.get_cmap("Greens")
im = ax.imshow(np.ma.masked_less(chm, 2), cmap=verdes, vmin=0, vmax=25, extent=EXT, alpha=.9)
cb = fig.colorbar(im, ax=ax, fraction=.04, pad=.02); cb.set_label("metros sobre el suelo")
cb.outline.set_visible(False)
ax.text(0, -.025, "Hoja PNOA 349-4471 (1 km²), Burgohondo (Ávila). Obra derivada de LiDAR-PNOA-cob3 "
        "2022-2025 CC-BY 4.0 scne.es", transform=ax.transAxes, va="top", fontsize=6.5, color=TINTA2)
fig.savefig(FIG / "1_chm.png", dpi=200, bbox_inches="tight"); plt.close(fig)

# ---------- 2. Tipos de masa | severidad ----------
p95, fcc = leer("p95_m_25m.tif"), leer("fcc_pct_25m.tif")
tipo = np.where(p95 < 5, 1, 2) + ((p95 >= 15) & (fcc >= 70))
sev = leer("severidad_25m.tif")
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.5, 6.3))
mapa(a1, "Antes: tipo de masa (LiDAR 2025)")
c_tipo = ["#E6D38A", "#9CC96B", "#2F6B33"]
a1.imshow(tipo, cmap=ListedColormap(c_tipo), norm=BoundaryNorm([.5, 1.5, 2.5, 3.5], 3),
          extent=EXT, alpha=.8, interpolation="nearest")
a1.legend(handles=[Patch(fc=c, label=l) for c, l in zip(
    c_tipo, ["Matorral / raso (< 5 m)", "Masa joven o abierta", "Masa adulta cerrada (≥ 15 m, FCC ≥ 70 %)"])],
    loc="upper center", bbox_to_anchor=(.5, -.02), frameon=False, fontsize=8.5, ncol=1)
mapa(a2, "Después: severidad del incendio (dNBR 2026)")
c_sev = ["#B9C2B4", "#F2D16B", "#E8853A", "#B22222"]
a2.imshow(sev, cmap=ListedColormap(c_sev), norm=BoundaryNorm([-.5, .5, 1.5, 2.5, 3.5], 4),
          extent=EXT, alpha=.85, interpolation="nearest")
a2.legend(handles=[Patch(fc=c, label=l) for c, l in zip(
    c_sev, ["No quemado (< 0,10)", "Baja (0,10–0,27)", "Moderada (0,27–0,66)", "Alta (≥ 0,66)"])],
    loc="upper center", bbox_to_anchor=(.5, -.02), frameon=False, fontsize=8.5, ncol=2)
fig.suptitle("El bosque adulto y cerrado resistió; el matorral ardió con más severidad",
             x=.02, y=.95, ha="left", fontsize=13, fontweight="bold")
fig.text(.02, .005, "Celdas de 25 m. Burgohondo (Ávila), incendio de julio de 2026. " + FUENTE,
         fontsize=6.5, color=TINTA2)
fig.subplots_adjust(wspace=.06)
fig.savefig(FIG / "2_tipos_y_severidad.png", dpi=200, bbox_inches="tight"); plt.close(fig)

# ---------- 3. Escalera de combustible ----------
dn = leer("dnbr_corregido_25m.tif"); mat = leer("matorral_pct_25m.tif")
arb = p95 >= 5
clases = [("menos del 5 %", mat < 5), ("5 – 15 %", (mat >= 5) & (mat <= 15)), ("más del 15 %", mat > 15)]
vals = [dn[arb & m].mean() for _, m in clases]
ns = [(arb & m).sum() for _, m in clases]
fig, ax = plt.subplots(figsize=(6.6, 4.4))
y = np.arange(3)
ax.barh(y, vals, height=.55, color="#E8853A", zorder=2)
for yi, v, n in zip(y, vals, ns):
    ax.text(v + .01, yi, f"{v:.2f}".replace(".", ","), va="center", fontsize=10, color=TINTA)
ax.set_yticks(y, [c for c, _ in clases]); ax.invert_yaxis()
ax.set_ylabel("Matorral bajo las copas\n(LiDAR, un año antes)")
ax.set_xlabel("Severidad media (dNBR corregido por estacionalidad)")
ax.set_xlim(0, .62)
ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.1f}".replace(".", ",")))
ax.grid(axis="x", color="#e6e6e6", lw=.8, zorder=0)
for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
ax.tick_params(axis="y", length=0)
ax.set_title("Mismo bosque, más sotobosque: el triple de severidad", loc="left",
             fontsize=12, fontweight="bold", pad=10)
fig.text(.02, -.02, f"Solo celdas arboladas (altura dominante ≥ 5 m): {sum(ns)} celdas de 25 m. "
         "Severidad 2026 menos el cambio de un verano sin incendio (2025).", fontsize=7, color=TINTA2)
fig.savefig(FIG / "3_escalera.png", dpi=200, bbox_inches="tight"); plt.close(fig)
print("Figuras en", FIG, "| valores:", [round(float(v), 2) for v in vals], ns)
