"""Paso 1: preparar la nube de puntos.

La hoja PNOA_2025_CYL_349-4471_H30_NPC01.LAZ (CNIG, LiDAR 3.ª cobertura) viene SIN
sistema de referencia en la cabecera. Se le asigna ETRS89 / UTM 30N + altitudes
ortométricas (EPSG:25830+5782) y se convierte a COPC, que QGIS abre más rápido.

Descarga: https://centrodedescargas.cnig.es/CentroDescargas/detalleArchivo?sec=12962212
(la web pide un reCAPTCHA, hay que bajarla a mano) y guardarla en datos/.
"""
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PDAL = r"C:\Program Files\QGIS 3.44.15\bin\pdal.exe"
ENTRADA = RAIZ / "datos" / "PNOA_2025_CYL_349-4471_H30_NPC01.LAZ"
SALIDA = RAIZ / "datos" / "burgohondo_349-4471.copc.laz"

subprocess.run([PDAL, "translate", str(ENTRADA), str(SALIDA),
                "--writers.copc.a_srs=EPSG:25830+5782"], check=True)
subprocess.run([PDAL, "info", "--summary", str(SALIDA)], check=True)
