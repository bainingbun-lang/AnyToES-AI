#!/bin/sh
# Motor de Ren'Py para Termux: el SDK arm se corre con grun. Recibe los mismos argumentos que python.
cd "$RENPY_SDK" && exec grun ./lib/py3-linux-aarch64/python "$@"
