"""
herramienta_ground_truth.py
----------------------------
Utilidad de apoyo (no es parte de tu lógica de análisis, solo te ayuda
a generar los datos de referencia para validar tu algoritmo).

Qué hace: abre una imagen, tú haces clic en el centro de cada partícula
que veas, y al cerrar la ventana guarda esas coordenadas en un .csv.

Uso: python herramienta_ground_truth.py
"""

import cv2
import matplotlib.pyplot as plt
import csv

RUTA_IMAGEN = "SEM-Dataset-500/dataset/NOMBRE_DE_UNA_IMAGEN.jpg"
RUTA_SALIDA_CSV = "ground_truth_NOMBRE_DE_UNA_IMAGEN.csv"

imagen = cv2.imread(RUTA_IMAGEN)
imagen_rgb = cv2.cvtColor(imagen, cv2.COLOR_BGR2RGB)

puntos_marcados = []

fig, ax = plt.subplots(figsize=(9, 9))
ax.imshow(imagen_rgb)
ax.set_title("Haz clic en el CENTRO de cada partícula.\nCierra la ventana cuando termines.")

def al_hacer_clic(event):
    if event.xdata is not None and event.ydata is not None:
        x, y = event.xdata, event.ydata
        puntos_marcados.append((x, y))
        ax.plot(x, y, "r+", markersize=10)
        fig.canvas.draw()

fig.canvas.mpl_connect("button_press_event", al_hacer_clic)
plt.show()

with open(RUTA_SALIDA_CSV, "w", newline="") as archivo:
    escritor = csv.writer(archivo)
    escritor.writerow(["x", "y"])
    escritor.writerows(puntos_marcados)

print(f"Guardadas {len(puntos_marcados)} partículas marcadas en: {RUTA_SALIDA_CSV}")
