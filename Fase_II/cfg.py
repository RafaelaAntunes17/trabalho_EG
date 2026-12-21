"""Tarefa 1: CFG da Caravela (o código do CFG_Caravela.ipynb)."""

import sys
from pathlib import Path

import networkx as nx
from lark import Token, Transformer, Tree
from networkx.drawing.nx_pydot import to_pydot

# o parser da Caravela está na pasta da Fase I (ao lado desta pasta): juntamo-la ao caminho do Python
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "Fase_I"))
from caravela.sintaxe import parser
from caravela.semantica import verificar_semantica


class CFGFragment:
    """Um pedaço de CFG com uma entrada (entry) e uma saída (exit)."""

    def __init__(self, entry, exit, graph=None):
        self.entry = entry
        self.exit = exit
        self.graph = graph if graph is not None else nx.DiGraph()

    def merge(self, fragment):
        """Liga outro fragmento a seguir a este, juntando blocos básicos seguidos."""

        self.graph.add_nodes_from(fragment.graph.nodes(data=True))
        self.graph.add_edges_from(fragment.graph.edges(data=True))

        current = self.exit
        next_block = fragment.entry

        if (self.graph.nodes[current]["type"] == "basic"
                and self.graph.nodes[next_block]["type"] == "basic"):
            a = self.graph.nodes[current]["stmt"]
            b = self.graph.nodes[next_block]["stmt"]
            self.graph.nodes[current]["stmt"] = f"{a}\n{b}" if a and b else (a or b)

            self.graph.nodes[current]["label"] = (
                f"{current}\n{self.graph.nodes[current]['stmt']}"
            )

            for pred in list(self.graph.predecessors(next_block)):
                if pred != current:
                    self.graph.add_edge(pred, current, **self.graph.edges[pred, next_block])

            for succ in list(self.graph.successors(next_block)):
                if succ != current:
                    self.graph.add_edge(current, succ, **self.graph.edges[next_block, succ])

            self.graph.remove_node(next_block)

            if fragment.exit != next_block:
                self.exit = fragment.exit

        else:
            self.graph.add_edge(current, next_block)
            self.exit = fragment.exit


def texto(arvore):
    """O código de uma subárvore como texto, por exemplo '(i + j) % 2 == 0'."""
    if isinstance(arvore, Token):
        return str(arvore)
    filhos = arvore.children
    if arvore.data == "factor" and len(filhos) == 1 and isinstance(filhos[0], Tree):
        return f"({texto(filhos[0])})"
    if arvore.data == "vec3":
        return "(" + ", ".join(texto(f) for f in filhos) + ")"
    if arvore.data == "color":
        return "rgb" + texto(filhos[0])
    return " ".join(texto(f) for f in filhos)


def argumentos(args):
    """Os argumentos de uma chamada de template separados por vírgulas: '3, azul'."""
    valores = [v for v in args.iter_subtrees_topdown() if v.data == "value"]
    return ", ".join(texto(v) for v in valores)


