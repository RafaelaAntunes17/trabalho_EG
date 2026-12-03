"""
Gera solar.xml e solar.mlib (projeto Nau) do sistema solar.

Materia usada (VTR ate a aula 3):
  - aula 2: iluminacao difusa + especular por pixel nos shaders
  - aula 3: texturas (cor, mapa especular, luzes noturnas, nuvens)
A "sombra" e o sombreamento: o lado virado para o Sol fica iluminado e o
outro fica escuro (na Terra aparecem as luzes das cidades no lado da noite).

O Nau nao suporta grupos aninhados (planeta -> lua), por isso o script
compoe as transformacoes de cada corpo com as do pai e escreve, para cada
geometria, a transformacao final no mundo (TRANSLATE, ROTATE, SCALE).
Convencao igual ao XML original:
    rotate(angulo, 0,1,0) -> translate(dist, 0, 0) -> scale(s)
e os filhos herdam a transformacao completa do pai (incluindo a escala).

Texturas: em textures/. Se um ficheiro nao existir, o corpo usa a cor
solida (o projeto abre na mesma). Depois de mudar algo: python gen_solar.py
"""

import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
TEX_DIR = "textures"

# ---------------------------------------------------------------------------
# Dados (iguais ao XML de referencia + texturas)
# ---------------------------------------------------------------------------
# (nome, angulo_orbita_graus, distancia, escala, cor_rgb_0_255, textura, filhos)

GREY = (118, 118, 118)
MOON_TEX = "moonmap1k.jpg"


def moon(name, angle, dist, scale):
    return (name, angle, dist, scale, GREY, MOON_TEX, [])


BODIES = [
    ("Mercury", 305.3218525082145, 4.0, 0.040661666666666665, (255, 99, 71), "mercurymap.jpg", []),
    ("Venus", 87.90222948994462, 5.0, 0.10086333333333333, (255, 165, 0), "venusmap.jpg", []),
    ("Earth", 111.19522558193873, 5.5, 0.10618333333333334, (65, 105, 225), "EARTH", [
        moon("Moon", 224.6596062950358, 1.8561244306358335, 0.27272013812588286),
    ]),
    ("Mars", 339.10996509822735, 7.0, 0.05649166666666667, (178, 34, 34), "mars_1k_color.jpg", []),
    ("Jupiter", 249.94885435463397, 16.0, 1.1651833333333332, (139, 69, 19), "jupitermap.jpg", [
        moon("Io", 25.62872866521927, 2.42618841644405, 0.026055985467236916),
        moon("Europa", 122.7575744136509, 2.4507122058331294, 0.02232552817153238),
        moon("Ganymede", 174.36870853969572, 2.203163709419606, 0.037636423452675545),
        moon("Callisto", 16.55716585967411, 2.29300261728286, 0.03447669179385219),
    ]),
    ("Saturn", 172.93591409259085, 27.0, 0.9705333333333334, (160, 82, 45), "saturnmap.jpg", [
        moon("Mimas", 81.92688148428503, 1.6461094570138701, 0.0034036268718230524),
        moon("Enceladus", 137.22232201700086, 2.3967215946805798, 0.004329234784997939),
        moon("Tethys", 334.9063897759599, 2.243147517436417, 0.009153043000412144),
        moon("Dione", 348.09756374335274, 2.3687794587040223, 0.0096458991619728),
        moon("Rhea", 53.50154120337917, 1.7074362297578694, 0.013125085863442779),
        moon("Titan", 334.02299011187847, 1.6171075284608516, 0.044215036406099736),
        moon("Hyperion", 134.00330039881024, 2.3620451716042163, 0.0023183129550762467),
        moon("Iapetus", 73.15723165943433, 2.220574358222307, 0.012632229701882127),
        moon("Phoebe", 101.64486348783178, 1.7784267081925158, 0.0018288913312268168),
    ]),
    ("Uranus", 329.0063551235143, 52.0, 0.4227, (95, 158, 160), "uranusmap.jpg", [
        moon("Ariel", 344.829676436345, 1.5144415941825085, 0.022825486948978787),
        moon("Umbriel", 355.10337252346943, 2.298707975025892, 0.023054175538206767),
        moon("Titania", 348.9905402653366, 2.2494938273384943, 0.031105591041715952),
        moon("Oberon", 279.7097429644062, 2.4687879140110236, 0.030021291696238465),
        moon("Miranda", 28.03836553918435, 2.008602505336893, 0.009297374024130589),
    ]),
    ("Neptune", 102.53838305353246, 79.0, 0.4110333333333333, (0, 0, 205), "neptunemap.jpg", [
        moon("Triton", 86.24006398992839, 1.5809853219613137, 0.054877949882410196),
        moon("Nereid", 323.7118832395745, 2.190296694415417, 0.006893196010055958),
        moon("Naiad", 215.06055109438935, 1.8989268329673779, 0.0013380909901873328),
        moon("Thalassa", 293.04896590290446, 2.4620301852509465, 0.0016624766847782013),
        moon("Despina", 153.84239747072144, 2.3192554379592587, 0.003041115886789393),
        moon("Galatea", 194.85131840007884, 1.7927668316112229, 0.003568242640499554),
        moon("Larissa", 47.82639095180558, 1.5064768729139293, 0.003933176546914281),
        moon("Proteus", 70.7521139808317, 2.3250981109631375, 0.0085151244830103),
    ]),
    # Nao estava no XML original; acrescentado porque ha textura (plutomap1k.jpg).
    # Escala = Terra x 0.186 (raio real de Plutao relativo a Terra).
    ("Pluto", 200.0, 95.0, 0.0197, (205, 186, 160), "plutomap1k.jpg", []),
]

