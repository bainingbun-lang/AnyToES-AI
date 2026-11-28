# AnyToES-AI en Termux (terminal, sin app)

Traduce un juego Ren'Py de Android (APK) al español desde Termux, usando el traductor original
(`traducir.py`) y un script que arma la APK traducida.

## Requisitos

- `python3`, `zipalign`, `apksigner`, `keytool`, `adb` (para instalar)
- Una clave de la API de Gemini (gratis en https://aistudio.google.com/apikey), guardada en `.env`
- `ollama` con un modelo de traducción, solo si quieres traducir sin conexión (opcional)
- `grun` (corre el SDK de Ren'Py arm dentro de Termux)
- Dos SDK de Ren'Py arm en `~/renpy-test/`:
  - `renpy-8.6.2-sdkarm`: motor del traductor (variable `RENPY_SDK`)
  - `renpy-8.6.1-sdkarm`: **debe ser la misma versión que la APK** (se ve en `log.txt` del juego,
    línea `Ren'Py 8.x.y`). Con otra versión, los `.rpyc` no cargan y el juego se cierra.
  - Descarga: `https://www.renpy.org/dl/<version>/renpy-<version>-sdkarm.tar.bz2`
- `unrpyc` en `~/tools/unrpyc` (para descompilar los `.rpyc` de la APK)
- `pip install deep-translator` solo si usas Google (opcional; puede bloquear la IP)

## Uso

1. Sacar el juego de la APK (carpeta con `game/`):
   `python3 -c "import sys; sys.path.insert(0,'android'); from apk_a_juego import desde_apk; desde_apk('juego.apk','/ruta/juego')"`
2. Crear el archivo `.env` junto a `traducir.py` (está en `.gitignore`, no se sube):
   `GEMINI_API_KEY=tu_clave`
3. Traducir con el traductor original, usando la API:
   `TRADUCTOR=gemini TRAD_LOTE=60 GEMINI_PARALELO=2 python3 -u traducir.py todo /ruta/juego --sin-imagenes`
   Deja la copia traducida en `trabajo/<juego>`. Si se corta, repite el comando: reanuda desde la memoria.
   Para traducir sin conexión: `ollama serve &` y quitar `TRADUCTOR`, con `--modelo hy-mt2-1.8b-q4`.
4. Armar la APK:
   `python3 android/construir_apk.py juego.apk trabajo/<juego> juego-es.apk`
5. Instalar: `adb install -r juego-es.apk` y, si la versión no cambió, `adb shell pm clear <paquete>`
   (Android no vuelve a extraer los archivos del juego si el código de versión es el mismo).

## Adaptaciones al traductor original

- `traductor/motores/renpy.py`: si el juego no trae el motor de Windows, usa el SDK arm con `grun`
  (`android/motor_termux.sh`).
- `traductor/ia.py`: clientes `Gemini` (principal) y `Claude` por API, con lotes en paralelo y reintento
  ante el límite de peticiones. En Ollama, 4 hilos y contexto 2048, reinicio del servidor y espera de 180 s.
  Cliente `Google` opcional (`TRADUCTOR=google`).
- `traducir.py`: omite el acceso directo de Windows si no hay PowerShell.

## Lo que aprendimos (errores que ya pasaron)

- Los `.rpy` sueltos dentro de la APK no se ejecutan: hay que compilarlos a `.rpyc`.
- Los `.rpyc` compilados con otra versión de Ren'Py no cargan: error
  `PyExpr was given an invalid value for its py argument` y el juego se cierra.
- Si `adb uninstall` falla con `DELETE_FAILED_INTERNAL_ERROR`, usa `adb shell pm clear <paquete>`.
- Ollama en el teléfono se cae con carga alta; el traductor lo reinicia solo.

## Estado y límites

- Probado con un juego (Fresh Horizons) en un Samsung SM-S731B: la traducción se ve en el juego.
- 585 de 588 textos traducidos. La calidad de las líneas hechas con el modelo pequeño es baja:
  revisa con `traducir.py` (opción de revisión) o retraduce con un modelo mejor.
- Instalar sobre el juego original falla por la firma distinta: desinstala antes (borra los guardados).
- Sin glosario de géneros: en terminal sin consola se usan las sugerencias.
- Solo para juegos que tengas derecho a traducir.
