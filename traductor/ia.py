"""Cliente de IA. Por ahora: Ollama (local). Una API de pago se agrega como otra clase
con el mismo método traducir_lote()."""
import json
import os
import urllib.request

SISTEMA = """Eres un traductor profesional de videojuegos y novelas visuales del {origen} al español latino neutro.
Reglas:
- Traduce con naturalidad, conservando el tono, la personalidad y las emociones de cada personaje.
- Respeta la persona gramatical del original: si dice "you", traduce en segunda persona (tú); nunca lo cambies a "yo" ni a "él/ella".
- Si un elemento trae "tipo": "nombre", es el nombre de un personaje que se ve en pantalla: tradúcelo breve (ej. "Boy" -> "Niño"); si es un nombre propio, déjalo igual.
- Si un elemento trae "tipo": "imagen", es el texto de un botón o título dibujado en una imagen: tradúcelo lo más breve posible (ej. "Load Game" -> "Cargar Partida", "Settings" -> "Ajustes").
- Las marcas como ⟦0⟧, ⟦1⟧ son códigos del juego: cópialas EXACTAMENTE, todas, en el mismo orden, sin traducirlas ni quitarlas.
  Si encierran palabras (énfasis), encierra las palabras equivalentes en español. Ejemplo:
  "Oh, I ⟦0⟧do⟦1⟧ know." -> "Oh, ⟦0⟧claro⟦1⟧ que lo sé."
- No agregues explicaciones, notas ni comillas extra.
- Devuelve solo el JSON pedido."""

SISTEMA_TERMINOS = """Eres un traductor profesional de videojuegos del {origen} al español latino neutro. Armas el glosario de un juego antes de traducirlo. Devuelve solo el JSON pedido."""


# Modelo por defecto. Elegido comparando modelos que caben en 8 GB de VRAM sobre las mismas
# líneas de un juego real (2026-11-26): gemma4 e4b tuvo un tercio de los errores graves de
# aya-expanse:8b, nunca tradujo otra línea en vez de la pedida y fue ~1/3 más rápido.
MODELO = "gemma4:e4b-it-qat"


