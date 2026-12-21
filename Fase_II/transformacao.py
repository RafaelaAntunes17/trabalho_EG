#!/usr/bin/python3
"""Tarefa 3: traduz um programa Caravela para um projeto Nau.

    1. extrair_ir               AST -> representação intermédia
    2. transformar              decompõe as matrizes e escolhe os shaders
    3. gerar_xml, gerar_mlib    representação intermédia -> XML do Nau
"""

import argparse
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

from lark import Token

from analise import analisar, cenas, ficheiros, tabela_cenas
from cfg import parser, validar
from desenrolar import Desenrolar
from diagnostico import analyze
from matrizes import decompor, escala, mul, rotacao, translacao
from shaders import SHININESS, UNIFORM, fragmento

PASTA = Path(__file__).resolve().parent
BASE = PASTA / "nau_base"

CORES = {"white": (1, 1, 1), "black": (0, 0, 0), "red": (1, 0, 0), "green": (0, 1, 0),
         "blue": (0, 0, 1), "yellow": (1, 1, 0), "grey": (0.5, 0.5, 0.5)}

TIPOS = {"texture_decl": "textura", "material_decl": "material", "scene_decl": "cena",
         "camera_decl": "câmara", "light_decl": "luz"}


# ---------- Passo 1: da AST à representação intermédia ----------

@dataclass
class ProjetoIR:
    nome: str
    titulo: str
    cenas: dict
    materiais: dict
    texturas: dict
    cameras: dict
    luzes: dict
    fundo: tuple
    passes: list
    omitidos: list
    avisos: list = field(default_factory=list)
    shaders: dict = field(default_factory=dict)      # nome -> texto
    shader_de: dict = field(default_factory=dict)    # material -> nome do shader


class Compilador(Desenrolar):
    """Desenrola o programa e guarda o que vai para o Nau."""

    def __init__(self, tree, valores=None):
        super().__init__(tree, valores)
        self.matrizes = [translacao((0, 0, 0))]    # a última é a do template em que estamos
        self.cenas = {}
        self.passes_nau = []

    # transformações: cada regra devolve uma matriz

    def translate(self, t):
        return translacao(self.visit(t.children[0]))

    def scale(self, t):
        return escala(self.visit(t.children[0]))

    def rotate(self, t):
        graus, eixo = self.visit_children(t)
        return rotacao(graus, eixo)

    def transform(self, t):
        return self.visit(t.children[0])

    def object_body(self, t):
        m = self.matrizes[-1]
        for c in t.children:
            m = mul(m, self.visit(c))
        return m

    # cenas

    def scene_decl(self, t):
        self.cenas[str(t.children[0])] = []
        super().scene_decl(t)

    def scene_source(self, t):
        self.cenas[self.cena] = self.visit(t.children[0])

    def model(self, t):
        ficheiro, *opcoes = t.children
        return ("modelo", str(ficheiro)[1:-1], [str(o.children[0]).upper() for o in opcoes])

    def grid(self, t):
        length, divisions = self.visit_children(t)
        return ("grid", length, divisions)

    def object(self, t):
        shape, nome, *material, body = t.children
        self.cenas[self.cena].append({
            "nome": "_".join([*self.caminho, str(nome)]),
            "forma": str(shape.children[0]).upper(),
            "material": self.nome(str(material[0])) if material else None,
            "matriz": self.visit(body),
        })

    def template_call(self, t):
        self.matrizes.append(self.visit(t.children[-1]))
        super().template_call(t)
        self.matrizes.pop()

    # materiais, câmaras e luzes: cada propriedade devolve um dicionário

    def propriedade(self, t):
        return {t.data: self.visit(t.children[0])}

    diffuse = shininess = levels = propriedade
    position = look_at = direction = near = far = fov = propriedade

    def juntar(self, t):
        props = {}
        for c in t.children:
            if not isinstance(c, Token):
                props.update(self.visit(c))
        return props

    mat_item = lighting_param = lighting_params = mat_lighting = juntar
    camera_prop = camera_decl = light_prop = light_decl = juntar

    def light_color(self, t):
        return {"color": self.visit(t.children[0])}

    def lighting_mode(self, t):
        return {"modo": str(t.children[0])}

    def layer(self, t):
        papel = str(t.children[0].children[0])
        return {"camada": (papel, *self.visit(t.children[1]))}

    def layer_source(self, t):
        c = t.children[0]
        return (str(c), None) if isinstance(c, Token) else (None, self.visit(c))

    def noise(self, t):
        return self.visit(t.children[0]) if t.children else 0.0001

    def color_val(self, t):
        cor = self.filho(t)
        return CORES.get(cor, cor)

    def material_decl(self, t):
        material = {"diffuse": (0.8, 0.8, 0.8), "modo": "per_vertex", "camadas": []}
        for item in t.children[1:]:
            props = self.visit(item)
            if "camada" in props:
                material["camadas"].append(props["camada"])
            else:
                material.update(props)
        return material

    # passes

    def pass_decl(self, t):
        self.passe = {"nome": str(t.children[0]), "cenas": [], "camera": None, "luzes": [],
                      "lighting": None, "material": None}
        self.passes_nau.append(self.passe)
        super().pass_decl(t)

    def draw(self, t):
        self.passe["cenas"] += self.visit(t.children[0])
        super().draw(t)

    def pass_camera(self, t):
        self.passe["camera"] = str(t.children[0])

    def pass_lights(self, t):
        self.passe["luzes"] += self.visit(t.children[0])

    def pass_lighting(self, t):
        self.passe["lighting"] = self.juntar(t)

    def pass_material(self, t):
        self.passe["material"] = str(t.children[0])


