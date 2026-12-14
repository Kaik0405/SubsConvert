# SubsConvert

Herramienta de línea de comandos para traducir diálogos en inglés de archivos de vídeo al español y conservarlos como subtítulos SRT y pistas dentro de una copia remuxada del vídeo.

El proyecto ofrece dos flujos de trabajo:

- **Con subtítulos existentes:** extrae una pista en inglés incorporada en el vídeo, traduce los tiempos y textos con Argos Translate y añade una pista española al vídeo.
- **Sin subtítulos incorporados:** identifica una pista de audio en inglés, extrae el audio, transcribe la voz con Whisper Timestamped y traduce los segmentos de diálogo.

## Características

- Procesamiento por lotes recursivo de `.mkv`, `.mp4`, `.mov`, `.m4v`, `.webm`, `.avi` y `.ts`.
- Traducción local de inglés a español.
- Conservación de los tiempos originales de subtítulos y segmentos transcritos.
- Copia de los flujos originales sin recodificar vídeo ni audio.
- Inclusión de la pista española como pista predeterminada con idioma `spa`.
- Resumen final con archivos procesados, omitidos y fallidos.
- Pruebas automatizadas con `pytest`.

## Requisitos

- Windows con Python 3.11 o posterior.
- FFmpeg y FFprobe disponibles en `PATH`, o el paquete `static-ffmpeg`.
- Conexión a Internet durante la primera descarga del paquete Argos Translate y del modelo Whisper.
- Espacio libre suficiente para los archivos temporales y los resultados.

## Instalación

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

También puedes instalar el ejecutable de Task siguiendo la documentación oficial de Taskfile.

## Uso rápido

1. Copia los vídeos dentro de `files/`.
2. Ejecuta uno de los flujos:

```powershell
# Traducir pistas de subtítulos inglesas incorporadas
task con-subtitulos

# Transcribir pistas de audio inglesas sin subtítulos utilizables
task sin-subtitulos
```

Para ejecutar ambos flujos con los valores predeterminados:

```powershell
task
```

El primer flujo omite vídeos sin pistas inglesas. El segundo omite vídeos que ya contienen una pista inglesa utilizable.

## Uso directo

```powershell
python translate_subtitles.py with-subs --input-dir files --output-dir output
python translate_subtitles.py from-audio --input-dir files --output-dir output --model base
```

Si hay varias pistas inglesas, puedes indicar el índice detectado por FFprobe:

```powershell
python translate_subtitles.py with-subs --track-index 3
```

Los modelos Whisper disponibles incluyen `tiny`, `base`, `small`, `medium` y `large`. Los modelos más grandes ofrecen mayor precisión, pero requieren más memoria y tiempo de procesamiento.

## Resultados

- Subtítulos: `output/subtitles/<nombre>.es.srt`
- Vídeos: `output/video/<nombre>.es.mkv`

Los vídeos originales no se modifican.

## Desarrollo

Ejecuta todas las pruebas:

```powershell
python -m pytest -v
```

## Avisos

- Argos Translate descarga automáticamente el paquete inglés-español la primera vez que se usa.
- Whisper Timestamped usa el modelo indicado; la descarga inicial puede tardar dependiendo del modelo y la conexión.
- Poner datos de vídeo o derechos de autor en `files/` no los subirá a Git gracias a las reglas de `.gitignore`.