class CFGTransformer(Transformer):
    """Constrói um CFG por cena, template e passe. Ficam em self.cfgs, pelo nome.

    O Lark chama o método com o nome de cada regra, de baixo para cima na árvore.
    Em items vêm os filhos, já transformados (ou seja, já são peças de CFG).
    """

    def __init__(self):
        super().__init__()
        self.counter = 0
        self.cfgs = {}

    def new_block(self, stmt="", block_type="basic"):
        """Cria uma peça só com um bloco."""
        name = f"B{self.counter}"
        self.counter += 1

        graph = nx.DiGraph()
        graph.add_node(
            name,
            stmt=stmt,
            type=block_type,
            label=f"{name}\n{stmt}" if stmt else name
        )

        return CFGFragment(name, name, graph)

    def sequence(self, items):
        """Liga os itens uns a seguir aos outros."""
        fragments = [i for i in items if isinstance(i, CFGFragment)]
        if not fragments:
            return self.new_block()

        fragment = fragments[0]
        for item in fragments[1:]:
            fragment.merge(item)
        return fragment

    # --- regras "embrulho": não fazem nada, só passam o filho para cima ---

    def scene_item(self, items):
        return items[0]

    def pass_item(self, items):
        return items[0]

    # --- blocos { ... }: ligam as instruções por ordem ---

    def scene_block(self, items):
        return self.sequence(items)

    def pass_block(self, items):
        return self.sequence(items)

    # --- instruções: cada uma dá um bloco com o seu texto ---

    def object(self, items):
        shape, name = texto(items[0]), items[1]
        stmt = f"{shape} {name}"
        if len(items) == 4:
            stmt += f" : {items[2]}"
        return self.new_block(stmt)

    def template_call(self, items):
        args = argumentos(items[1]) if len(items) == 3 else ""
        return self.new_block(f"{items[0]}({args})")

    def let_decl(self, items):
        return self.new_block(f"let {items[0]} = {texto(items[1])}")

    def draw(self, items):
        return self.new_block(f"draw {texto(items[0])}")

    def pass_camera(self, items):
        return self.new_block(f"camera {items[0]}")

    def pass_lights(self, items):
        return self.new_block(f"lights {texto(items[0])}")

    def pass_lighting(self, items):
        return self.new_block(f"lighting {texto(items[0])} for all")

    def pass_material(self, items):
        return self.new_block(f"material {items[0]} for all")

    # --- if ---

    def scene_if(self, items):
        condition = self.new_block(f"if {texto(items[0])}", "condition")
        then_branch = items[1]
        merge = self.new_block()

        condition.graph.add_nodes_from(then_branch.graph.nodes(data=True))
        condition.graph.add_edges_from(then_branch.graph.edges(data=True))

        condition.graph.add_edge(condition.entry, then_branch.entry, label="true")
        condition.graph.add_edge(then_branch.exit, merge.entry)

        if len(items) > 2:
            else_branch = items[2]

            condition.graph.add_nodes_from(else_branch.graph.nodes(data=True))
            condition.graph.add_edges_from(else_branch.graph.edges(data=True))

            condition.graph.add_edge(condition.entry, else_branch.entry, label="false")
            condition.graph.add_edge(else_branch.exit, merge.entry)

        else:
            condition.graph.add_edge(condition.entry, merge.entry, label="false")

        condition.graph.add_nodes_from(merge.graph.nodes(data=True))

        return CFGFragment(condition.entry, merge.exit, condition.graph)

    def pass_if(self, items):
        return self.scene_if(items)

    # --- for ---

    def scene_for(self, items):
        var, start, end = items[0], texto(items[1]), texto(items[2])
        condition = self.new_block(f"for {var} in {start}..{end}", "condition")
        body = self.sequence(items[3:])
        loop_exit = self.new_block()

        condition.graph.add_nodes_from(body.graph.nodes(data=True))
        condition.graph.add_edges_from(body.graph.edges(data=True))
        condition.graph.add_nodes_from(loop_exit.graph.nodes(data=True))

        condition.graph.add_edge(condition.entry, body.entry, label="true")
        condition.graph.add_edge(body.exit, condition.entry)
        condition.graph.add_edge(condition.entry, loop_exit.entry, label="false")

        return CFGFragment(condition.entry, loop_exit.exit, condition.graph)


    def with_entry_exit(self, kind, name, body):
        """Põe um bloco de início e um de fim à volta do corpo e guarda o CFG."""
        entry = self.new_block("início", "entry")
        exit_ = self.new_block("fim", "exit")
        entry.merge(body)
        entry.merge(exit_)
        self.cfgs[f"{kind} {name}"] = entry.graph
        return entry

    def scene_decl(self, items):
        name = items[0]
        if len(items) == 2 and isinstance(items[1], Tree):
            body = self.new_block(texto(items[1]))
        else:
            body = self.sequence(items[1:])
        return self.with_entry_exit("scene", name, body)

    def template_decl(self, items):
        return self.with_entry_exit("template", items[0], self.sequence(items[1:]))

    def pass_decl(self, items):
        return self.with_entry_exit("pass", items[0], self.sequence(items[1:]))


def add_edge_keep_label(g, a, b, attrs):
    """Acrescenta a seta a -> b. Se já existir, junta as etiquetas (fica "true/false")."""
    if g.has_edge(a, b):
        labels = {g.edges[a, b].get("label"), attrs.get("label")} - {None}
        if labels:
            g.edges[a, b]["label"] = "/".join(sorted(labels, reverse=True))
    else:
        g.add_edge(a, b, **attrs)