def nomes_unicos(geometrias):
    """lua, lua, lua -> lua_1, lua_2, lua_3"""
    nomes = [g["nome"] for g in geometrias]
    contador = {}
    for g in geometrias:
        nome = g["nome"]
        contador[nome] = contador.get(nome, 0) + 1
        if nomes.count(nome) > 1:
            g["nome"] = f"{nome}_{contador[nome]}"


def materiais_da_cena(conteudo):
    """Os materiais dos objetos de uma cena (um modelo já traz os seus)."""
    if isinstance(conteudo, tuple):
        return []
    return [g["material"] for g in conteudo if g["material"]]


def extrair_ir(source, valores=None, nome="caravela"):
    validar(source)
    tree = parser.parse(source)
    prog = Compilador(tree, valores).correr()
    for conteudo in prog.cenas.values():
        if isinstance(conteudo, list):
            nomes_unicos(conteudo)

    # só interessa o que os passes usam
    passes = prog.passes_nau
    nomes = []
    for p in passes:
        if p["material"]:
            nomes.append(p["material"])
        else:
            for c in p["cenas"]:
                nomes += materiais_da_cena(prog.cenas[c])
    materiais = {m: prog.visit(prog.decls[m]) for m in nomes}

    texturas = {}
    for m in materiais.values():
        for _, textura, _ in m["camadas"]:
            if textura:
                _, ficheiro, *mipmap = prog.decls[textura].children
                texturas[textura] = (str(ficheiro)[1:-1], bool(mipmap))

    cameras = {p["camera"]: prog.visit(prog.decls[p["camera"]]) for p in passes if p["camera"]}
    luzes = {l: prog.visit(prog.decls[l]) for p in passes for l in p["luzes"]}
    fundo = next((prog.visit(d.children[0]) for d in tree.find_data("background_decl")), None)
    titulo = next((str(d.children[0])[1:-1] for d in tree.find_data("project")), nome)

    usados = {*prog.cenas, *materiais, *texturas, *cameras, *luzes}
    omitidos = [f"{TIPOS[d.data]} {n}" for n, d in prog.decls.items()
                if d.data in TIPOS and n not in usados]
    return ProjetoIR(nome, titulo, prog.cenas, materiais, texturas, cameras, luzes, fundo, passes, omitidos)


# ---------- Passo 2: transformar a representação intermédia ----------

def escolher_shader(ir, material, props, shininess=None):
    """Dá um shader ao material. Dois materiais com o mesmo shader partilham-no."""
    camadas = props.get("camadas", [])
    texto = fragmento(props["modo"], camadas, shininess, props.get("levels"))
    for nome, outro in ir.shaders.items():
        if outro == texto:
            ir.shader_de[material] = nome
            return
    partes = [papel if textura else f"{papel}_noise" for papel, textura, _ in camadas]
    nome = base = "_".join([props["modo"], *partes])
    n = 1
    while nome in ir.shaders:
        n += 1
        nome = f"{base}_{n}"
    ir.shaders[nome] = texto
    ir.shader_de[material] = nome


