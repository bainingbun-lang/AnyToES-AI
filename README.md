# AnyToES-AI para Android (Termux)

Port a Android de [AnyToES-AI](https://github.com/JCLDEVER/AnyToES-AI), la herramienta de
JCLDEVER que traduce novelas visuales hechas con Ren'Py al español. La versión original corre
en Windows y pide un juego de escritorio. Esta rama la mueve a un teléfono: se le da el APK de
un juego, trabaja desde la terminal de Termux y devuelve otro APK ya en español, firmado y listo
para instalar. No hay app ni ventanas, todo se hace con comandos.

![Una corrida completa: 588 líneas traducidas y la APK armada](docs/traduccion.gif)

La animación está armada con las líneas reales del log de una corrida (Fresh Horizons, 588
líneas). El tiempo total medido fue de 270 segundos; los intervalos del GIF son solo ilustrativos.

Las frases se mandan a una API de traducción (Gemini) en vez de a un modelo corriendo en el
teléfono. Con un modelo local pequeño la misma corrida tardaba cerca de una hora y varias frases
salían mal. Ollama sigue disponible como opción sin conexión, pero ya no es el camino por defecto.

El motor de traducción, el glosario, la memoria de frases, las marcas protegidas y la revisión
son los de JCLDEVER. Lo que se añadió aquí es lo mínimo para que ese motor funcione en Termux,
para que hable con una API y para que el resultado entre de vuelta en un APK.

## Créditos

La herramienta es de **JCLDEVER** ([AnyToES-AI](https://github.com/JCLDEVER/AnyToES-AI), licencia
MIT). Sin su trabajo esto no existiría; yo solo lo adapté al teléfono.

Piezas de terceros que se usan:

- La API de [Gemini](https://ai.google.dev) de Google, que hace la traducción.
- [Ren'Py](https://www.renpy.org), el motor de los juegos (el SDK arm sirve para compilar).
- [unrpyc](https://github.com/CensoredUsername/unrpyc), para volver a leer scripts compilados.
- [Ollama](https://ollama.com) con el modelo Hy-MT2 1.8B, para traducir sin conexión (opcional).
- [Tesseract](https://github.com/tesseract-ocr/tesseract), que el original usa para el texto de
  las imágenes (aquí se omite).

## Cómo funciona

Un APK de Ren'Py guarda los diálogos ya compilados (`.rpyc`). El proceso, en orden:

1. Se abre el APK y se saca la carpeta `game/`.
2. unrpyc devuelve los scripts a texto, y el SDK de Ren'Py genera la plantilla de traducción
   (`tl/spanish`).
3. El traductor original extrae cada línea, protege los códigos del juego (`{i}`, `[nombre]`,
   `\n`), arma el glosario y manda lotes de frases a la API.
4. Cada respuesta se comprueba. Si el servicio se niega o rompe un código, esa línea no se usa y
   queda en inglés.
5. `android/construir_apk.py` vuelve a compilar los scripts con el mismo Ren'Py que trae el APK,
   los mete en el APK original, quita la caché vieja, alinea y firma.

El punto delicado es el paso 5: si el SDK es de otra versión que el juego, el juego no arranca.
Hay que mirar la versión en el `log.txt` del juego y bajar ese SDK.

## Qué se cambió respecto al original

- `traductor/ia.py`: clientes nuevos `Gemini` (el principal) y `Claude`, que usan el mismo
  prompt, el mismo glosario y la misma validación que el cliente de Ollama. Mandan varios lotes a
  la vez y reintentan con espera cuando la API responde que hay demasiadas peticiones. En Ollama,
  4 hilos y contexto de 2048, con reinicio y reintento del servidor.
- `traductor/motores/renpy.py`: si el juego no trae el motor de Windows, usa el SDK arm con
  `grun` (`android/motor_termux.sh`).
- `traductor/marcas.py`: filtro para las respuestas del tipo "no puedo traducir esto".
- `traducir.py`: lee un archivo `.env`, elige el servicio con `TRADUCTOR`, acepta el tamaño de
  lote por `TRAD_LOTE` y deja de crear el acceso directo de Windows si no hay PowerShell.
- `android/`: sacar el juego del APK, compilar y armar el APK firmado.

## Usarlo

Los requisitos, los comandos paso a paso y los errores que ya salieron están en
[TERMUX.md](TERMUX.md). La versión de escritorio sigue descrita en
[README-WINDOWS.md](README-WINDOWS.md).

La clave de Gemini se crea gratis en [Google AI Studio](https://aistudio.google.com/apikey) y va
en un archivo `.env` junto a `traducir.py`. Ese archivo está en `.gitignore`: la clave no se
sube, y no hay que escribirla en el código.

```
GEMINI_API_KEY=tu_clave
```

Y se lanza así:

```
TRADUCTOR=gemini TRAD_LOTE=60 GEMINI_PARALELO=2 python3 -u traducir.py todo /ruta/juego --sin-imagenes
python3 android/construir_apk.py juego.apk trabajo/juego juego-es.apk
```

El modelo por defecto es `gemini-flash-lite-latest` (se cambia con `GEMINI_MODELO`). Para
traducir sin conexión, se quita `TRADUCTOR` y se usa Ollama con `--modelo`.

## Cómo le fue

Probado con un solo juego (Fresh Horizons, 588 líneas) en un Samsung SM-S731B.

- Con Gemini (plan gratis) las 588 líneas salieron en 270 segundos, con mejor calidad. Las
  primeras 459 tardaron menos de un minuto; el resto fue más lento porque el plan gratis limita
  las peticiones por minuto. Un juego mucho más grande no cabe en ese tiempo sin un plan de pago.
- Con Hy-MT2 y Qwen 0.5B en el teléfono tardó cerca de una hora, y varias frases salieron mal.
- Google Translate sin clave bloqueó la IP del teléfono. Argos Translate no se pudo instalar en
  Termux.

Pendiente: probarlo con más juegos y más teléfonos, y repasar a mano los textos dudosos.

## Aviso

Úsalo solo con juegos que tengas derecho a traducir. El texto del juego sale del teléfono hacia
el servicio de traducción (Google, en el caso de Gemini), así que no lo uses con material que no
quieras enviar fuera.

## Licencia

[MIT](LICENSE), la misma del proyecto original.
