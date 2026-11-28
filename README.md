# AnyToES-AI para Android (Termux)

Port a Android de [AnyToES-AI](https://github.com/JCLDEVER/AnyToES-AI), la herramienta de
JCLDEVER que traduce novelas visuales hechas con Ren'Py al español. La versión original corre
en Windows y pide un juego de escritorio. Esta rama la mueve a un teléfono: se le da el APK de
un juego, trabaja desde la terminal de Termux y devuelve otro APK ya en español, firmado y listo
para instalar. No hay app ni ventanas, todo se hace con comandos.

El motor de traducción, el glosario, la memoria de frases, las marcas protegidas y la revisión
son los de JCLDEVER. Lo que se añadió aquí es lo mínimo para que ese motor funcione en Termux y
para que el resultado entre de vuelta en un APK.

## Créditos

La herramienta es de **JCLDEVER** ([AnyToES-AI](https://github.com/JCLDEVER/AnyToES-AI), licencia
MIT). Sin su trabajo esto no existiría; yo solo lo adapté al teléfono.

Piezas de terceros que se usan:

- [Ren'Py](https://www.renpy.org), el motor de los juegos (el SDK arm sirve para compilar).
- [unrpyc](https://github.com/CensoredUsername/unrpyc), para volver a leer scripts compilados.
- [Ollama](https://ollama.com) con el modelo Hy-MT2 1.8B, para traducir sin salir del teléfono.
- La API de [Gemini](https://ai.google.dev) de Google, para traducir rápido en la nube.
- [Tesseract](https://github.com/tesseract-ocr/tesseract), que el original usa para el texto de
  las imágenes (aquí se omite).

## Cómo funciona

Un APK de Ren'Py guarda los diálogos ya compilados (`.rpyc`). El proceso, en orden:

1. Se abre el APK y se saca la carpeta `game/`.
2. unrpyc devuelve los scripts a texto, y el SDK de Ren'Py genera la plantilla de traducción
   (`tl/spanish`).
3. El traductor original extrae cada línea, protege los códigos del juego (`{i}`, `[nombre]`,
   `\n`), arma el glosario y manda lotes de frases al modelo.
4. Cada respuesta se comprueba. Si el modelo se niega o rompe un código, esa línea no se usa y
   queda en inglés.
5. `android/construir_apk.py` vuelve a compilar los scripts con el mismo Ren'Py que trae el APK,
   los mete en el APK original, quita la caché vieja, alinea y firma.

El punto delicado es el paso 5: si el SDK es de otra versión que el juego, el juego no arranca.
Hay que mirar la versión en el `log.txt` del juego y bajar ese SDK.

## Qué se cambió respecto al original

- `traductor/motores/renpy.py`: si el juego no trae el motor de Windows, usa el SDK arm con
  `grun` (`android/motor_termux.sh`).
- `traductor/ia.py`: en Ollama, 4 hilos y contexto de 2048 (con más se cae), con reinicio y
  reintento del servidor. Dos clientes nuevos, `Gemini` y `Claude`, que usan el mismo prompt y el
  mismo glosario.
- `traductor/marcas.py`: filtro para las respuestas del tipo "no puedo traducir esto".
- `traducir.py`: lee un archivo `.env`, deja de crear el acceso directo de Windows si no hay
  PowerShell y acepta el tamaño de lote por `TRAD_LOTE`.
- `android/`: sacar el juego del APK, compilar y armar el APK firmado.

## Usarlo

Los requisitos, los comandos paso a paso y los errores que ya salieron están en
[TERMUX.md](TERMUX.md). La versión de escritorio sigue descrita en
[README-WINDOWS.md](README-WINDOWS.md).

Para traducir con Gemini en vez de con el modelo local, se crea un archivo `.env` junto a
`traducir.py` (está en `.gitignore`, no se sube):

```
GEMINI_API_KEY=tu_clave
```

y se lanza con `TRADUCTOR=gemini TRAD_LOTE=60 GEMINI_PARALELO=2 python3 -u traducir.py todo ...`.

## Cómo le fue

Probado con un solo juego (Fresh Horizons, 588 líneas) en un Samsung SM-S731B.

- Con Hy-MT2 y Qwen 0.5B en el teléfono tardó cerca de una hora, y varias frases salieron mal.
- Con Gemini (plan gratis) las 588 líneas salieron en unos 4 minutos y con mejor calidad. El
  plan gratis limita las peticiones por minuto, así que un juego mucho más grande no cabe en ese
  tiempo.
- Google Translate sin clave bloqueó la IP del teléfono. Argos Translate no se pudo instalar en
  Termux.

Pendiente: probarlo con más juegos y más teléfonos, y repasar a mano los textos dudosos.

## Aviso

Úsalo solo con juegos que tengas derecho a traducir. Al traducir con Gemini o Claude, el texto
del juego sale del teléfono hacia ese servicio.

## Licencia

[MIT](LICENSE), la misma del proyecto original.