def transformar(ir):
    for cena, conteudo in ir.cenas.items():
        if conteudo == []:
            ir.avisos.append(f"a cena {cena} não tem objetos")
        if isinstance(conteudo, list):
            for g in conteudo:
                g["t"], g["r"], g["s"], aviso = decompor(g["matriz"])
                if aviso:
                    ir.avisos.append(f"{g['nome']} {aviso}")

    for nome, material in ir.materiais.items():
        escolher_shader(ir, nome, material)

    for p in ir.passes:
        if p["lighting"]:
            # o injectionMaps só troca o shader, por isso o shininess tem de ficar lá dentro
            escolher_shader(ir, f"_lighting_{p['nome']}", p["lighting"],
                            p["lighting"].get("shininess", SHININESS))
        if not p["camera"]:
            ir.avisos.append(f"o passe {p['nome']} não tem câmara")
        if not p["luzes"] and (ir.materiais or p["lighting"]):
            ir.avisos.append(f"o passe {p['nome']} não tem luzes")
        if len(p["luzes"]) > 1:
            ir.avisos.append(f"o passe {p['nome']} tem várias luzes: os shaders só usam a primeira")
    return ir


# ---------- Passo 3: gerar o XML do Nau ----------

def f(v):
    """Um número no XML, sem zeros a mais."""
    s = f"{v:.6f}".rstrip("0").rstrip(".")
    return "0" if s == "-0" else s


def no(pai, tag, **atributos):
    return ET.SubElement(pai, tag, atributos)


def xyz(pai, tag, v, **extra):
    return no(pai, tag, x=f(v[0]), y=f(v[1]), z=f(v[2]), **extra)


def rgb(pai, tag, v, **extra):
    return no(pai, tag, r=f(v[0]), g=f(v[1]), b=f(v[2]), **extra)


def gerar_valores(pai, texto, texturas):
    """Os <valueof>, que ligam os uniforms do shader ao Nau."""
    values = no(pai, "values")
    for uniform, componente in [("m_pvm", "PROJECTION_VIEW_MODEL"), ("m_viewModel", "VIEW_MODEL"),
                                ("m_view", "VIEW"), ("m_normal", "NORMAL")]:
        no(values, "valueof", uniform=uniform, type="RENDERER", component=componente)
    no(values, "valueof", uniform="l_dir", type="LIGHT", component="DIRECTION", id="0")
    if "uniform vec4 l_color;" in texto:
        no(values, "valueof", uniform="l_color", type="LIGHT", component="COLOR", id="0")
    if "uniform vec4 diffuse;" in texto:
        no(values, "valueof", uniform="diffuse", type="COLOR", component="DIFFUSE")
    if "uniform float shininess;" in texto:
        no(values, "valueof", uniform="shininess", type="COLOR", component="SHININESS")
    if "uniform float time;" in texto:
        no(values, "valueof", uniform="time", type="RENDERER", component="TIMER")
    for unidade, (papel, _) in enumerate(texturas):
        no(values, "valueof", uniform=UNIFORM[papel], type="TEXTURE_BINDING", context="CURRENT",
           component="UNIT", id=str(unidade))


def gerar_mlib(ir):
    lib = ET.Element("materialLib", name=ir.nome)
    if ir.texturas:
        textures = no(lib, "textures")
        for nome, (ficheiro, mipmap) in ir.texturas.items():
            extra = {"mipmap": "true"} if mipmap else {}
            no(textures, "texture", name=nome, filename=ficheiro, **extra)

    shaders = no(lib, "shaders")
    for nome, texto in ir.shaders.items():
        shader = no(shaders, "shader", name=nome)
        no(no(shader, "vs"), "file", name="shaders/caravela.vert")
        ps = no(shader, "ps")
        no(ps, "file", name=f"shaders/{nome}.frag")
        if "snoise" in texto:
            no(ps, "file", name="shaders/noise.frag")

    materials = no(lib, "materials")
    for nome, shader in ir.shader_de.items():
        props = ir.materiais.get(nome, {"diffuse": (1, 1, 1), "camadas": []})
        texturas = [(papel, textura) for papel, textura, _ in props["camadas"] if textura]
        texto = ir.shaders[shader]
        material = no(materials, "material", name=nome)
        color = no(material, "color")
        rgb(color, "DIFFUSE", props["diffuse"], a="1.0")
        if "uniform float shininess;" in texto:
            no(color, "SHININESS", value=f(props.get("shininess", SHININESS)))
        gerar_valores(no(material, "shader", name=shader), texto, texturas)
        if texturas:
            textures = no(material, "textures")
            for unidade, (_, textura) in enumerate(texturas):
                no(textures, "texture", name=textura, UNIT=str(unidade))
    return lib


