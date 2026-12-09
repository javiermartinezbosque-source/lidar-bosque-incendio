# El bosque antes del fuego: LiDAR y severidad del incendio de Burgohondo (Ávila)

Un **LiDAR volado un año antes del incendio** permite medir cómo era la estructura del bosque y
cruzarla con la **severidad** que dejó el fuego, calculada con Sentinel-2.

![Tipo de masa antes del incendio y severidad después](figuras/2_tipos_y_severidad.png)

## Pregunta

En el incendio de Burgohondo – Valle del Tiétar (julio de 2026), **¿qué tipo de bosque ardió con más
severidad?** Y dentro del arbolado, **¿influyó el matorral que había bajo las copas?**

## Resultados principales

- La **masa adulta y cerrada** (altura dominante ≥ 15 m y cabida cubierta ≥ 70 %) tuvo severidad
  **baja**: dNBR medio de 0,13. En el **matorral y el raso** la severidad fue **alta**, con 0,57.
- Dentro del arbolado, las celdas con **más del 15 % de matorral bajo las copas** ardieron con
  **el triple de severidad** que las que tenían menos del 5 % (0,50 frente a 0,17). Es el efecto
  de **combustible escalera** que describe la teoría de comportamiento del fuego.
- Un **modelo que controla relieve y estructura del dosel** confirma el efecto del matorral, pero a
  **la mitad de tamaño**. Parte de la diferencia se debe a que el matorral crece donde el arbolado
  es más bajo y abierto ([ver abajo](#es-el-matorral-o-el-lugar-donde-crece)).
- Ese sotobosque ya era **visible en el LiDAR de 2025**: el dato para priorizar desbroces existía
  antes del incendio.

![Severidad según el matorral bajo las copas](figuras/3_escalera.png)

| Tipo de masa (LiDAR 2025) | Celdas de 25 m | No quemado | Baja | Moderada | Alta | dNBR corregido |
|---|---|---|---|---|---|---|
| Masa adulta cerrada | 409 | 25 % | 62 % | 13 % | 0 % | 0,13 |
| Masa joven o abierta | 876 | 9 % | 27 % | 48 % | 16 % | 0,36 |
| Matorral / raso | 315 | 3 % | 4 % | 42 % | 51 % | 0,57 |

## ¿Es el matorral o el lugar donde crece?

El matorral abunda en zonas altas y en bosques bajos y abiertos, que podrían arder más por sí
mismos. Para separarlo, se ajustó una regresión de la severidad sobre las 1.285 celdas arboladas,
con la estructura del bosque (LiDAR) y el relieve: altitud, pendiente, orientación y posición en la
ladera (TPI de 250 m).

![Coeficientes del modelo](figuras/4_modelo.png)

| Modelo | Efecto del matorral* | IC 95 % | R² |
|---|---|---|---|
| Solo matorral | +0,13 | [+0,10, +0,17] | 0,34 |
| + relieve | +0,12 | [+0,08, +0,15] | 0,41 |
| + relieve y estructura del bosque | **+0,06** | [+0,02, +0,09] | 0,54 |

\* Cambio en el dNBR por cada desviación típica de matorral (variables estandarizadas).

- El **relieve explica poco** del efecto del matorral: el coeficiente pasa de 0,13 a 0,12.
- Al sumar **altura dominante y cabida cubierta**, el efecto se reduce **a la mitad** pero se
  mantiene. Con todo lo demás constante, pasar de 2 % a 25 % de matorral sube el dNBR de 0,25 a 0,35.
- **Más altura y más cobertura: menos severidad. Más altitud: más severidad.** La pendiente, la
  orientación y la posición en la ladera no muestran un efecto claro en este kilómetro cuadrado.
- **Autocorrelación espacial:** las celdas vecinas no son independientes, porque el fuego avanza
  por frentes. Los intervalos se calcularon con **bootstrap por bloques de 125 m** y se mantienen
  con bloques de 250 m. Aun así, los residuos siguen agrupados (I de Moran = 0,75): falta un
  proceso que no se midió, como el avance del frente, el viento o las tareas de extinción.

## Datos

| Dato | Fuente | Detalle |
|---|---|---|
| Nube de puntos LiDAR | PNOA-LiDAR 3.ª cobertura (IGN / CNIG) | Hoja `349-4471`, 1 km², volada del 18 al 21 de julio de 2025, 12,6 M de puntos, ≥ 5 pts/m², clasificada |
| Severidad del incendio | Sentinel-2 L2A (Copernicus, COG en AWS) | B8A y B12; antes 16-07-2026, después 14-09-2026 |
| Control estacional | Sentinel-2 L2A | Mismo periodo de 2025, un verano sin incendio: 21-07 y 17-09 |

## Método

| Paso | Script | Qué hace |
|---|---|---|
| 0 | `00_elegir_hoja.py` | Elige la hoja de 1 km² con más bosque y mitad quemada (usa el NDVI de mi proyecto anterior) |
| 1 | `01_preparar_nube.py` | Asigna el sistema de referencia que falta en el LAZ (EPSG:25830+5782) y lo convierte a COPC |
| 2 | `02_modelos.py` | **MDT** (TIN de los puntos de suelo), **MDS** (máximo por celda) y **CHM** (altura sobre el suelo, punto a punto), a 1 m |
| 3 | `03_metricas.py` | Métricas de masa por celda de 25 m: altura dominante (P95), altura media, **FCC**, **% de matorral** (0,5–2 m), coeficiente de variación de alturas y densidad |
| 4 | `04_severidad_cruce.py` | **dNBR** de Sentinel-2, corrección estacional con 2025 y cruce con los tipos de masa y el matorral |
| 5 | `05_figuras.py` | Figuras 1 a 3 |
| 6 | `06_modelo.py` | Regresión de la severidad con estructura y relieve, bootstrap espacial por bloques, I de Moran y VIF (usa el MDT de 10 m del proyecto [Agua después del fuego](https://github.com/javiermartinezbosque-source/agua-despues-del-fuego) para el TPI) |
| 7 | `07_figura_modelo.py` | Figura 4 |

Criterios clave:

- Se excluyen el **ruido (clase 7)** y el **solape entre pasadas (clase 12)**.
- La altura dominante se calcula sobre los retornos de más de 2 m.
- La FCC es el porcentaje de primeros retornos de más de 2 m.
- Clases de severidad (Key y Benson, USGS, simplificadas): < 0,10 no quemado; 0,10–0,27 baja;
  0,27–0,66 moderada; ≥ 0,66 alta.
- **Corrección estacional:** entre julio y septiembre la vegetación se seca aunque no arda. Se
  restó el dNBR del mismo periodo de 2025, que resultó pequeño (0,03–0,05).

![Altura de la vegetación a 1 m](figuras/1_chm.png)

## Limitaciones

- **Es 1 km²:** una muestra del incendio, no el incendio completo.
- **El dNBR ve sobre todo el dosel.** En el bosque cerrado, un fuego de superficie que no subió a
  las copas queda subestimado. «Severidad baja» significa sobre todo que **el arbolado sobrevivió**.
- **Es una asociación, no una prueba de causa.** El modelo controla el relieve y la estructura
  del dosel, pero no el comportamiento real del fuego (viento, dirección del frente, extinción), y
  sus residuos siguen agrupados en el espacio.
- **No hay validación de campo** de la severidad (CBI) ni de las métricas de masa (parcelas IFN).
- Es un trabajo **orientativo**, de aprendizaje, y no sustituye a la cartografía oficial.

## Cómo reproducirlo

1. Instalar **QGIS 3.44**, que ya trae PDAL y el Python con GDAL, numpy, pandas y matplotlib.
2. Descargar la hoja `PNOA_2025_CYL_349-4471_H30_NPC01.LAZ` del
   [Centro de Descargas del CNIG](https://centrodedescargas.cnig.es/CentroDescargas/detalleArchivo?sec=12962212)
   en `datos/`.
3. Ejecutar los scripts del 1 al 7 con el Python de QGIS. Sentinel-2 se lee directamente de AWS,
   sin descargas manuales.

La carpeta `resultados/` incluye todos los rásteres generados (MDT, MDS y CHM a 1 m; métricas y
severidad a 25 m), listos para abrir en QGIS.

## Herramientas

QGIS 3.44 · PDAL 2.10 (`hag_delaunay`, `faceraster`, `writers.gdal`) · GDAL · Python (numpy,
pandas, scipy, matplotlib) · Sentinel-2 COG (Earth Search / AWS)

## Proyecto relacionado

[Agua después del fuego](https://javiermartinezbosque-source.github.io/agua-despues-del-fuego/):
cómo cambia la escorrentía en la misma cuenca después del incendio.

## Autor

**Javier Ignacio Martínez**: Ingeniero Agrónomo, SIG y teledetección aplicados a la gestión
forestal y ambiental.

## Licencias y atribución

- Obra derivada de **LiDAR-PNOA-cob3 2022-2025, CC-BY 4.0 scne.es**.
- Contiene datos **Copernicus Sentinel-2** modificados (2025–2026).
- Código: MIT.
