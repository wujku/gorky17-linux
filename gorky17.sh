#!/bin/sh
# Uruchamia Gorky 17 (wersja ZOOM Platform) przez umu i GE-Proton.
# Zmienne WINEPREFIX i PROTONPATH można nadpisać z zewnątrz.
export GAMEID="umu-253920"
export STORE="zoomplatform"
export WINEPREFIX="${WINEPREFIX:-$HOME/Games/gorky17}"

# UMU-Proton nie ma dekodera MP43 i gra wisi na różowym filmie, dlatego GE-Proton.
# Najpierw najnowszy zainstalowany. Gdy nie ma żadnego, umu pobierze go samo (ok. 600 MB).
if [ -z "$PROTONPATH" ]; then
    PROTONPATH=$(ls -d "$HOME"/.local/share/Steam/compatibilitytools.d/GE-Proton* 2>/dev/null | sort -V | tail -n 1)
    export PROTONPATH="${PROTONPATH:-GE-Proton}"
fi

UMU="$HOME/.cache/zoom-platform/umu/umu-run"
[ -x "$UMU" ] || UMU=$(command -v umu-run) || { echo "Nie znaleziono umu-run." >&2; exit 1; }

GAME='C:\ZOOM PLATFORM\TopWare Interactive\Gorky 17'
exec "$UMU" start /b /d "$GAME" "$GAME\\gorky17.exe"