def gerar_cena(pai, nome, conteudo):
    if isinstance(conteudo, list):
        scene = no(pai, "scene", name=nome)
        for g in conteudo:
            geometry = no(scene, "geometry", name=g["nome"], type=g["forma"])
            if g["material"]:
                geometry.set("material", g["material"])
            if g["forma"] == "SPHERE":
                geometry.set("SLICES", "48")
                geometry.set("STACKS", "48")
            xyz(geometry, "TRANSLATE", g["t"])
            xyz(geometry, "ROTATE", g["r"], w=f(g["r"][3]))
            xyz(geometry, "SCALE", g["s"])
    elif conteudo[0] == "modelo":
        _, ficheiro, opcoes = conteudo
        scene = no(pai, "scene", name=nome)
        if opcoes:
            scene.set("param", " ".join(opcoes))
        no(scene, "file", name=ficheiro)
    else:
        _, length, divisions = conteudo
        no(no(pai, "scene", name=nome), "geometry", name=nome, type="GRID",
           LENGTH=f(length), DIVISIONS=f(divisions))


def gerar_camera(pai, nome, props):
    camera = no(pai, "camera", name=nome)
    no(camera, "viewport", name="MainViewport")
    for prop, tag in [("position", "POSITION"), ("look_at", "LOOK_AT_POINT"), ("direction", "VIEW")]:
        if prop in props:
            xyz(camera, tag, props[prop])
    for prop in ("fov", "near", "far"):
        if prop in props:
            no(camera, prop.upper(), value=f(props[prop]))


def gerar_passe(pai, p, ir):
    passe = no(pai, "pass", **{"class": "default", "name": p["nome"]})
    scenes = no(passe, "scenes")
    for c in p["cenas"]:
        no(scenes, "scene", name=c)
    if p["camera"]:
        no(passe, "camera", name=p["camera"])
    no(passe, "viewport", name="MainViewport")
    if p["luzes"]:
        lights = no(passe, "lights")
        for l in p["luzes"]:
            no(lights, "light", name=l)

    if p["material"]:                      # material X for all;
        mapas = {"*": p["material"]}
    else:
        mapas = {m: m for c in p["cenas"] for m in materiais_da_cena(ir.cenas[c])}
    if mapas:
        maps = no(passe, "materialMaps")
        for de, para in mapas.items():
            no(maps, "map", fromMaterial=de, toLibrary=ir.nome, toMaterial=para)
    if p["lighting"]:                      # lighting X for all;
        mapa = no(no(passe, "injectionMaps"), "map", toMaterial="*")
        no(mapa, "shader", fromLibrary=ir.nome, fromMaterial=f"_lighting_{p['nome']}")


def gerar_xml(ir):
    project = ET.Element("project", name=ir.titulo, width="1080", height="720")
    assets = no(project, "assets")

    scenes = no(assets, "scenes")
    for nome, conteudo in ir.cenas.items():
        gerar_cena(scenes, nome, conteudo)

    viewport = no(no(assets, "viewports"), "viewport", name="MainViewport")
    if ir.fundo:
        rgb(viewport, "CLEAR_COLOR", ir.fundo)

    if ir.cameras:
        cameras = no(assets, "cameras")
        for nome, props in ir.cameras.items():
            gerar_camera(cameras, nome, props)

    if ir.luzes:
        lights = no(assets, "lights")
        for nome, props in ir.luzes.items():
            light = no(lights, "light", name=nome)
            if "direction" in props:
                xyz(light, "DIRECTION", props["direction"])
            rgb(light, "COLOR", props.get("color", (1, 1, 1)))

    no(no(assets, "materialLibs"), "materialLib", filename=f"{ir.nome}.mlib")

    pipeline = no(no(project, "pipelines"), "pipeline", name=ir.nome, default="true")
    for p in ir.passes:
        gerar_passe(pipeline, p, ir)
    return project


# ---------- Escrever os ficheiros ----------

def texto_xml(arvore):
    ET.indent(arvore, space="    ")
    return '<?xml version="1.0" ?>\n' + ET.tostring(arvore, encoding="unicode") + "\n"


def escrever(ir, saida, recursos):
    """Escreve o projeto na pasta saida e devolve os ficheiros que mudaram."""
    saida, recursos = Path(saida), Path(recursos)
    ficheiros = {f"{ir.nome}.xml": texto_xml(gerar_xml(ir)).encode(),
                 f"{ir.nome}.mlib": texto_xml(gerar_mlib(ir)).encode(),
                 "shaders/caravela.vert": (BASE / "caravela.vert").read_bytes()}
    for nome, texto in ir.shaders.items():
        ficheiros[f"shaders/{nome}.frag"] = texto.encode()
        if "snoise" in texto:
            ficheiros["shaders/noise.frag"] = (BASE / "noise.frag").read_bytes()

    # as texturas e os modelos são copiados
    copiar = [ficheiro for ficheiro, _ in ir.texturas.values()]
    copiar += [c[1] for c in ir.cenas.values() if isinstance(c, tuple) and c[0] == "modelo"]
    for nome in copiar:
        if (recursos / nome).is_file():
            ficheiros[nome] = (recursos / nome).read_bytes()
        else:
            ir.avisos.append(f"não encontrei {nome} em {recursos}")

    alterados = []
    for nome, conteudo in ficheiros.items():
        destino = saida / nome
        if not destino.is_file() or destino.read_bytes() != conteudo:
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(conteudo)
            alterados.append(nome)
    return alterados