SUN_SCALE = 3.0
SUN_COLOR = (253, 184, 19)
SUN_TEX = "sunmap.jpg"

EARTH_TEX = {  # mesmas texturas da aula 3
    "texDay": "earthDay.jpg",
    "texSpec": "earthSpec.jpg",
    "texNight": "earthLights.jpg",
    "texClouds": "earthClouds.jpg",
}

# Aneis: esfera achatada (disco). O fragment shader le a textura em tira
# (x = raio) e recorta o centro. inner/outer em raios do planeta.
RINGS = {
    "Saturn": dict(name="SaturnRings", material="saturnRing", shader="ringSaturn",
                   tex="saturnringcolor.jpg", inner=1.2, outer=1.8, tilt=35.0,
                   color=(171, 96, 74)),
    "Uranus": dict(name="UranusRings", material="uranusRing", shader="ringUranus",
                   tex="uranus_ring.png", inner=1.6, outer=2.0, tilt=82.0,
                   color=(150, 170, 180)),
}
RING_THICKNESS = 0.01

SPHERE_SLICES = 48
SPHERE_STACKS = 48

# ---------------------------------------------------------------------------
# Composicao de transformacoes (so rotacoes em Y + escala uniforme)
# ---------------------------------------------------------------------------


class Frame:
    def __init__(self, pos=(0.0, 0.0, 0.0), rot_y=0.0, scale=1.0):
        self.pos, self.rot_y, self.scale = pos, rot_y, scale

    def child(self, angle, dist, scale):
        rot = self.rot_y + angle
        r = math.radians(rot)
        d = dist * self.scale              # a translacao do filho e afetada pela escala do pai
        x = self.pos[0] + d * math.cos(r)  # R_y(t) * (d,0,0) = (d cos t, 0, -d sin t)
        z = self.pos[2] - d * math.sin(r)
        return Frame((x, self.pos[1], z), rot, self.scale * scale)


def quat_from_axis(axis, deg):
    h = math.radians(deg) / 2.0
    s = math.sin(h)
    return (math.cos(h), axis[0] * s, axis[1] * s, axis[2] * s)


def quat_mul(a, b):
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (aw * bw - ax * bx - ay * by - az * bz,
            aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw)


def quat_axis_angle(q):
    w = max(-1.0, min(1.0, q[0]))
    s = math.sqrt(max(0.0, 1.0 - w * w))
    if s < 1e-9:
        return (0.0, 1.0, 0.0), 0.0
    return (q[1] / s, q[2] / s, q[3] / s), 2.0 * math.degrees(math.acos(w))


# ---------------------------------------------------------------------------
# XML
# ---------------------------------------------------------------------------

def f(v):
    return f"{v:.6f}".rstrip("0").rstrip(".") if abs(v) > 1e-9 else "0"


def has_tex(name):
    return os.path.isfile(os.path.join(HERE, TEX_DIR, name))


def is_grey(name):
    """True se o JPEG tiver um so canal (tons de cinzento)."""
    path = os.path.join(HERE, TEX_DIR, name)
    if not name.lower().endswith((".jpg", ".jpeg")) or not os.path.isfile(path):
        return False
    with open(path, "rb") as fh:
        data = fh.read()
    # procura o marcador SOF (FFC0..FFC2) e le o numero de componentes
    i = 2
    while i < len(data) - 9:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2):
            return data[i + 9] == 1
        seg_len = int.from_bytes(data[i + 2:i + 4], "big")
        i += 2 + seg_len
    return False


