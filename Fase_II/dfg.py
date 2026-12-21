"""Tarefa 1: DFG da Caravela (o código do DFG_Caravela.ipynb)."""

import networkx as nx
from lark import Token, Transformer
from networkx.drawing.nx_pydot import to_pydot

# o parser e a validação vêm do cfg.py (que já junta a pasta da Fase I ao caminho do Python)
from cfg import ProgramaInvalido, parser, validar


class Declaracao:
    """O que uma declaração diz ao DFG: o tipo, o nome que define e os nomes que usa."""

    def __init__(self, kind, name, uses, params=()):
        self.kind = kind
        self.name = name
        self.uses = uses
        self.params = params


def juntar(items):
    """Junta os nomes usados pelos filhos de uma regra."""
    nomes = set()
    for item in items:
        if isinstance(item, set):
            nomes |= item
        elif isinstance(item, Declaracao):
            nomes |= item.uses
        elif isinstance(item, list):
            nomes |= juntar(item)
    return nomes


def nomes_id(items):
    """Os nomes (tokens ID) que aparecem diretamente nos filhos: são usos de nomes."""
    return {str(i) for i in items if isinstance(i, Token) and i.type == "ID"}


def bloco(items):
    """Os nomes usados num bloco { ... }, tirando os que o próprio bloco define com let (são locais)."""
    locais = {i.name for i in items if isinstance(i, Declaracao)}
    return juntar(items) - locais


class DFGTransformer(Transformer):
    """Constrói o DFG de um programa Caravela: um nó por declaração, setas de quem define para quem usa."""

    def __init__(self):
        super().__init__()
        self.graph = nx.DiGraph()
        self.definition = {}
        self.uses = {}
        self.counter = 0

    def add_statement(self, label, uses, definition=None, kind=None):
        """Cria um nó. As setas ficam para o fim."""
        self.counter += 1
        node = f"S{self.counter}"
        self.graph.add_node(node, label=label, kind=kind, defines=definition, uses=uses)
        self.uses[node] = uses
        if definition is not None:
            self.definition[definition] = node

    # --- expressões e regras "embrulho": devolvem o conjunto de nomes que usam ---

    def __default__(self, data, children, meta):
        """Qualquer regra sem método próprio junta os nomes usados pelos filhos."""
        return juntar(children)

    def factor(self, items):
        return nomes_id(items) | juntar(items)

    def vec3_val(self, items):
        return nomes_id(items) | juntar(items)

    def color_val(self, items):
        return nomes_id(items) | juntar(items)

    def layer_source(self, items):
        return nomes_id(items) | juntar(items)

    def object(self, items):
        return nomes_id(items[2:3]) | juntar(items)

    def template_call(self, items):
        return nomes_id(items[:1]) | juntar(items)

    def id_list(self, items):
        return nomes_id(items) | juntar(items)

    def pass_camera(self, items):
        return nomes_id(items)

    def pass_material(self, items):
        return nomes_id(items)

    # --- blocos com nomes locais ---

    def scene_item(self, items):
        return items[0]

    def scene_block(self, items):
        return bloco(items)

    def scene_for(self, items):
        variavel = str(items[0])
        return (juntar(items[1:3]) | bloco(items[3:])) - {variavel}

    # --- declarações: devolvem uma Declaracao (o nó é criado no decl) ---

    def let_decl(self, items):
        return Declaracao("let", str(items[0]), juntar(items[1:]))

    def texture_decl(self, items):
        return Declaracao("texture", str(items[0]), set())

    def material_decl(self, items):
        return Declaracao("material", str(items[0]), juntar(items[1:]))

    def scene_decl(self, items):
        return Declaracao("scene", str(items[0]), bloco(items[1:]))

    def type(self, items):
        return str(items[0])

    def param(self, items):
        return [(str(items[0]), items[1])]

    def params(self, items):
        return [p for lista in items for p in lista]

    def template_decl(self, items):
        name = str(items[0])
        params = items[1] if len(items) > 1 and isinstance(items[1], list) else []
        uses = bloco([i for i in items[1:] if not isinstance(i, list)])
        locais = {p for p, _ in params}
        uses = (uses - locais) | {f"{name}.{p}" for p in locais & uses}
        return Declaracao("template", name, uses, params)

    def camera_decl(self, items):
        return Declaracao("camera", str(items[0]), juntar(items[1:]))

    def light_decl(self, items):
        return Declaracao("light", str(items[0]), juntar(items[1:]))

    def background_decl(self, items):
        return Declaracao("background", None, juntar(items))

    def pass_item(self, items):
        return items[0]

    def pass_decl(self, items):
        return Declaracao("pass", str(items[0]), juntar(items[1:]))

    def decl(self, items):
        """Uma declaração do programa: cria o nó."""
        d = items[0]
        for p, tipo in d.params:
            self.add_statement(f"param {d.name}.{p} : {tipo}", set(),
                               definition=f"{d.name}.{p}", kind="param")
        label = f"{d.kind} {d.name}" if d.name else d.kind
        self.add_statement(label, d.uses, definition=d.name, kind=d.kind)

    def start(self, items):
        """Agora que todas as definições são conhecidas, põe as setas."""
        for node, uses in self.uses.items():
            for variable in sorted(uses):
                if variable in self.definition:
                    self.graph.add_edge(self.definition[variable], node,
                                        label=variable.split(".")[-1])
        return self.graph