def gerar_nau(source, valores=None, saida="saida_nau", recursos=".", nome="caravela"):
    ir = transformar(extrair_ir(source, valores, nome))
    return ir, escrever(ir, saida, recursos)


def mostrar_ir(ir):
    """Mostra a representação intermédia."""
    for nome, conteudo in ir.cenas.items():
        if isinstance(conteudo, tuple):
            print(f"cena {nome}: {conteudo[0]} {conteudo[1]}")
            continue
        print(f"cena {nome}: {len(conteudo)} geometrias")
        for g in conteudo:
            print(f"  {g['nome']:16} {g['forma']:7} {g['material'] or '-'}")
            if "t" in g:
                for letra in "trs":
                    print(f"      {letra.upper()} = ({', '.join(f(v) for v in g[letra])})")
    for nome, m in ir.materiais.items():
        shader = f" -> shader {ir.shader_de[nome]}" if nome in ir.shader_de else ""
        print(f"material {nome}: {m['modo']}{shader}")
    for p in ir.passes:
        print(f"passe {p['nome']}: draw {', '.join(p['cenas'])}")


def procurar_recursos(source, pasta):
    """A pasta que tem mais texturas e modelos do programa."""
    nomes = ficheiros(parser.parse(source)).values()
    pastas = [pasta]
    for p in sorted(PASTA.parent.rglob("*")):
        gerada = any(parte.endswith("_nau") for parte in p.parts)
        if p.is_dir() and not gerada:
            pastas.append(p)
    return max(pastas, key=lambda p: sum((p / n).is_file() for n in nomes))


def perguntar_cena(total):
    resposta = input(f"Que cena queres? (1 a {total}, Enter para sair): ").strip()
    if not resposta:
        sys.exit("Não foi gerado nada.")
    return int(resposta) if resposta.isdigit() else perguntar_cena(total)


def main():
    ap = argparse.ArgumentParser(description="Traduz um programa Caravela para um projeto Nau.")
    ap.add_argument("programa")
    ap.add_argument("--cena", type=int, help="número da cena")
    ap.add_argument("--saida", help="pasta do projeto Nau")
    ap.add_argument("--recursos", help="pasta das texturas e modelos")
    args = ap.parse_args()

    programa = Path(args.programa)
    if not programa.is_file():
        sys.exit(f"Não encontrei o ficheiro {programa}.")
    source = programa.read_text(encoding="utf-8")
    erros = analyze(source)
    if erros:
        for d in erros:
            print(d.formatar(programa.name))
        sys.exit("Não foi gerado nada.")

    recursos = args.recursos or procurar_recursos(source, programa.parent)
    avisos = analisar(source, recursos)
    for d in avisos:
        print(d.formatar(programa.name))
    print("" if avisos else "Sem avisos.\n")

    lista = cenas(source)
    numero = args.cena
    if numero is None and len(lista) > 1 and sys.stdin.isatty():
        print(tabela_cenas(source) + "\n")
        numero = perguntar_cena(len(lista))
    if numero is not None and not 1 <= numero <= len(lista):
        sys.exit(f"Não há cena {numero}: este programa tem {len(lista)}.")
    valores = lista[numero - 1]["valores"] if numero else None

    saida = Path(args.saida or PASTA / "saida_nau" / programa.stem).resolve()
    ir, alterados = gerar_nau(source, valores, saida, recursos, programa.stem)

    total = sum(len(c) if isinstance(c, list) else 1 for c in ir.cenas.values())
    print(f"Projeto Nau: {total} geometrias, {len(ir.materiais)} materiais, {len(ir.shaders)} shaders")
    print(f"  escritos: {', '.join(alterados) or 'nada, já estava atualizado'}")
    if ir.omitidos:
        print(f"  ficou de fora (nunca usado): {', '.join(ir.omitidos)}")
    for aviso in ir.avisos:
        print(f"  aviso: {aviso}")
    print(f"  abrir no Nau: {saida / programa.stem}.xml")


if __name__ == "__main__":
    try:
        main()
    except ZeroDivisionError as erro:
        sys.exit(str(erro))