def _reiniciar_ollama():
    """Termux: arranca `ollama serve` si no responde y espera a que conteste."""
    import subprocess, time
    try:
        urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=5).read()
        time.sleep(3)
        return
    except OSError:
        pass
    subprocess.Popen(["ollama", "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)
    for _ in range(60):
        time.sleep(2)
        try:
            urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=5).read()
            return
        except OSError:
            pass


class Ollama:
    def __init__(self, modelo=MODELO, url="http://127.0.0.1:11434", origen="inglés"):
        self.modelo = modelo
        self.url = url.rstrip("/")
        self.origen = origen
        # Lotes que Ollama atiende a la vez (variable OLLAMA_NUM_PARALLEL; ver README).
        try:
            self.paralelo = max(1, int(os.environ.get("OLLAMA_NUM_PARALLEL") or 2))
        except ValueError:
            self.paralelo = 2

    def comprobar(self):
        """None si Ollama responde y tiene el modelo; si no, el motivo."""
        try:
            with urllib.request.urlopen(self.url + "/api/tags", timeout=10) as r:
                modelos = [m["name"] for m in json.loads(r.read().decode("utf-8"))["models"]]
        except Exception as err:
            return "Ollama no responde en %s (%s). Ábrelo y vuelve a intentar." % (self.url, err)
        if not any(m == self.modelo or m.split(":")[0] == self.modelo for m in modelos):
            return "Ollama no tiene el modelo %s. Instálalo con: ollama pull %s" % (self.modelo, self.modelo)
        return None

    def _chat(self, mensajes, esquema, semilla=1):
        cuerpo = json.dumps({
            "model": self.modelo,
            "messages": mensajes,
            "stream": False,
            "format": esquema,
            # Sin "pensar" antes de responder (gemma4, qwen3.5…): para traducir no mejora y
            # tarda mucho más. Los modelos que no piensan lo ignoran.
            "think": False,
            # num_ctx 4096: un lote de 24 usa ~1500 tokens; menos memoria = más rápido.
            # keep_alive: el modelo queda cargado entre lotes y pasos (recargarlo cuesta ~7 s).
            "options": {"temperature": 0.2, "seed": semilla, "num_ctx": 2048, "num_thread": 4},  # Termux: 4 hilos y ctx 2048 (con más el servidor muere)
            "keep_alive": "30m",
        }).encode("utf-8")
        req = urllib.request.Request(self.url + "/api/chat", data=cuerpo,
                                     headers={"Content-Type": "application/json"})
        for intento in range(4):   # Termux: el servidor de Ollama se cae; lo reinicia y reintenta
            try:
                with urllib.request.urlopen(req, timeout=180) as r:
                    datos = json.loads(r.read().decode("utf-8"))
                break
            except OSError:
                if intento == 3:
                    raise
                _reiniciar_ollama()
                req = urllib.request.Request(self.url + "/api/chat", data=cuerpo,
                                             headers={"Content-Type": "application/json"})
        # Métricas de Ollama (para medir velocidad): tokens y nanosegundos.
        self.ultimo = {k: datos.get(k, 0) for k in ("load_duration", "prompt_eval_count",
                       "prompt_eval_duration", "eval_count", "eval_duration", "total_duration")}
        return datos["message"]["content"]

    def traducir_terminos(self, terminos):
        """terminos: [(término, [líneas de ejemplo])]. Devuelve {término: traducción fija}.
        (Sin traducciones de ejemplo: un modelo chico copia trozos de ellas al término.)"""
        claves = [t for t, _ in terminos]
        esquema = {"type": "object", "properties": {t: {"type": "string"} for t in claves},
                   "required": claves}
        lista = "\n".join("- %s\n" % t + "\n".join("    ejemplo: %s" % o[:200] for o in ejemplos)
                          for t, ejemplos in terminos)
        pedido = (
            "Estos términos se repiten en el juego. Da para cada uno UNA traducción al español "
            "que se usará siempre, en todas las líneas.\n"
            "- Nombres propios de personas, mascotas, marcas, empresas, programas o títulos de "
            "obras (juegos, DLC, libros, canciones): déjalos EXACTAMENTE igual.\n"
            "- Lugares, cargos, objetos y conceptos con nombre común: tradúcelos breve, con "
            "mayúscula inicial como en el original.\n"
            "Términos:\n%s\n\nResponde un objeto con cada término y SOLO su traducción." % lista)
        mensajes = [{"role": "system", "content": SISTEMA_TERMINOS.format(origen=self.origen)},
                    {"role": "user", "content": pedido}]
        respuesta = json.loads(self._chat(mensajes, esquema))
        return {t: v for t, v in respuesta.items() if t in claves and isinstance(v, str)}

    def traducir_lote(self, lineas, glosario_txt, contexto=None, semilla=1):
        """lineas: lista de dicts {id, quien, texto, max?}. Devuelve {id: traduccion}."""
        ids = [l["id"] for l in lineas]
        # Respuesta compacta {"0": "...", "1": "..."}: escribir es lo que cuesta tiempo y el
        # envoltorio [{"id":..,"es":..}] gastaba ~1/3 de los tokens. El esquema exige cada id.
        esquema = {
            "type": "object",
            "properties": {i: {"type": "string"} for i in ids},
            "required": ids,
        }
        partes = []
        if glosario_txt:
            partes.append("Glosario:\n" + glosario_txt)
        # contexto: lista de líneas anteriores, o {"antes": [...], "despues": [...]}.
        antes, despues = (contexto.get("antes"), contexto.get("despues")) \
            if isinstance(contexto, dict) else (contexto, None)
        if antes:
            partes.append("Contexto: líneas anteriores (NO las traduzcas; si traen «→», esa es "
                          "su traducción ya hecha: sigue los mismos términos y el mismo tono):\n"
                          + "\n".join(antes))
        if despues:
            partes.append("Contexto: líneas que vienen DESPUÉS de los textos a traducir (NO las "
                          "traduzcas):\n" + "\n".join(despues))
        # Entrada con la MISMA forma que la salida ({"id": "texto"}); los datos de cada línea
        # van aparte en texto plano (si van dentro del JSON, la IA los copia en la respuesta).
        datos_l = []
        for l in lineas:
            d = []
            if l.get("quien"):
                d.append("habla %s" % l["quien"])
            if l.get("tipo") in ("nombre", "imagen"):
                d.append("\"tipo\": \"%s\"" % l["tipo"])
            if l.get("max"):
                d.append("máximo %d caracteres" % l["max"])
            if l.get("nota"):
                d.append(l["nota"])
            if d:
                datos_l.append("%s: %s" % (l["id"], "; ".join(d)))
        if datos_l:
            partes.append("Datos de cada línea (no los incluyas en la respuesta):\n" + "\n".join(datos_l))
        textos = {l["id"]: l["texto"] for l in lineas}
        partes.append("Textos a traducir:\n" + json.dumps(textos, ensure_ascii=False, indent=1)
                      + "\n\nResponde el mismo objeto con cada id y SOLO su traducción al español.")
        mensajes = [{"role": "system", "content": SISTEMA.format(origen=self.origen)},
                    {"role": "user", "content": "\n\n".join(partes)}]
        respuesta = json.loads(self._chat(mensajes, esquema, semilla))
        return {i: t for i, t in respuesta.items() if i in ids and isinstance(t, str)}


class Google(Ollama):
    """Traductor automático (Google vía deep-translator). Sin Ollama: mucho más rápido;
    el texto sale del teléfono hacia Google. Se activa con TRADUCTOR=google."""

    def __init__(self, origen="inglés", **_):
        super().__init__(modelo="google", origen=origen)

    def comprobar(self):
        return None

    def traducir_terminos(self, terminos):
        from deep_translator import GoogleTranslator
        t = GoogleTranslator(source="en", target="es")
        return {k: (t.translate(k) or k) for k, _ in terminos}

    def traducir_lote(self, lineas, glosario_txt, contexto=None, semilla=1):
        from deep_translator import GoogleTranslator
        t = GoogleTranslator(source="en", target="es")
        con_texto = [l for l in lineas if l["texto"].strip()]
        if not con_texto:
            return {}
        salida = t.translate_batch([l["texto"] for l in con_texto])
        return {l["id"]: (s or "") for l, s in zip(con_texto, salida)}


class Claude(Ollama):
    """Traduce con la API de Claude (nube): rápido y en paralelo. El texto del juego sale del equipo.
    Clave en ANTHROPIC_API_KEY o en el archivo ~/.anytoes_clave. Modelo: CLAUDE_MODELO (por defecto
    claude-haiku-5-5). Lotes a la vez: CLAUDE_PARALELO (por defecto 16)."""

    def __init__(self, origen="inglés", **_):
        super().__init__(modelo=os.environ.get("CLAUDE_MODELO", "claude-haiku-5-5"), origen=origen)
        self.paralelo = int(os.environ.get("CLAUDE_PARALELO", 16))
        clave = os.environ.get("ANTHROPIC_API_KEY")
        if not clave:
            ruta = os.path.expanduser("~/.anytoes_clave")
            clave = open(ruta).read().strip() if os.path.exists(ruta) else ""
        self.clave = clave

    def comprobar(self):
        return None if self.clave else "Falta la clave: ANTHROPIC_API_KEY o el archivo ~/.anytoes_clave"

    def _chat(self, mensajes, esquema, semilla=1):
        import time
        sistema = "\n".join(m["content"] for m in mensajes if m["role"] == "system")
        resto = [m for m in mensajes if m["role"] != "system"]
        cuerpo = json.dumps({"model": self.modelo, "max_tokens": 8000, "temperature": 0.2,
                             "system": sistema + "\nResponde SOLO con el objeto JSON pedido, sin texto extra.",
                             "messages": resto}).encode("utf-8")
        for intento in range(5):
            req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=cuerpo, headers={
                "content-type": "application/json", "x-api-key": self.clave, "anthropic-version": "2023-06-01"})
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    datos = json.loads(r.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 502, 503, 529) and intento < 4:
                    time.sleep(2 * (intento + 1))
                    continue
                raise
        texto = "".join(b.get("text", "") for b in datos.get("content", []))
        i, j = texto.find("{"), texto.rfind("}")
        self.ultimo = {}
        return texto[i:j + 1] if i >= 0 and j > i else texto


