# GitHub Publication Design

## Intent

Dejar el proyecto listo para compartir en GitHub sin incluir medios locales ni artefactos temporales.

## Goals

- Añadir una descripción clara de instalación y uso.
- Evitar que cachés, entornos, vídeos de entrada y resultados generados entren a Git.
- Crear un primer commit consistente.
- Configurar `origin` y publicar la rama actual en GitHub.

## Non-goals

- Cambiar el comportamiento de traducción.
- Añadir una licencia todavía.
- Añadir CI, empaquetado o una interfaz gráfica en esta fase.

## Approved approach

Crear `.gitignore`, `README.md` y un marcador vacío para `files/`; ejecutar las pruebas; revisar el contenido pendiente; hacer el primer commit; agregar `origin=https://github.com/Kaik0405/SubsConvert` y subir `master`.