def geometry(name, material, pos, axis, angle, scale, slices, stacks):
    i = " " * 16
    return (
        f'{i}<geometry name="{name}" type="SPHERE" material="{material}" '
        f'SLICES="{slices}" STACKS="{stacks}">\n'
        f'{i}    <TRANSLATE x="{f(pos[0])}" y="{f(pos[1])}" z="{f(pos[2])}" />\n'
        f'{i}    <ROTATE x="{f(axis[0])}" y="{f(axis[1])}" z="{f(axis[2])}" w="{f(angle)}" />\n'
        f'{i}    <SCALE x="{f(scale[0])}" y="{f(scale[1])}" z="{f(scale[2])}" />\n'
        f'{i}</geometry>\n'
    )


def sphere(name, material, fr):
    s = fr.scale
    return geometry(name, material, fr.pos, (0, 1, 0), fr.rot_y % 360.0, (s, s, s),
                    SPHERE_SLICES, SPHERE_STACKS)


def ring(cfg, planet):
    q = quat_mul(quat_from_axis((0, 1, 0), planet.rot_y), quat_from_axis((1, 0, 0), cfg["tilt"]))
    axis, angle = quat_axis_angle(q)
    r = cfg["outer"] * planet.scale
    t = RING_THICKNESS * planet.scale
    return geometry(cfg["name"], cfg["material"], planet.pos, axis, angle, (r, t, r), 128, 4)


# ---------------------------------------------------------------------------
# Materiais
# ---------------------------------------------------------------------------
# material -> dict(kind, color, textures{uniform: ficheiro}, [shader])
#   kind: "sun" | "planet" | "earth" | "ring" | "color" (sem textura)

def build():
    geoms = []
    mats = {}

    def add_material(name, kind, color, textures=None, shader=None):
        if textures and not all(has_tex(t) for t in textures.values()):
            missing = [t for t in textures.values() if not has_tex(t)]
            print(f"  aviso: {name} sem textura ({', '.join(missing)}), usa cor solida")
            kind, textures, shader = ("sunColor" if kind == "sun" else "color"), None, None
        mats.setdefault(name, dict(kind=kind, color=color, textures=textures or {}, shader=shader))

    add_material("sun", "sun", SUN_COLOR, {"texUnit": SUN_TEX})
    geoms.append(sphere("Sun", "sun", Frame(scale=SUN_SCALE)))

    def visit(body, parent):
        name, angle, dist, scale, color, tex, children = body
        fr = parent.child(angle, dist, scale)
        if tex == "EARTH":
            mat = "earth"
            add_material(mat, "earth", color, EARTH_TEX)
        else:
            mat = "moon" if tex == MOON_TEX else name.lower()
            # texturas de 1 canal (cinzento) chegam ao shader so no canal vermelho
            kind = "planetGrey" if is_grey(tex) else "planet"
            add_material(mat, kind, color, {"texUnit": tex})
        geoms.append(sphere(name, mat, fr))

        if name in RINGS:
            cfg = RINGS[name]
            add_material(cfg["material"], "ring", cfg["color"], {"texUnit": cfg["tex"]}, cfg["shader"])
            geoms.append(ring(cfg, fr))

        for c in children:
            visit(c, fr)

    for b in BODIES:
        visit(b, Frame())

    with open(os.path.join(HERE, "solar.xml"), "w", encoding="utf-8") as fh:
        fh.write(project_xml(geoms, mats))
    with open(os.path.join(HERE, "solar.mlib"), "w", encoding="utf-8") as fh:
        fh.write(mlib_xml(mats))
    print(f"solar.xml: {len(geoms)} geometrias | solar.mlib: {len(mats)} materiais")


def project_xml(geoms, mats):
    maps = "".join(
        f'                    <map fromMaterial="{m}" toLibrary="solar" toMaterial="{m}" />\n'
        for m in mats)
    return f"""<?xml version="1.0" ?>
<!-- Gerado por gen_solar.py: edita o script em vez deste ficheiro. -->
<project name="SistemaSolar" width="1080" height="720">
    <assets>
        <scenes>
            <scene name="Solar">
{"".join(geoms)}            </scene>
        </scenes>

        <viewports>
            <viewport name="MainViewport">
                <CLEAR_COLOR r="0.0" g="0.0" b="0.0" />
            </viewport>
        </viewports>

        <cameras>
            <camera name="MainCamera">
                <viewport name="MainViewport" />
                <projection TYPE="PERSPECTIVE" FOV="60.0" NEAR="0.05" FAR="1000.0" />
                <POSITION x="10" y="10" z="10" />
                <LOOK_AT_POINT x="0" y="0" z="0" />
                <UP x="0" y="1" z="0" />
            </camera>
        </cameras>

        <materialLibs>
            <materialLib filename="solar.mlib" />
        </materialLibs>
    </assets>

    <pipelines>
        <pipeline name="solar" default="true">
            <pass class="default" name="pass1">
                <scenes>
                    <scene name="Solar" />
                </scenes>
                <camera name="MainCamera" />
                <viewport name="MainViewport" />
                <materialMaps>
{maps}                </materialMaps>
            </pass>
        </pipeline>
    </pipelines>
</project>
"""


