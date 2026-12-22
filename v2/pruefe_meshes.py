#!/usr/bin/env python3
# Prueft STL (Ordner stl/) und OBJ/3MF (Ordner vollfarbe/) auf Druckbarkeit.
# Aufruf: python3 pruefe_meshes.py <verzeichnis v2> [--json ausgabe.json]
import sys, os, glob, json, zipfile
import numpy as np, trimesh
from collections import Counter

BED = (256.0, 256.0, 256.0)   # Bambu Lab X1/P1

def load(fn):
    if fn.endswith('.obj'):
        # OBJ mit UV-Textur: trimesh zerlegt Punkte an Texturkanten (vt), dadurch wirken
        # Textur-Naehte wie offene Kanten. Darum nur die geometrischen Punkte (v) und
        # die Punkt-Indizes der Flaechen auswerten.
        V, F = [], []
        for line in open(fn):
            if line.startswith('v '):
                V.append([float(x) for x in line.split()[1:4]])
            elif line.startswith('f '):
                idx = [int(t.split('/')[0]) for t in line.split()[1:]]
                for i in range(1, len(idx)-1):
                    F.append([idx[0]-1, idx[i]-1, idx[i+1]-1])
        m = trimesh.Trimesh(np.array(V), np.array(F), process=False)
    else:
        m = trimesh.load(fn, process=False, force='mesh')
    m.merge_vertices()          # Punkte mit gleichen Koordinaten zusammenfassen (wie im Slicer)
    return m

def check(fn):
    m = load(fn)
    cnt = Counter(map(tuple, m.edges_sorted))
    e = m.extents; s = sorted(e)
    r = dict(datei=os.path.basename(fn), dreiecke=int(len(m.faces)),
             wasserdicht=bool(m.is_watertight), orientierung_ok=bool(m.is_winding_consistent),
             volumen_positiv=bool(m.volume > 0), volumen_cm3=round(float(m.volume)/1000, 3),
             offene_kanten=int(sum(1 for c in cnt.values() if c == 1)),
             mehrfach_kanten=int(sum(1 for c in cnt.values() if c > 2)),
             entartet=int((m.area_faces < 1e-10).sum()),
             koerper=int(m.body_count),
             x=round(float(e[0]), 2), y=round(float(e[1]), 2), z=round(float(e[2]), 2),
             passt_bambu=bool(s[0] <= BED[0] and s[1] <= BED[1] and s[2] <= BED[2]))
    r['ok'] = (r['wasserdicht'] and r['orientierung_ok'] and r['volumen_positiv'] and
               r['offene_kanten'] == 0 and r['mehrfach_kanten'] == 0 and r['entartet'] == 0 and r['passt_bambu'])
    return r

def main():
    base = sys.argv[1]
    files = sorted(glob.glob(os.path.join(base, 'stl', '*.stl'))) + \
            sorted(glob.glob(os.path.join(base, 'vollfarbe', '*.3mf'))) + \
            sorted(glob.glob(os.path.join(base, 'vollfarbe', '*.obj')))
    rows = []
    print(f"{'Datei':28s} {'Dreiecke':>8s} {'dicht':>5s} {'orient':>6s} {'Vol cm3':>9s} {'offen':>5s} {'mehrf':>5s} {'entart':>6s} {'Koerp':>5s} {'X':>7s} {'Y':>7s} {'Z':>7s} {'Bambu':>5s} {'OK':>3s}")
    for f in files:
        r = check(f); r['pfad'] = os.path.relpath(f, base); rows.append(r)
        print(f"{r['pfad']:28s} {r['dreiecke']:8d} {str(r['wasserdicht']):>5s} {str(r['orientierung_ok']):>6s} {r['volumen_cm3']:9.3f} {r['offene_kanten']:5d} {r['mehrfach_kanten']:5d} {r['entartet']:6d} {r['koerper']:5d} {r['x']:7.2f} {r['y']:7.2f} {r['z']:7.2f} {str(r['passt_bambu']):>5s} {str(r['ok']):>3s}")
    nok = sum(r['ok'] for r in rows)
    print(f"\n{nok} von {len(rows)} Dateien in Ordnung")
    if '--json' in sys.argv:
        json.dump(rows, open(sys.argv[sys.argv.index('--json')+1], 'w'), indent=1)
    return 0 if nok == len(rows) else 1

if __name__ == '__main__':
    sys.exit(main())