def simplify(graph):
    """Deixa o CFG como nos diagramas da aula (NB08)."""
    g = graph.copy()

    entry = next(n for n, d in g.nodes(data=True) if d["type"] == "entry")
    first = next(iter(g.successors(entry)))
    g.remove_node(entry)

    empty = [n for n, d in g.nodes(data=True) if d["type"] == "basic" and not d["stmt"]]
    for n in empty:
        succs = [s for s in g.successors(n) if s != n]
        if len(succs) != 1:
            continue
        nxt = succs[0]
        for p in list(g.predecessors(n)):
            add_edge_keep_label(g, p, nxt, g.edges[p, n])
        if n == first:
            first = nxt
        g.remove_node(n)

    exit_ = next(n for n, d in g.nodes(data=True) if d["type"] == "exit")
    preds = list(g.predecessors(exit_))
    if len(preds) == 1 and g.nodes[preds[0]]["type"] == "basic":
        g.remove_node(exit_)

    changed = True
    while changed:
        changed = False
        for a, b in list(g.edges()):
            if (a != b and b != first
                    and g.nodes[a]["type"] == "basic"
                    and g.nodes[b]["type"] in ("basic", "condition")
                    and g.out_degree(a) == 1 and g.in_degree(b) == 1):
                g.nodes[a]["stmt"] += "\n" + g.nodes[b]["stmt"]
                g.nodes[a]["type"] = g.nodes[b]["type"]
                for s in list(g.successors(b)):
                    add_edge_keep_label(g, a, a if s == b else s, g.edges[b, s])
                g.remove_edge(a, b)
                g.remove_node(b)
                changed = True
                break

    visited, postorder = set(), []

    def visit(n):
        visited.add(n)
        for s in sorted(g.successors(n), key=lambda s: g.edges[n, s].get("label") == "true"):
            if s not in visited:
                visit(s)
        postorder.append(n)

    visit(first)
    order = postorder[::-1] + [n for n in g if n not in visited]

    mapping = {n: f"B{i}" for i, n in enumerate(order, 1)}
    for n, name in mapping.items():
        g.nodes[n]["label"] = f"{name}: {g.nodes[n]['stmt']}"
    return nx.relabel_nodes(g, mapping)


class ProgramaInvalido(Exception):
    """O programa tem um erro semântico (a mensagem é a da Fase I)."""


def validar(source):
    """Corre a análise semântica da Fase I. Lança ProgramaInvalido se houver um erro.

    Um erro de sintaxe lança a exceção do Lark (UnexpectedInput), com a linha e a coluna.
    """
    resultado = verificar_semantica(source)
    if resultado is not True:
        raise ProgramaInvalido(resultado)


def extract_cfgs(source):
    """Devolve {nome: grafo} com um CFG por cena, template e passe, já arrumado."""
    validar(source)
    tree = parser.parse(source)
    transformer = CFGTransformer()
    transformer.transform(tree)
    return {name: simplify(g) for name, g in transformer.cfgs.items()}


def back_edges(graph):
    """Setas que voltam para trás (o fim de cada ciclo). Só servem para arrumar o desenho."""
    start = next((n for n, d in graph.nodes(data=True) if d.get("type") == "entry"), "B1")
    back, path, visited = set(), set(), set()

    def visit(n):
        visited.add(n)
        path.add(n)
        for s in graph.successors(n):
            if s in path:
                back.add((n, s))
            elif s not in visited:
                visit(s)
        path.discard(n)

    if start in graph:
        visit(start)
    return back


def to_dot(graph):
    """Converte o CFG para texto DOT (o formato do Graphviz)."""
    g = nx.DiGraph()
    g.graph["graph"] = {"ordering": "out"}
    for n, data in graph.nodes(data=True):
        g.add_node(n, label=data["label"], shape="ellipse", color="gray45", fontname="monospace")
    edges = sorted(graph.edges(data=True), key=lambda e: e[2].get("label") != "true")
    back = back_edges(graph)
    for a, b, data in edges:
        extra = {"constraint": "false"} if (a, b) in back else {}
        g.add_edge(a, b, fontname="monospace", **extra, **data)
    return to_pydot(g).to_string()


def draw_cfg(graph):
    """Draw_cfg(cfgs['template luas']) mostra o desenho."""
    from graphviz import Source
    from IPython.display import Image
    return Image(Source(to_dot(graph)).pipe(format="png"))


def call_graph(source):
    """Grafo de chamadas: quem usa quem."""
    validar(source)
    tree = parser.parse(source)
    g = nx.DiGraph()
    for decl in tree.find_data("decl"):
        d = decl.children[0]
        if d.data not in ("scene_decl", "template_decl", "pass_decl"):
            continue
        name = f"{d.data.split('_')[0]} {d.children[0]}"
        g.add_node(name)
        for call in d.find_data("template_call"):
            g.add_edge(name, f"template {call.children[0]}")
        for draw in d.find_data("draw"):
            for scene in draw.scan_values(lambda v: isinstance(v, Token) and v.type == "ID"):
                g.add_edge(name, f"scene {scene}", label="draw")
    return g


def draw_call_graph(g):
    """Desenha o grafo de chamadas da esquerda para a direita."""
    h = nx.DiGraph()
    h.graph["graph"] = {"rankdir": "LR"}
    for n in g:
        h.add_node(n, shape="box", style="rounded", color="gray45", fontname="monospace")
    for a, b, data in g.edges(data=True):
        h.add_edge(a, b, fontname="monospace", **data)
    from graphviz import Source
    from IPython.display import Image
    return Image(Source(to_pydot(h).to_string()).pipe(format="png"))
