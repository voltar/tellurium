# Vorschaubild der Oberflaechenmodelle (Sonne, Erde Ozean+Land, Mond) -> renders/oberflaechen_bereinigt.png
# Jeder Koerper wird einzeln gerendert, damit sich die Ansichten nicht ueberschneiden.
import os; os.environ['PYOPENGL_PLATFORM'] = 'egl'
import numpy as np, trimesh, pyrender
from PIL import Image, ImageDraw, ImageFont

def load(n):
    return trimesh.load(f'stl/{n}.stl', force='mesh')
def Rx(a):
    return trimesh.transformations.rotation_matrix(np.radians(a), [1, 0, 0])
def Rz(a):
    return trimesh.transformations.rotation_matrix(np.radians(a), [0, 0, 1])

SUN = (0.98, 0.62, 0.15); OCEAN = (0.10, 0.30, 0.62); LAND = (0.25, 0.52, 0.22); MOON = (0.72, 0.72, 0.74)

def look_light(pos):
    lp = np.eye(4); lp[:3, 3] = pos
    f = -np.array(pos, float); f /= np.linalg.norm(f)
    r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r); u = np.cross(r, f)
    lp[:3, 0] = r; lp[:3, 1] = u; lp[:3, 2] = -f
    return lp

def render(parts, W=900, H=900, dist=None, yfov=np.pi / 6):
    sc = pyrender.Scene(bg_color=[255, 255, 255, 255], ambient_light=[0.35, 0.35, 0.35])
    for mesh, pose, color, rough in parts:
        mat = pyrender.MetallicRoughnessMaterial(baseColorFactor=list(color) + [1], metallicFactor=0.0, roughnessFactor=rough)
        sc.add(pyrender.Mesh.from_trimesh(mesh, material=mat, smooth=False), pose=pose)
    cp = np.eye(4); cp[:3, 3] = [0, 0, dist]
    sc.add(pyrender.PerspectiveCamera(yfov=yfov), pose=cp)
    for pos, inten in [([200, 250, 400], 4.0), ([-300, 100, 300], 1.8), ([0, -300, 200], 1.0)]:
        sc.add(pyrender.DirectionalLight(intensity=inten), pose=look_light(pos))
    r = pyrender.OffscreenRenderer(W, H)
    col, _ = r.render(sc, flags=pyrender.RenderFlags.RGBA); r.delete()
    return Image.fromarray(col).convert('RGB')

# Modellkoordinaten: z = Polachse. Ansicht: Polachse nach hinten gekippt (flip), damit der Aequator vorne liegt.
flip = Rx(-90)
def halves(top, bot, pose, c_top, c_bot=None, r_top=0.6, r_bot=0.6):
    return [(top, pose, c_top, r_top), (bot, pose @ Rx(180), c_bot or c_top, r_bot)]

pan_sonne = render(halves(load('sonne_oben'), load('sonne_unten'), flip, SUN), dist=150)
# Erde: Nordamerika/Suedamerika nach vorne drehen, Achse 23,44 Grad geneigt
erde_pose = flip @ Rz(170) @ Rx(-23.44)
pe = [(load('erde_oben_ozean'), erde_pose, OCEAN, 0.4), (load('erde_unten_ozean'), erde_pose @ Rx(180), OCEAN, 0.4),
      (load('erde_oben_land'), erde_pose, LAND, 0.7), (load('erde_unten_land'), erde_pose @ Rx(180), LAND, 0.7)]
pan_erde = render(pe, dist=110)
pan_mond = render([(load('mond'), flip @ Rz(0), MOON, 0.8)], dist=34)

PW, PH, TOP, BOT = 900, 760, 110, 150
img = Image.new('RGB', (3 * PW, TOP + PH + BOT), (255, 255, 255))
for i, p in enumerate([pan_sonne, pan_erde, pan_mond]):
    img.paste(p.crop((0, (900 - PH) // 2, PW, (900 - PH) // 2 + PH)), (i * PW, TOP))
d = ImageDraw.Draw(img)
F = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
fnt = ImageFont.truetype(F, 40); fnt3 = ImageFont.truetype(F, 26)
d.text((40, 32), 'Tellurium v2 – Oberflächenmodelle, bereinigt (Erde aus 8K-Karte)', fill=(30, 30, 30), font=fnt)
labels = [('Sonne Ø66 mm', 'Granulation 0,5 mm'),
          ('Erde Ø46 mm', 'Ozean + erhabene Kontinente 0,8 mm'),
          ('Mond Ø13 mm', 'Maria und Krater 0,3 mm')]
for i, (a, b) in enumerate(labels):
    cx = i * PW + PW / 2
    for txt, yy, fn, c in [(a, TOP + PH + 20, fnt, (30, 30, 30)), (b, TOP + PH + 78, fnt3, (80, 80, 80))]:
        d.text((cx - d.textlength(txt, font=fn) / 2, yy), txt, fill=c, font=fn)
os.makedirs('renders', exist_ok=True)
img.save('renders/oberflaechen_bereinigt.png')
print('renders/oberflaechen_bereinigt.png', img.size)
