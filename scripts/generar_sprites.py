"""Genera los sprites de pixel art de la UI (static/sprites/*.svg).

Son bocetos dibujados con código: se pueden reemplazar por arte hecho a mano
conservando los nombres de archivo. Uso: python scripts/generar_sprites.py
"""

from pathlib import Path

class Sp:
    def __init__(s,w,h): s.w,s.h,s.px=w,h,{}
    def r(s,x,y,w,h,c):
        for i in range(x,x+w):
            for j in range(y,y+h):
                if 0<=i<s.w and 0<=j<s.h: s.px[(i,j)]=c
    def p(s,x,y,c): s.r(x,y,1,1,c)
    def circ(s,cx,cy,rad,c):
        for i in range(s.w):
            for j in range(s.h):
                if (i+.5-cx)**2+(j+.5-cy)**2<=rad*rad: s.px[(i,j)]=c
    def svg(s):
        por_color = {}
        for (x, y), c in s.px.items():
            por_color.setdefault(c, []).append((x, y))
        trazos = "".join(
            f'<path fill="{c}" d="' + "".join(f"M{x} {y}h1v1h-1z" for x, y in sorted(pts)) + '"/>'
            for c, pts in por_color.items()
        )
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{s.w}" height="{s.h}" '
            f'viewBox="0 0 {s.w} {s.h}" shape-rendering="crispEdges">{trazos}</svg>'
        )


def frog():
    s=Sp(26,24)
    H,h,Y='#46549f','#2e3878','#f6e34f'
    G,D,L,K='#86a85c','#678a46','#c3d273','#0c0c12'
    # hat: stepped cone leaning right
    rows=[(11,3),(10,5),(9,7),(8,9),(7,11),(6,13)]
    for i,(x,w) in enumerate(rows): s.r(x,i,w,1,H)
    s.r(11,0,2,1,h); s.r(3,6,20,2,h)   # brim
    for x,y in [(12,2),(10,4),(14,4),(9,5),(13,6)]: s.p(x,y,Y)
    s.p(6,6,Y)
    # head
    s.r(3,8,20,6,G); s.r(2,9,22,4,G)
    s.r(3,13,20,1,D)
    s.r(5,8,3,3,G); s.r(18,8,3,3,G)
    s.r(5,9,2,2,K); s.r(19,9,2,2,K)
    s.r(9,12,8,1,D)
    # body
    s.r(5,14,16,7,G); s.r(9,15,8,5,L); s.r(5,20,16,1,D)
    # arms and legs
    s.r(2,15,3,5,G); s.r(21,15,3,5,G)
    s.r(1,20,5,3,G); s.r(20,20,5,3,G); s.r(1,22,5,1,D); s.r(20,22,5,1,D)
    return s
def cat():
    s=Sp(22,22)
    K,E,W,R,P,O='#262338','#14121f','#f4f0e8','#a3202e','#6f1520','#efd9a0'
    # books
    for i,(y,c) in enumerate([(12,R),(15,P),(18,R)]):
        s.r(2+i%2*0,y,18,3,c); s.r(10,y,10,3,O); s.r(10,y+1,10,1,'#d9bd7c')
        s.r(2,y+3,18,1,E)
    # cat body, head
    s.r(5,6,9,7,K); s.r(4,8,2,5,K); s.r(13,9,2,4,K)
    s.r(5,1,9,7,K); s.p(5,0,K); s.p(6,0,K); s.p(12,0,K); s.p(13,0,K); s.p(5,1,K)
    s.r(7,3,2,3,W); s.r(11,3,2,3,W); s.p(8,4,E); s.p(8,5,E); s.p(12,4,E); s.p(12,5,E)
    s.p(10,6,'#d9a0a0')
    # tail
    s.r(2,10,2,4,K); s.r(1,13,2,3,K)
    return s
def orb():
    s=Sp(14,16)
    s.circ(7,7,6,'#6f7fb5'); s.circ(7.6,7.8,5,'#a9b6dd'); s.circ(8.5,8.6,3.4,'#c7d0ee')
    s.r(3,3,3,2,'#ffffff'); s.p(3,5,'#ffffff')
    s.r(3,13,8,3,'#8a4a14'); s.r(2,15,10,1,'#5e300c')
    return s