def extract_dfg(source):
    """Como o extract_cfg da aula: texto -> DFG."""
    validar(source)
    tree = parser.parse(source)
    return DFGTransformer().transform(tree)


def tabela_def_use(dfg):
    """A tabela Def / Use do NB08: um nó por linha."""
    print(f"{'Nó':4} {'Declaração':32} {'Define':22} Usa")
    for n, d in dfg.nodes(data=True):
        usa = ", ".join(sorted(d["uses"])) or "-"
        print(f"{n:4} {d['label']:32} {d['defines'] or '-':22} {usa}")


def to_dot(dfg, etiquetas=True, destacar=()):
    """Converte o DFG para texto DOT. Os nós em destacar ficam a tracejado e a vermelho."""
    g = nx.DiGraph()
    g.graph["graph"] = {"rankdir": "LR"}
    for n, d in dfg.nodes(data=True):
        estilo = {}
        if d["kind"] in ("pass", "background"):
            estilo = {"style": "filled", "fillcolor": "lightblue"}
        if n in destacar:
            estilo = {"style": "filled,dashed", "fillcolor": "mistyrose"}
        g.add_node(n, label=f"{n}\n{d['label']}", shape="box", color="gray45",
                   fontname="monospace", **estilo)
    for a, b, d in dfg.edges(data=True):
        g.add_edge(a, b, fontname="monospace", **({"label": d["label"]} if etiquetas else {}))
    return to_pydot(g).to_string()


def draw_dfg(dfg, etiquetas=True, destacar=()):
    """Como o draw_cfg: mostra o desenho no notebook."""
    from graphviz import Source
    from IPython.display import Image
    return Image(Source(to_dot(dfg, etiquetas, destacar)).pipe(format="png"))


def afeta(dfg, nome):
    """Tudo o que muda se mudarmos a declaração `nome` (os nós a que se chega pelas setas)."""
    no = next(n for n, d in dfg.nodes(data=True) if d["defines"] == nome)
    return sorted(dfg.nodes[n]["label"] for n in nx.descendants(dfg, no))


def nunca_usados(dfg):
    """Os nós de onde não há caminho até um passe ou background: nunca chegam ao Nau."""
    saidas = [n for n, k in dfg.nodes(data="kind") if k in ("pass", "background")]
    vivos = set(saidas)
    for s in saidas:
        vivos |= nx.ancestors(dfg, s)
    return [n for n in dfg if n not in vivos]
