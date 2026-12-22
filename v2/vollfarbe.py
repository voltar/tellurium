# Erzeugt Sonne/Erde/Mond: AMS-Teile, Mal-Varianten, Vollfarb-Modelle (OBJ/MTL/PNG + 3MF)
import numpy as np, manifold3d as m3, trimesh, os, zipfile
from PIL import Image, ImageFilter
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.spatial import cKDTree
os.makedirs('stl',exist_ok=True)
D_SUN,D_EARTH,D_MOON=66,46,13; D_ROD,D_ES,D_MR=6,3,2
def img(f,s=None):
    a=np.asarray(Image.open('tex/'+f).convert('RGB'),float)/255; return a
def gray(a): return a@[0.3,0.59,0.11]
def sampler(H):  # H: 2D Feld equirect (Zeile 0 = Nordpol, Spalte 0 = -180°)
    h,w=H.shape
    def f(lat,lon):
        y=(90-lat)/180*(h-1); x=((lon+180)%360)/360*w
        return map_coordinates(np.pad(H,((0,0),(0,1)),mode='wrap'),[y,x],order=1)
    return f
# Reliefkarten (0..1)
E_=img('earth.jpg')
# Landmaske aus der Farbe: Land ist nicht blau ((R+G)/2 > 0,9*B).
# Die 8K-Karte (8192x4096) zeigt in der Arktis helles Meereis mit leichtem Blaustich.
# Helle Flaechen mit Blaustich (Blau - (R+G)/2 > 0,02, Helligkeit > 0,6) gelten darum als Meer,
# sonst wuerde das Meereis als Kontinent erhaben gedruckt. Eis auf Land (Groenland, Antarktis) ist farbneutral und bleibt Land.
land=((E_[...,0]+E_[...,1])/2 > E_[...,2]*0.9)
hell=E_.mean(2); blaustich=E_[...,2]-(E_[...,0]+E_[...,1])/2
land=(land & ~((hell>0.6)&(blaustich>0.02))).astype(float)
# Glaettung in Bildpunkten, an die Kartenbreite angepasst (1,5 px bei 2048 px Breite)
land=gaussian_filter(land,1.5*E_.shape[1]/2048); land=np.clip((land-0.3)/0.4,0,1)
S_=gray(img('sun.jpg')); sunr=S_-gaussian_filter(S_,12); sunr=(sunr-sunr.min())/(np.ptp(sunr))
Mo=gray(img('moon.jpg')); moonr=gaussian_filter(Mo,1.2); moonr=(moonr-moonr.min())/np.ptp(moonr)
R={'erde':sampler(land),'sonne':sampler(sunr),'mond':sampler(moonr)}
def sphere(d,relief,amp,n=360,base=0.0):
    r=d/2; lats=np.linspace(90,-90,n//2+1)[1:-1]; lons=np.linspace(-180,180,n,endpoint=False)
    LA,LO=np.meshgrid(lats,lons,indexing='ij')
    h=relief(LA.ravel(),LO.ravel()) if relief else 0*LA.ravel()
    rr=r+base+amp*(h-(0 if relief is R['erde'] else 0.5)) if relief else r+0*h
    la,lo=np.radians(LA.ravel()),np.radians(LO.ravel())
    V=np.c_[rr*np.cos(la)*np.cos(lo),rr*np.cos(la)*np.sin(lo),rr*np.sin(la)]
    V=np.vstack([V,[0,0,r+base],[0,0,-r-base]]); N=len(V)-2; iN,iS=N,N+1
    nr,nc=len(lats),n; F=[]
    idx=lambda i,j:i*nc+j%nc
    for j in range(nc): F.append([iN,idx(0,j),idx(0,j+1)]); F.append([iS,idx(nr-1,j+1),idx(nr-1,j)])
    for i in range(nr-1):
        for j in range(nc):
            a,b,c,dd=idx(i,j),idx(i,j+1),idx(i+1,j),idx(i+1,j+1)
            F+= [[a,c,b],[b,c,dd]]
    t=trimesh.Trimesh(V,np.array(F),process=False)
    if t.volume<0: t.invert()
    return m3.Manifold(m3.Mesh(vert_properties=np.asarray(t.vertices,np.float32),tri_verts=np.asarray(t.faces,np.uint32)))
def cyl(d,h,z0=0,fn=48): return m3.Manifold.cylinder(h,d/2,d/2,fn).translate([0,0,z0])
# ---------- Bereinigung ----------
# manifold3d liefert gelegentlich fast deckungsgleiche Punkte (Abstand < 1e-4 mm), z. B. an
# Bohrungsraendern und an den Kuestenlinien der Landschale. Beim Speichern (STL: float32,
# OBJ/3MF: 4 Nachkommastellen) fallen diese Punkte zusammen; es entstehen Dreiecke mit
# doppeltem Eckpunkt (Flaeche 0) und Kanten, an denen mehr als zwei Flaechen haengen.
# Darum: solche Punkte verschmelzen (Toleranz 1e-4 mm, weit unter jedem echten Punktabstand)
# und entartete Dreiecke entfernen.
WELD_TOL = 1e-4
def _weld_labels(V, tol):
    n = len(V); parent = np.arange(n)
    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a
    for a, b in cKDTree(V).query_pairs(tol):
        ra, rb = find(a), find(b)
        if ra != rb: parent[max(ra, rb)] = min(ra, rb)
    lab = np.array([find(i) for i in range(n)])
    return np.unique(lab, return_inverse=True)[1].ravel()
def clean(V, F, tol=WELD_TOL):
    V = np.asarray(V, np.float64); F = np.asarray(F, np.int64)
    lab = _weld_labels(V, tol)
    first = np.full(lab.max()+1, -1, np.int64)
    for i in range(len(V)-1, -1, -1): first[lab[i]] = i      # erster Punkt je Gruppe bleibt
    P = V[first]; G = lab[F]
    for _ in range(10):
        ok = np.array([len(set(f)) == 3 for f in G], bool)
        if ok.all():
            ok = trimesh.Trimesh(P, G, process=False).area_faces > 1e-10
            if ok.all(): break
        G = G[ok]
    used = np.unique(G); remap = -np.ones(len(P), np.int64); remap[used] = np.arange(len(used))
    return trimesh.Trimesh(P[used], remap[G], process=False)

def tomesh(M):
    g=M.to_mesh(); return clean(g.vert_properties[:,:3], g.tri_verts)
def save(M,name):
    t=tomesh(M); t.export(f'stl/{name}.stl'); print(name,t.is_watertight,np.round(t.extents,1))
BIG=200
def top(M): return M ^ m3.Manifold.cube([BIG,BIG,BIG]).translate([-BIG/2,-BIG/2,0])
def bot(M): return (M ^ m3.Manifold.cube([BIG,BIG,BIG]).translate([-BIG/2,-BIG/2,-BIG])).rotate([180,0,0])
def pins(M,d,z=0): # Passstift-Loecher Ø2,2 x3 in Schnittebene
    return M - m3.Manifold.cylinder(6,1.1,1.1,16).translate([d*0.3,0,-3]) - m3.Manifold.cylinder(6,1.1,1.1,16).translate([-d*0.3,0,-3])
def ch_pin(lat=47.0,lon=8.0,d=1.3,depth=6,r=23):
    v=np.array([np.cos(np.radians(lat))*np.cos(np.radians(lon)),np.cos(np.radians(lat))*np.sin(np.radians(lon)),np.sin(np.radians(lat))])
    c=m3.Manifold.cylinder(depth+3,d/2,d/2,16).translate([0,0,-depth])
    # Richtung z -> v
    th=np.degrees(np.arccos(v[2])); ph=np.degrees(np.arctan2(v[1],v[0]))
    return c.rotate([0,th,0]).rotate([0,0,ph]).translate(list(v*(r+1.5)))
def holes(kind,d):
    if kind=='sonne': return cyl(D_ROD+0.1,d*0.75,-d/2-1)
    if kind=='erde': return cyl(D_ES+0.1,d*0.6,-d/2-1)+ch_pin(r=d/2)
    if kind=='mond': return cyl(D_MR+0.05,d*0.5,-d/2-1,24)
DS={'sonne':D_SUN,'erde':D_EARTH,'mond':D_MOON}

NFC=300; HOLLOW={'sonne':2.8,'erde':2.5}; BOSS={'sonne':14,'erde':9}; VOL={}
def ch_boss():  # massiver Zapfen um das Schweiz-Pin-Loch
    v=np.array([np.cos(np.radians(47))*np.cos(np.radians(8)),np.cos(np.radians(47))*np.sin(np.radians(8)),np.sin(np.radians(47))])
    c=m3.Manifold.cylinder(10,2.5,2.5,24).translate([0,0,-10])
    th=np.degrees(np.arccos(v[2])); ph=np.degrees(np.arctan2(v[1],v[0]))
    return c.rotate([0,th,0]).rotate([0,0,ph]).translate(list(v*D_EARTH/2))
# ---------- 3) Vollfarbe: ganze Kugeln, OBJ+MTL+PNG und 3MF ----------
os.makedirs('vollfarbe',exist_ok=True)
for k,tx,amp in [('sonne','sun.jpg',0.3),('erde','earth.jpg',0.4),('mond','moon.jpg',0.2)]:
    d=DS[k]; M=sphere(d,R[k],amp,n=NFC)
    v0=M.volume()/1000
    if k in HOLLOW:
        w=HOLLOW[k]; inner=m3.Manifold.sphere(d/2-w,120)
        boss=cyl(BOSS[k],d/2,-d/2)                      # massive Nabe um die Bohrung (unten bis Mitte)
        if k=='erde': boss=boss+ch_boss()
        M=M-(inner-boss)
        # Fluchtloecher fuer Stuetzmaterial: Bohrung unten (durch Nabe) + Ø5 oben
        M=M-cyl(5,w+3,d/2-w-1)
        if k=='sonne': M=M-cyl(D_ROD+0.1,d/2+2,-d/2-1)  # Stab-Bohrung bis in den Hohlraum = 2. Fluchtloch
    M=M-holes(k,d); t=tomesh(M)
    VOL[k]=(v0,M.volume()/1000,t.is_watertight)
    V=t.vertices; Fc=t.faces; rr=np.linalg.norm(V,axis=1)
    lat=np.degrees(np.arcsin(np.clip(V[:,2]/np.maximum(rr,1e-9),-1,1))); lon=np.degrees(np.arctan2(V[:,1],V[:,0]))
    u=(lon+180)/360; v=(lat+90)/180
    U=u[Fc]; # Naht-Korrektur pro Dreieck
    fix=(U.max(1)-U.min(1))>0.5; U[fix]=np.where(U[fix]<0.5,U[fix]+1,U[fix])
    VV=v[Fc]
    im=Image.open('tex/'+tx).convert('RGB'); im.save(f'vollfarbe/{k}.png')
    with open(f'vollfarbe/{k}.mtl','w') as f: f.write(f'newmtl {k}\nKd 1 1 1\nmap_Kd {k}.png\n')
    with open(f'vollfarbe/{k}.obj','w') as f:
        f.write(f'# {k} Ø{d} mm, Einheit mm\nmtllib {k}.mtl\nusemtl {k}\n')
        f.writelines(f'v {a:.4f} {b:.4f} {c:.4f}\n' for a,b,c in V)
        f.writelines(f'vt {a:.5f} {b:.5f}\n' for a,b in zip(U.ravel(),VV.ravel()))
        for i,fc in enumerate(Fc): f.write(f'f {fc[0]+1}/{3*i+1} {fc[1]+1}/{3*i+2} {fc[2]+1}/{3*i+3}\n')
    # 3MF mit Farbe je Dreieck (aus Textur abgetastet; 3MF Core colorgroup, von allen Diensten lesbar)
    A=np.asarray(im,float); h,w,_=A.shape
    uc=(U.mean(1)%1)*(w-1); vc=(1-VV.mean(1))*(h-1)
    C=A[vc.astype(int),uc.astype(int)].astype(int)
    q=(C//8)*8+4; q=np.clip(q,0,255); keys,inv=np.unique(q,axis=0,return_inverse=True); inv=inv.ravel()
    x=['<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="de-DE" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:m="http://schemas.microsoft.com/3dmanufacturing/material/2015/02">\n<resources>\n<m:colorgroup id="1">']
    x+= [f'<m:color color="#{r:02X}{g:02X}{b:02X}"/>' for r,g,b in keys]
    x.append('</m:colorgroup>\n<object id="2" type="model" pid="1" pindex="0"><mesh><vertices>')
    x+= [f'<vertex x="{a:.4f}" y="{b:.4f}" z="{c:.4f}"/>' for a,b,c in V]
    x.append('</vertices><triangles>')
    x+= [f'<triangle v1="{a}" v2="{b}" v3="{c}" pid="1" p1="{i}"/>' for (a,b,c),i in zip(Fc,inv)]
    x.append('</triangles></mesh></object>\n</resources>\n<build><item objectid="2"/></build>\n</model>\n')
    with zipfile.ZipFile(f'vollfarbe/{k}.3mf','w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml','<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        z.writestr('_rels/.rels','<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        z.writestr('3D/3dmodel.model',''.join(x))
    print(k,'vollfarbe',len(Fc),t.is_watertight)

for k,(a,b,w) in VOL.items(): print(f"{k}: {a:.1f} -> {b:.1f} cm3 watertight={w}")
