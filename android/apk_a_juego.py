import os, shutil, sys, zipfile

PREFIJO = "assets/x-game/"
MAX_ENTRADAS = 50000
MAX_BYTES = 2 * 1024 ** 3


def _destino(nombre):
    rel = nombre[len(PREFIJO):]
    if nombre.startswith("/") or "\\" in nombre:
        return None
    partes = rel.split("/")
    if any(p in ("", "..", ".") for p in partes):
        return None
    return [p[2:] if p.startswith("x-") else p for p in partes]


def desde_apk(apk, carpeta):
    game = os.path.join(carpeta, "game")
    if os.path.exists(game):
        raise FileExistsError(game)
    with zipfile.ZipFile(apk, "r") as zf:
        infos = zf.infolist()
        if len(infos) > MAX_ENTRADAS:
            raise ValueError("demasiadas entradas")
        if sum(i.file_size for i in infos) > MAX_BYTES:
            raise ValueError("tamano total excesivo")
        for i in infos:
            if i.is_dir() or not i.filename.startswith(PREFIJO):
                continue
            partes = _destino(i.filename)
            if not partes:
                print("ignorada (ruta insegura): %r" % i.filename, file=sys.stderr)
                continue
            dest = os.path.join(game, *partes)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with zf.open(i) as src, open(dest, "wb") as out:
                shutil.copyfileobj(src, out)
    return carpeta


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("uso: apk_a_juego.py <archivo.apk> <carpeta_destino>")
    ruta = desde_apk(sys.argv[1], sys.argv[2])
    n = sum(len(f) for _, _, f in os.walk(os.path.join(ruta, "game")))
    print("%d archivos extraidos en %s" % (n, ruta))