MATRICES = [
    ("m_pvm", "PROJECTION_VIEW_MODEL"),
    ("m_viewModel", "VIEW_MODEL"),
    ("m_view", "VIEW"),
    ("m_normal", "NORMAL"),
]

SHADERS = {
    # nome: (vertex, fragment)
    "sun": ("shaders/texture.vert", "shaders/sun.frag"),
    "sunColor": ("shaders/texture.vert", "shaders/sunColor.frag"),
    "planet": ("shaders/texture.vert", "shaders/planet.frag"),
    "planetGrey": ("shaders/texture.vert", "shaders/planetGrey.frag"),
    "earth": ("shaders/texture.vert", "shaders/earth.frag"),
    "color": ("shaders/texture.vert", "shaders/color.frag"),
}
RING_SHADERS = {  # o ficheiro de configuracao (raio interior, alpha) vem antes de ring.frag
    "ringSaturn": ("shaders/texture.vert", ["shaders/ringSaturn.glsl", "shaders/ring.frag"]),
    "ringUranus": ("shaders/texture.vert", ["shaders/ringUranus.glsl", "shaders/ring.frag"]),
}


def mlib_xml(mats):
    def rgba(c):
        return f'r="{c[0] / 255:.4f}" g="{c[1] / 255:.4f}" b="{c[2] / 255:.4f}" a="1.0"'

    textures = {}
    for m in mats.values():
        for tex in m["textures"].values():
            textures[tex] = os.path.splitext(tex)[0]

    used = {m["shader"] or m["kind"] for m in mats.values()}

    shaders = ""
    for name in sorted(used):
        if name in RING_SHADERS:
            vs, ps_files = RING_SHADERS[name]
            ps = "".join(f'                <file name="{p}" />\n' for p in ps_files)
            shaders += (f'        <shader name="{name}">\n'
                        f'            <vs>\n                <file name="{vs}" />\n            </vs>\n'
                        f'            <ps>\n{ps}            </ps>\n'
                        f'        </shader>\n')
        else:
            vs, ps = SHADERS[name]
            shaders += f'        <shader name="{name}" vs="{vs}" ps="{ps}" />\n'

    out = []
    for name, m in mats.items():
        shader = m["shader"] or m["kind"]
        values = "".join(
            f'                    <valueof uniform="{u}" type="RENDERER" component="{c}" />\n'
            for u, c in MATRICES)
        values += '                    <valueof uniform="diffuse" type="COLOR" component="DIFFUSE" />\n'
        tex_units = ""
        for unit, (uniform, tex) in enumerate(m["textures"].items()):
            values += (f'                    <valueof uniform="{uniform}" type="TEXTURE_BINDING" '
                       f'context="CURRENT" component="UNIT" id="{unit}" />\n')
            tex_units += f'                <texture name="{textures[tex]}" UNIT="{unit}" />\n'
        tex_block = f'            <textures>\n{tex_units}            </textures>\n' if tex_units else ""
        out.append(
            f'        <material name="{name}">\n'
            f'            <color>\n'
            f'                <DIFFUSE {rgba(m["color"])} />\n'
            f'            </color>\n'
            f'            <shader name="{shader}">\n'
            f'                <values>\n{values}                </values>\n'
            f'            </shader>\n'
            f'{tex_block}'
            f'        </material>\n')

    tex_decl = "".join(
        f'        <texture name="{n}" filename="{TEX_DIR}/{fname}" mipmap="true" />\n'
        for fname, n in textures.items())

    return f"""<?xml version="1.0" ?>
<!-- Gerado por gen_solar.py: edita o script em vez deste ficheiro. -->
<materialLib name="solar">
    <textures>
{tex_decl}    </textures>

    <shaders>
{shaders}    </shaders>

    <materials>
{"".join(out)}    </materials>
</materialLib>
"""


if __name__ == "__main__":
    build()
