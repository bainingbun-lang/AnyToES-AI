"""Arma la APK traducida a partir de la APK original y el proyecto traducido por traducir.py.
Uso: python3 android/construir_apk.py original.apk trabajo/<juego> salida.apk [--sdk RUTA]
El SDK de Ren'Py debe ser de la MISMA versión que la APK (ver log.txt del juego): los .rpyc de
otra versión no cargan y el juego se cierra."""
import argparse, glob, json, os, re, shutil, subprocess, sys, tempfile, zipfile

AQUI = os.path.dirname(os.path.abspath(__file__))
KEYSTORE = os.path.join(AQUI, "debug.keystore")
CACHE_VIEJA = ("x-cache/x-bytecode-", "x-cache/x-py3analysis", "x-cache/x-screens.rpyb")


def pares_tl(tl):
    """{original: traduccion} sacado de los bloques translate de tl/<idioma>."""
    pares = {}
    for ruta in glob.glob(tl + "/**/*.rpy", recursive=True):
        orig = None
        for l in open(ruta, encoding="utf-8-sig").read().split("\n"):
            m = re.match(r'^\s*#\s*"(.*)"\s*$', l) or re.match(r'^\s*old "(.*)"\s*$', l)
            if m:
                orig = m.group(1)
                continue
            m = re.match(r'^\s*(?:new )?"(.*)"\s*$', l)
            if m and orig is not None:
                if m.group(1).strip():
                    pares.setdefault(orig, m.group(1))
                orig = None
    return pares


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("apk")
    ap.add_argument("proyecto")
    ap.add_argument("salida")
    ap.add_argument("--sdk", default=os.environ.get("RENPY_SDK_BUILD", os.path.expanduser("~/renpy-test/renpy-8.6.1-sdkarm")))
    ap.add_argument("--idioma", default="spanish")
    a = ap.parse_args()

    tmp = tempfile.mkdtemp(prefix="apk_")
    game = os.path.join(tmp, "game")
    shutil.copytree(os.path.join(a.proyecto, "game"), game)
    for f in glob.glob(game + "/**/*.rpyc", recursive=True) + glob.glob(game + "/**/*.rpymc", recursive=True):
        os.remove(f)
    for d in ("cache", "saves"):
        shutil.rmtree(os.path.join(game, d), ignore_errors=True)
    pares = pares_tl(os.path.join(game, "tl", a.idioma))
    open(os.path.join(game, "traductor_idioma.rpy"), "w", encoding="utf-8").write('define config.language = "%s"\n' % a.idioma)
    open(os.path.join(game, "traductor_inicio.rpy"), "w", encoding="utf-8").write(
        'label splashscreen:\n    "Traducción completa: idioma español cargado."\n    return\n')
    open(os.path.join(game, "traductor_textos.rpy"), "w", encoding="utf-8").write(
        "init python:\n    _TRAD = %s\n    config.replace_text = lambda s: _TRAD.get(s, s)\n" % json.dumps(pares, ensure_ascii=False))

    r = subprocess.run(["grun", "./lib/py3-linux-aarch64/python", "renpy.py", tmp, "compile"], cwd=a.sdk,
                       capture_output=True, text=True)
    nuevos = {}
    for ruta in glob.glob(game + "/**/*.rpyc", recursive=True):
        partes = os.path.relpath(ruta, game).split(os.sep)
        nuevos["assets/x-game/" + "/".join("x-" + p for p in partes)] = ruta
    if not nuevos:
        sys.exit("No se compiló nada con el SDK:\n%s%s" % (r.stdout[-800:], r.stderr[-800:]))

    sin_firmar = os.path.join(tmp, "sin_firmar.apk")
    with zipfile.ZipFile(a.apk) as zf, zipfile.ZipFile(sin_firmar, "w") as out:
        vistos = set()
        for i in zf.infolist():
            n = i.filename
            if n.startswith("META-INF/") and n.rsplit(".", 1)[-1] in ("SF", "RSA", "DSA", "EC", "MF"):
                continue
            if any(n.startswith("assets/x-game/" + c) for c in CACHE_VIEJA):
                continue
            if n in nuevos:
                out.write(nuevos[n], n, compress_type=zipfile.ZIP_DEFLATED)
                vistos.add(n)
                continue
            out.writestr(i, zf.read(n), compress_type=i.compress_type)
        for n, ruta in nuevos.items():
            if n not in vistos:
                out.write(ruta, n, compress_type=zipfile.ZIP_DEFLATED)
    alineada = os.path.join(tmp, "alineada.apk")
    subprocess.run(["zipalign", "-p", "-f", "4", sin_firmar, alineada], check=True)
    subprocess.run(["apksigner", "sign", "--ks", KEYSTORE, "--ks-pass", "pass:android", "--ks-key-alias", "debug",
                    "--key-pass", "pass:android", "--out", a.salida, alineada], check=True)
    subprocess.run(["apksigner", "verify", a.salida], check=True, capture_output=True)
    shutil.rmtree(tmp, ignore_errors=True)
    print("APK lista: %s (%d scripts compilados, %d textos)" % (a.salida, len(nuevos), len(pares)))


if __name__ == "__main__":
    main()
