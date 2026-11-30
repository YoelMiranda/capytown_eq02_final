# Evidencia de la tanda oficial

Al terminar la tanda, en el Pi5: `./herramientas/copiar_evidencia.sh`. Copia la última carpeta de `~/granprix_evidencia/` a `evidencia/tanda_oficial/` y la valida.

```
tanda_oficial/
├─ videos/lap01.mp4 … lap04.mp4
├─ bags/tanda/              (ros2 bag; .gitignore lo excluye por tamaño: súbanlo comprimido como release o donde indique el profesor)
├─ sensores.csv
├─ vueltas.csv
├─ pits.csv
├─ intervenciones.csv
└─ mensajes.csv
```

Si los videos pesan mucho para GitHub (> 100 MB por archivo), súbanlos como release del tag `v1.0-final`.
