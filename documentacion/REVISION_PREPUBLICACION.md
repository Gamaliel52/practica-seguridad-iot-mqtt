# Lista de control antes de publicar en GitHub

- [ ] Se comprobó la autoría y el permiso de publicación de los integrantes.
- [ ] No hay credenciales ni tokens de ThingsBoard, Pinata u otros servicios.
- [ ] `configuracion_lab.json`, `.env` y `mosquitto_lab.local.conf` NO están versionados.
- [ ] No hay capturas de tráfico, direcciones MAC reales, nombres de usuario de Windows, rutas personales ni IP del laboratorio original.
- [ ] No existen archivos de evidencia con datos de terceros.
- [ ] El README coincide con lo que el software ejecuta actualmente.
- [ ] Las pruebas `python -m unittest discover -s tests -v` finalizaron correctamente.
- [ ] Se realizó una prueba real en Windows antes de anunciar compatibilidad total.
- [ ] La licencia y créditos fueron aprobados antes de convertir el repositorio en público.

Antes de `git add`, ejecutar `git status --short` y revisar cada archivo. `.gitignore` no protege secretos incluidos previamente en commits.
