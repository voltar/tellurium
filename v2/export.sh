#!/bin/bash
# Baut alle Druckteile von Tellurium v2 neu:
#   1. Mechanik-Teile inkl. Sockel und Datumsring-Inlay aus tellurium_v2.scad (OpenSCAD + BOSL2)
#   2. Oberflaechenmodelle Sonne/Erde/Mond fuer Mehrfarbdruck (AMS) und Malvarianten (bodies.py)
#   3. Vollfarb-Modelle fuer Druckdienste, Sonne und Erde hohl (vollfarbe.py, muss nach bodies.py laufen,
#      weil bodies.py die Vollfarb-Dateien noch als massive Kugeln schreibt)
# Aufruf: ./export.sh            alles
#         ./export.sh mechanik   nur Schritt 1
#         ./export.sh koerper    nur Schritte 2 und 3
set -e
cd "$(dirname "$0")"
WAS="${1:-alles}"
mkdir -p stl

if [ "$WAS" = "alles" ] || [ "$WAS" = "mechanik" ]; then
  P="sockel datumsring_inlay huelse zentralrad kurbelrad34 umkehrrad kurbelritzel kurbelknopf arm sonnenrad parallelrad erdhalterrad zwischenwelle_rad mondritzel erdritzel erdachsrohr mondrad mondarm neigungskopf"
  LOG=$(mktemp -d)
  echo "$P" | tr ' ' '\n' | xargs -P 7 -I{} sh -c 'openscad -o stl/{}.stl -D "part=\"{}\"" tellurium_v2.scad >"'"$LOG"'/{}.txt" 2>&1 || { echo "FEHLER {}"; exit 1; }; echo "ok {}"'
  if grep -l -i -E "error|warning" "$LOG"/*.txt >/dev/null 2>&1; then echo "Hinweise von OpenSCAD:"; grep -i -E "error|warning" "$LOG"/*.txt || true; fi
  rm -rf "$LOG"
fi

if [ "$WAS" = "alles" ] || [ "$WAS" = "koerper" ]; then
  python3 bodies.py
  python3 vollfarbe.py
fi
echo "fertig"