def potion(body,hi,neck='#9bd7ee',tall=False):
    s=Sp(10,14)
    s.r(3,0,4,1,'#5a9ab8'); s.r(4,1,2,3 if not tall else 6,neck)
    y0=4 if not tall else 7
    s.r(2,y0,6,2,neck); s.r(1,y0+2,8,14-y0-3,neck); s.r(2,y0+3,6,14-y0-4,body)
    s.r(1,13,8,1,'#7fb8d8'); s.p(3,y0+4,hi); s.p(6,y0+6 if y0+6<12 else 11,hi)
    return s
def torch():
    s=Sp(8,18)
    s.r(2,6,4,2,'#6b4a22'); s.r(3,8,2,10,'#4a3015'); s.r(1,6,6,1,'#8a6430'); s.r(3,10,2,1,'#6b4a22'); s.r(3,13,2,1,'#6b4a22')
    return s
def flame():
    s=Sp(8,12)
    s.r(3,0,2,2,'#ffb02e'); s.r(2,2,4,3,'#ffb02e'); s.r(1,5,6,5,'#ff7a1a'); s.r(2,10,4,2,'#ff7a1a')
    s.r(3,4,2,2,'#fff3a0'); s.r(2,7,4,4,'#ffd34d'); s.r(3,8,2,3,'#fff3a0')
    return s
def skull():
    s=Sp(12,12)
    W,K='#e9e1c8','#14101c'
    s.r(2,1,8,7,W); s.r(1,3,10,4,W); s.r(3,8,6,3,W)
    s.r(3,4,2,2,K); s.r(7,4,2,2,K); s.p(6,7,K); s.r(4,9,1,2,K); s.r(7,9,1,2,K)
    return s
def candle():
    s=Sp(6,14)
    s.r(1,5,4,9,'#e9dcb0'); s.r(1,5,1,9,'#cbbd8c'); s.r(2,3,2,2,'#14101c')
    s.r(2,0,2,3,'#ffb02e'); s.p(2,1,'#fff3a0'); s.r(0,13,6,1,'#6b4a22')
    return s


def inkwell():
    """Tintero con pluma: el botón de crédito de la UI."""
    s = Sp(18, 24)
    plumon, sombra, madera = "#efe3c8", "#b9a67f", "#8a6430"
    for y in range(9):  # pluma inclinada hacia la derecha
        x = 14 - y
        s.r(x - 1, y, 4, 1, plumon)
        s.p(x - 1, y, sombra)
        s.p(x + 1, y, madera if y > 1 else plumon)
    s.p(15, 0, "#e2b83a"); s.p(16, 1, "#e2b83a")  # destello dorado en la punta
    s.r(7, 9, 4, 3, "#3a3070"); s.r(6, 9, 6, 1, "#8a6b3a")  # cuello con aro dorado
    s.r(3, 12, 12, 10, "#2a2250"); s.r(2, 14, 14, 6, "#2a2250")
    s.r(3, 12, 12, 1, "#3a3070"); s.r(4, 14, 2, 4, "#6a5ab0"); s.p(4, 13, "#9a8ae0")
    s.r(3, 22, 12, 1, "#14101c"); s.r(2, 21, 1, 1, "#14101c"); s.r(15, 21, 1, 1, "#14101c")
    return s


SPRITES = {
    "sapo": frog(),
    "gato": cat(),
    "bola": orb(),
    "pocion-azul": potion("#4a5aa0", "#8aa0e0"),
    "pocion-verde": potion("#6a9a5a", "#b0d890", tall=True),
    "pocion-rosa": potion("#a03a7a", "#e08ac0"),
    "tintero": inkwell(),
    "antorcha": torch(),
    "llama": flame(),
    "calavera": skull(),
    "vela": candle(),
}

if __name__ == "__main__":
    carpeta = Path(__file__).resolve().parent.parent / "static" / "sprites"
    carpeta.mkdir(parents=True, exist_ok=True)
    for nombre, sprite in SPRITES.items():
        (carpeta / f"{nombre}.svg").write_text(sprite.svg(), encoding="utf-8")