class Gemini(Ollama):
    """Traduce con la API de Gemini (nube). La clave va en GEMINI_API_KEY (archivo .env, no en el código).
    Modelo: GEMINI_MODELO (por defecto gemini-flash-lite-latest). Lotes a la vez: GEMINI_PARALELO (por defecto 4:
    el plan gratis limita las peticiones por minuto; ante un 429 reintenta con espera)."""

    def __init__(self, origen="inglés", **_):
        super().__init__(modelo=os.environ.get("GEMINI_MODELO", "gemini-flash-lite-latest"), origen=origen)
        self.paralelo = int(os.environ.get("GEMINI_PARALELO", 4))
        self.clave = os.environ.get("GEMINI_API_KEY", "")

    def comprobar(self):
        return None if self.clave else "Falta GEMINI_API_KEY (ponla en el archivo .env)"

    def _chat(self, mensajes, esquema, semilla=1):
        import time
        sistema = "\n".join(m["content"] for m in mensajes if m["role"] == "system")
        usuario = "\n\n".join(m["content"] for m in mensajes if m["role"] != "system")
        cuerpo = json.dumps({
            "systemInstruction": {"parts": [{"text": sistema}]},
            "contents": [{"role": "user", "parts": [{"text": usuario}]}],
            "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
        }).encode("utf-8")
        url = "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent" % self.modelo
        cabeceras = {"content-type": "application/json", "x-goog-api-key": self.clave}
        for intento in range(6):
            req = urllib.request.Request(url, data=cuerpo, headers=cabeceras)
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    datos = json.loads(r.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 503) and intento < 5:
                    time.sleep(15 * (intento + 1))
                    continue
                raise
        texto = "".join(p.get("text", "") for c in datos.get("candidates", [])[:1]
                        for p in c.get("content", {}).get("parts", []))
        self.ultimo = {}
        i, j = texto.find("{"), texto.rfind("}")
        return texto[i:j + 1] if i >= 0 and j > i else texto
