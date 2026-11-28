import os, sys, tempfile, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from apk_a_juego import desde_apk

with tempfile.TemporaryDirectory() as t:
    apk = os.path.join(t, "t.apk")
    with zipfile.ZipFile(apk, "w") as z:
        for n in ("assets/x-game/x-script.rpyc", "assets/x-game/x-chapters/x-chapter0.rpyc",
                  "assets/x-renpy/x-common/x-00a.rpyc", "assets/x-game/../evil.rpyc"):
            z.writestr(n, "d")
    dest = os.path.join(t, "out")
    assert desde_apk(apk, dest) == dest
    g = os.path.join(dest, "game")
    assert os.path.isfile(os.path.join(g, "script.rpyc"))
    assert os.path.isfile(os.path.join(g, "chapters", "chapter0.rpyc"))
    assert not os.path.exists(os.path.join(g, "x-renpy"))
    assert not os.path.exists(os.path.join(dest, "renpy"))
    assert not any("00a" in f for _, _, fs in os.walk(dest) for f in fs)
    assert not os.path.exists(os.path.join(dest, "evil.rpyc"))
    assert not os.path.exists(os.path.join(g, "evil.rpyc"))
    try:
        desde_apk(apk, dest)
        raise AssertionError("sin FileExistsError")
    except FileExistsError:
        pass
print("PRUEBA APK OK")
