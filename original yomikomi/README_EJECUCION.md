# YomiKomi Tana - ejecucion

## Instalar dependencias

```powershell
python -m pip install -r requirements.txt
```

## Ejecutar la app

```powershell
python YomiKomi.py
```

## Convertir CBZ/CBR a EPUB o MOBI

1. Pulsa `Abrir Archivo CBZ/CBR`.
2. Selecciona uno o varios `.cbz`, `.zip`, `.cbr` o `.rar`.
3. Elige `EPUB (Universal)` o `MOBI (Kindle Legacy)` en `Formato`.
4. Ajusta perfil, autor, gamma, auto-crop, RTL y demas opciones.
5. Elige una carpeta destino.
6. Pulsa `Crear libro`.

## Crear tomos desde una carpeta por capitulos

1. Pulsa `Carpeta Origen` y selecciona la carpeta raiz de la serie.
2. En `Gestion de Tomos`, escribe titulo, numero de tomo, capitulo inicial y final.
3. Pulsa `Agregar/Actualizar` por cada tomo.
4. Elige `Carpeta Destino`.
5. Pulsa `Organizar Ahora` si quieres copiar los capitulos a carpetas por tomo.
6. Opcional: selecciona `Carpeta Portadas` y pulsa `Agregar Portadas`.
7. Elige `EPUB (Universal)` o `MOBI (Kindle Legacy)`.
8. Pulsa `Crear libro`.

## Nota sobre MOBI

EPUB se crea sin herramientas externas. MOBI requiere que exista `ebook-convert` de Calibre en el PATH o un `kindlegen.exe` junto a la app.
