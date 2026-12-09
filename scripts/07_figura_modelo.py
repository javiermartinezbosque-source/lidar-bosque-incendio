"""Figura del modelo (paso B): figuras/4_modelo.png, a partir de resultados/modelo_coeficientes.csv."""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

RAIZ = Path(__file__).resolve().parents[1]
c = pd.read_csv(RAIZ / "resultados" / "modelo_coeficientes.csv")
TINTA, TINTA2, PUNTO = "#191919", "#666666", "#B5541C"
NOM = {"matorral": "Matorral bajo copas", "altura": "Altura dominante", "fcc": "Cabida cubierta",
       "altitud": "Altitud", "pendiente": "Pendiente", "norte": "Orientación norte",
       "este": "Orientación este", "tpi": "Posición en loma (vs. vaguada)"}
coma = lambda v, _=None: f"{v:+.2f}".replace(".", ",").replace("+0,00", "0")
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": TINTA,
                     "axes.labelcolor": TINTA2, "xtick.color": TINTA2, "ytick.color": TINTA})

fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.5, 4.8), gridspec_kw={"width_ratios": [1, 1.25], "wspace": .55})

# Panel 1: el coeficiente del matorral al ir agregando controles
m = c[c.variable == "matorral"].reset_index(drop=True)
etiquetas = {"M1 solo matorral": "Solo matorral", "M2b matorral + relieve": "+ relieve",
             "M3 estructura + relieve": "+ relieve y\nestructura del bosque"}
m["et"] = m.modelo.map(etiquetas)
y = range(len(m))
a1.hlines(y, m.ic95_inf, m.ic95_sup, color=PUNTO, lw=2)
a1.plot(m.coef_est, y, "o", color=PUNTO, ms=8, mec="white", mew=2)
for yi, v, hi in zip(y, m.coef_est, m.ic95_sup):
    a1.text(hi + .006, yi, coma(v), ha="left", va="center", fontsize=9.5)
a1.set_yticks(list(y), m.et); a1.invert_yaxis()
a1.set_title("Efecto del matorral al agregar controles", loc="left", fontweight="bold", fontsize=11)

# Panel 2: modelo completo
f = c[c.modelo == "M3 estructura + relieve"].reset_index(drop=True)
sig = (f.ic95_inf > 0) | (f.ic95_sup < 0)
y = range(len(f))
for yi, r, s in zip(y, f.itertuples(), sig):
    col = PUNTO if s else "#B0B0B0"
    a2.hlines(yi, r.ic95_inf, r.ic95_sup, color=col, lw=2)
    a2.plot(r.coef_est, yi, "o", color=col, ms=7, mec="white", mew=1.5)
a2.set_yticks(list(y), [NOM[v] for v in f.variable]); a2.invert_yaxis()
a2.set_title("Modelo completo (R² = {:.2f})".format(f.r2.iloc[0]).replace(".", ","),
             loc="left", fontweight="bold", fontsize=11)
a2.text(1, -.16, "Gris: el intervalo incluye el 0 (sin efecto claro)", transform=a2.transAxes,
        ha="right", fontsize=8, color=TINTA2)

for a in (a1, a2):
    a.axvline(0, color="#999999", lw=1, zorder=0)
    a.grid(axis="x", color="#ececec", lw=.8, zorder=0)
    for s in ("top", "right", "left"): a.spines[s].set_visible(False)
    a.spines["bottom"].set_color("#cccccc"); a.tick_params(axis="y", length=0)
    a.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(coma))
    a.set_xlabel("Cambio en la severidad (dNBR) por cada desviación típica")
a1.set_xlim(-.01, .21); a1.set_xticks([0, .05, .10, .15, .20])
a2.set_xticks([-.10, -.05, 0, .05, .10])

fig.suptitle("Aun descontando relieve y estructura del bosque, el matorral suma severidad",
             x=.02, y=1.04, ha="left", fontsize=13, fontweight="bold")
fig.text(.02, -.1, "1.285 celdas arboladas de 25 m. Regresión lineal con variables estandarizadas; "
         "intervalos del 95 % por bootstrap espacial en bloques de 125 m.", fontsize=7.5, color=TINTA2)
fig.savefig(RAIZ / "figuras" / "4_modelo.png", dpi=200, bbox_inches="tight")
print("ok")
